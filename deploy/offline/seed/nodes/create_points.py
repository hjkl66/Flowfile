import polars as pl
from flowfile import node_designer as nd
import threading


WKT_PRECISION = 7


def _duckdb_platform() -> str:
    """DuckDB's name for this machine's extension folder."""
    import platform

    system = platform.system().lower()
    machine = platform.machine().lower()
    arch = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(machine, machine)
    if system == "darwin":
        return f"osx_{arch}"
    if system == "windows":
        return f"windows_{arch}"
    return f"linux_{arch}"


def _extension_folder(version: str) -> str:
    """Where DuckDB looks for an extension it does not have to download."""
    import os

    return os.path.join(os.path.expanduser("~"), ".duckdb", "extensions", f"v{version}", _duckdb_platform())

class CreatePointsSettings(nd.NodeSettings):
    coordinates: nd.Section = nd.Section(
        title="经纬度",
        description="选经、纬两列。每行变成一个新几何列里的点，后面的缓冲区、距离、量算、空间连接、地图渲染都读它。",
        latitude=nd.ColumnSelector(
            label="纬度列",
            required=True,
            data_types=[
                "Numeric",
            ],
        ),
        longitude=nd.ColumnSelector(
            label="经度列",
            required=True,
            data_types=[
                "Numeric",
            ],
        ),
        coord_column=nd.ColumnSelector(
            label="合并坐标列（可选）",
            data_types=nd.Types.String,
            description="坐标存在一列里时用它，如 31.68,120.73，就不用再选经、纬两列。",
        ),
        coord_order=nd.SingleSelect(
            label="合并列里的顺序",
            options=[("lat_lon", "纬度在前（31.68,120.73）"), ("lon_lat", "经度在前（120.73,31.68）")],
            default="lat_lon",
        ),
        output_column=nd.TextInput(
            label="几何列名",
            default="geometry",
        ),
        other_crs=nd.ToggleSwitch(
            label="使用其他坐标系",
            description="普通经纬度（手机、Excel、网页地图产生的度数）保持关闭。只有当数值是国家或地方平面坐标（如 CGCS2000 高斯投影、荷兰 RD、英国 BNG）时才开启，开启后会换算成经纬度。",
        ),
    )

    system: nd.Section = nd.Section(
        title="坐标系",
        description="数据当前所在的坐标系，填 EPSG 代码。会被换算成普通经纬度，后面每个节点都会按真实距离计算。使用平面坐标时，「经度列」选 X（东坐标），「纬度列」选 Y（北坐标）。需要地图扩展，首次会下载一次。",
        visible_when=nd.VisibleWhen(
            field="coordinates.other_crs",
        ),
        crs=nd.TextInput(
            label="坐标系（EPSG 代码）",
            default="EPSG:28992",
            placeholder="EPSG:28992",
        ),
    )


class CreatePoints(nd.CustomNodeBase):
    node_name: str = "Create Points"
    node_category: str = "Spatial"
    node_icon: str = "geo_point_from_coordinates.png"
    title: str = "生成点位"
    intro: str = "把经纬度两列变成地图上的点，普通表格也能拿来缓冲区、量算、空间连接和绘图。本地运行，无需任何配置。"
    author: str = "edwardvaneechoud"
    version: str = "0.3.0"
    tags: list[str] = [
        "geospatial",
        "points",
        "coordinates",
        "latitude",
        "longitude",
    ]
    example_inputs: list[dict[str, list]] = [
        {
            "name": [
                "Amsterdam",
                "Rotterdam",
                "Tromso",
            ],
            "lat": [
                52.3676,
                51.9244,
                69.6496,
            ],
            "lon": [
                4.9041,
                4.4777,
                18.956,
            ],
        },
    ]
    example_settings: dict[str, dict] = {
        "coordinates": {
            "latitude": "lat",
            "longitude": "lon",
            "output_column": "geometry",
            "other_crs": False,
        },
        "system": {
            "crs": "EPSG:28992",
        },
    }
    settings_schema: CreatePointsSettings = CreatePointsSettings()

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        lf = inputs[0]
        schema = dict(lf.collect_schema())
        latitude, longitude, output, source = self._resolve(schema)
        if getattr(self, "_coord_pair", None):
            # The ordinates are split out of the combined column, so they exist before the
            # column check looks for them.
            lf = lf.with_columns(*self._coord_pair)
            schema[latitude] = pl.Float64
            schema[longitude] = pl.Float64
        for label, column in (("纬度列", latitude), ("经度列", longitude)):
            if column not in schema:
                raise ValueError(f"「{label}」列 '{column}' 不在数据里。现有列：{', '.join(schema)}")
        if output in schema:
            raise ValueError(
                f"数据里已经有 '{output}' 这一列了，请给「几何列名」换一个名字。\n"
            )
        lf = lf.with_columns(
            pl.col(latitude).cast(pl.Float64, strict=False),
            pl.col(longitude).cast(pl.Float64, strict=False),
        )

        if source != "EPSG:4326":
            schema.update({latitude: pl.Float64, longitude: pl.Float64, output: pl.Utf8})

            def work(chunk: pl.DataFrame, con) -> pl.DataFrame:
                return chunk.with_columns(self._to_degrees(chunk, longitude, latitude, source, con).alias(output))

            return self._stream(lf, schema, work)

        # Infinities and NaN are not places; they would otherwise render as 'POINT (inf 52)'.
        usable = pl.col(latitude).is_finite() & pl.col(longitude).is_finite()
        checked = pl.col(latitude).map_batches(
            self._latitude_guard(latitude), return_dtype=pl.Float64, is_elementwise=True
        )
        point = self._as_wkt(pl.col(longitude), checked)
        return lf.with_columns(pl.when(usable).then(point).otherwise(None).alias(output))

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame | None:
        first = inputs[0] if inputs else None
        latitude, longitude, output, _ = self._resolve(
            dict(first.collect_schema()) if first is not None else {}
        )
        if getattr(self, "_coord_pair", None):
            first = first.with_columns(*self._coord_pair)
        return first.with_columns(
            pl.col(latitude).cast(pl.Float64, strict=False),
            pl.col(longitude).cast(pl.Float64, strict=False),
            pl.lit(None, dtype=pl.Utf8).alias(output),
        )

    def _resolve(self, schema: dict | None = None) -> tuple[str, str, str, str]:
        """Latitude column, longitude column, output column, and the source coordinate system."""
        self._schema = schema or {}
        cfg = self.settings_schema.coordinates
        latitude = (cfg.latitude.value or "").strip()
        longitude = (cfg.longitude.value or "").strip()
        coord = (cfg.coord_column.value or "").strip()
        order = cfg.coord_order.value or "lat_lon"
        if coord:
            # A combined "lat,lon" column: derive the two ordinates from it so the rest of the
            # node (and the downstream coordinate conversion) sees ordinary columns.
            parts = pl.col(coord).str.split(",")
            first = parts.list.get(0).cast(pl.Float64, strict=False)
            second = parts.list.get(1).cast(pl.Float64, strict=False)
            latitude = "lat" if "lat" not in self._schema else "__coord_lat__"
            longitude = "lon" if "lon" not in self._schema else "__coord_lon__"
            self._coord_pair = (
                (second if order == "lon_lat" else first).alias(latitude),
                (first if order == "lon_lat" else second).alias(longitude),
            )
        else:
            self._coord_pair = None
            if not latitude:
                raise ValueError("「纬度列」没有选，请选纬度所在的那一列。")
            if not longitude:
                raise ValueError("「经度列」没有选，请选经度所在的那一列。")
        output = (cfg.output_column.value or "geometry").strip() or "geometry"
        source = "EPSG:4326"
        if cfg.other_crs.value:
            source = (self.settings_schema.system.crs.value or "").strip()
            if not source:
                raise ValueError("「坐标系（EPSG 代码）」没有填，请给出数据当前的坐标系。")
        return latitude, longitude, output, source

    def _as_wkt(self, x: pl.Expr, y: pl.Expr) -> pl.Expr:
        """POINT (x y), null when either ordinate is null."""
        digits = WKT_PRECISION
        return pl.concat_str(
            pl.lit("POINT ("),
            x.round(digits).cast(pl.Utf8),
            pl.lit(" "),
            y.round(digits).cast(pl.Utf8),
            pl.lit(")"),
        )

    def _latitude_guard(self, name: str):
        """A pass-through that raises on an impossible latitude, evaluated inside the lazy plan.

        |latitude| > 90 almost always means the two columns are the wrong way round, or that these
        are projected metres and 'Other coordinate system' is still off. Values that are not finite
        are left alone; they become empty shapes.
        """

        def check(values: pl.Series) -> pl.Series:
            finite = values.filter(values.is_finite())
            bad = finite.filter(finite.abs() > 90)
            if len(bad):
                raise ValueError(
                    f"「{name}」里出现了 {bad[0]:g}，不是合法纬度（必须在 -90 到 90 之间）。"
                    "可能是经、纬两列选反了，也可能这些数值是平面坐标而不是度数——"
                    "如果是后者，请打开「使用其他坐标系」。"
                )
            return values

        return check

    def _connect(self):
        """A DuckDB connection with the spatial extension installed and loaded."""
        import duckdb

        con = duckdb.connect()
        try:
            con.execute("INSTALL spatial")
            con.execute("LOAD spatial")
        except Exception as exc:
            con.close()
            raise RuntimeError(
                "无法加载 DuckDB 的地图扩展（spatial）。DuckDB 首次使用时会自动下载它，这需要联网。"
                "如果本机不能上网，请先把对应平台的 'spatial.duckdb_extension.gz' 取过来"
                f"（DuckDB {duckdb.__version__} / {_duckdb_platform()}），解压到 "
                f"'{_extension_folder(duckdb.__version__)}' 目录，再运行本节点。"
                f"底层报错：{exc}"
            ) from exc
        return con

    def _stream(self, lf: pl.LazyFrame, schema: dict, work) -> pl.LazyFrame:
        """Apply `work(chunk, con)` chunk by chunk, so the plan stays lazy and the worker streams it.

        One DuckDB connection per call, opened on the first chunk. Polars may call from several
        threads and a connection is not thread-safe, hence the lock.
        """
        lock = threading.Lock()
        state: dict = {}

        def apply(chunk: pl.DataFrame) -> pl.DataFrame:
            with lock:
                if "con" not in state:
                    state["con"] = self._connect()
                return work(chunk, state["con"])

        return lf.map_batches(apply, schema=schema, streamable=True)

    def _to_degrees(self, df: pl.DataFrame, x: str, y: str, source: str, con) -> pl.Series:
        """Reproject x/y in `source` into longitude/latitude WKT, via DuckDB."""
        try:
            con.register("_xy", df.select(pl.col(x).alias("x"), pl.col(y).alias("y")).with_row_index("_i"))
            converted = con.execute(
                "SELECT ST_AsText(ST_Transform(ST_Point(x, y), ?, 'EPSG:4326', true)) AS wkt "
                "FROM _xy ORDER BY _i",
                [source],
            ).pl()["wkt"]
        except Exception as exc:
            raise ValueError(f"坐标系 '{source}' 无法使用：{exc}") from exc

        # An unrecognised-but-parseable name (e.g. 'Amersfoort' rather than 'EPSG:28992') does not
        # raise - it silently yields infinite coordinates. Catch that rather than emit invalid shapes.
        broken = converted.is_not_null() & converted.str.contains(r"(?i)inf|nan")
        if broken.any():
            raise ValueError(
                f"坐标系 '{source}' 无法把这些数值换算成经纬度。请改填 EPSG 代码，例如 EPSG:4490。"
            )
        return converted
