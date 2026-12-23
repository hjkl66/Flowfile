import threading

import polars as pl

from flowfile import node_designer as nd

# Shared Geospatial contract: shapes travel as WKT text in a plain string column, always in
# longitude/latitude degrees (EPSG:4326). Every node reads WKT, hex WKB or binary WKB, writes WKT.
AREA_DIVISOR = {"kilometers": 1_000_000.0, "meters": 1.0, "miles": 2_589_988.110336}
LENGTH_DIVISOR = {"kilometers": 1000.0, "meters": 1.0, "miles": 1609.344}
MEASUREMENTS = {
    "area": ("area", pl.Float64),
    "length": ("length", pl.Float64),
    "centre_point": ("centre", pl.Utf8),
    "centre_coords": ("centre_lat", pl.Float64),
    "points": ("points", pl.Int64),  # cast to BIGINT in SQL; ST_NPoints is UInt32
}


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

class MeasureSettings(nd.NodeSettings):
    measure: nd.Section = nd.Section(
        title="量算",
        description=(
            "勾选几项就新增几列。点和线的面积为 0；线长为面周长或线的长度，点为 0。"
            "一个集合里混了多种几何类型时留空，而不是猜一个值。"
        ),
        geometry_column=nd.ColumnSelector(
            label="几何列", data_types=[nd.Types.String, nd.Types.Binary], required=True
        ),
        measurements=nd.MultiSelect(
            label="要新增",
            options=[
                ("area", "面积"),
                ("length", "长度 / 周长"),
                ("centre_point", "中心点（几何）"),
                ("centre_coords", "中心点（经纬度）"),
                ("points", "折点数"),
            ],
            default=["area", "length"],
        ),
        units=nd.SingleSelect(
            label="单位",
            options=[
                ("kilometers", "公里 / 平方公里"),
                ("meters", "米 / 平方米"),
                ("miles", "英里 / 平方英里"),
            ],
            default="kilometers",
        ),
    )


class Measure(nd.CustomNodeBase):
    node_name: str = "Measure"
    node_category: str = "Spatial"
    node_icon: str = "geo_geometry_measures.png"
    title: str = "空间测量"
    intro: str = (
        "把每个图形的面积、长度、中心点作为普通列加出来，可以排序、筛选、求和。"
        "按地面真实尺寸计算，任何纬度都准。"
    )
    author: str = "edwardvaneechoud"
    version: str = "0.2.0"
    tags: list[str] = ["geospatial", "measure", "area", "length", "centroid"]
    example_inputs: list[dict[str, list]] = [
        {
            "name": ["District", "Canal", "Station"],
            "geometry": [
                "POLYGON ((4.90 52.36, 4.92 52.36, 4.92 52.38, 4.90 52.38, 4.90 52.36))",
                "LINESTRING (4.9041 52.3676, 4.4777 51.9244)",
                "POINT (4.9001 52.3789)",
            ],
        },
    ]
    example_settings: dict[str, dict] = {
        "measure": {
            "geometry_column": "geometry",
            "measurements": ["area", "length", "centre_coords"],
            "units": "kilometers",
        },
    }
    settings_schema: MeasureSettings = MeasureSettings()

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

    def _check_shape_column(self, schema: dict, name: str, label: str) -> None:
        """The upfront half of `_geometry`: the column exists and holds text or bytes."""
        if not name:
            raise ValueError(f"「{label}」没有选，请先选一个几何列。")
        if name not in schema:
            raise ValueError(f"「{label}」列 '{name}' 不在数据里。现有列：{', '.join(schema)}")
        if schema[name] not in (pl.Utf8, pl.Binary):
            raise ValueError(
                f"「{label}」列 '{name}' 是 {schema[name]}，不是几何。"
                "请用「经纬度→点」或「读空间数据」生成的列。"
            )

    def _to_wkt(self, df: pl.DataFrame, name: str, con) -> pl.DataFrame:
        """Rewrite a binary WKB shape column as WKT text, so it stays readable downstream."""
        try:
            con.register("_wkb", df.select(pl.col(name).alias("g")).with_row_index("_i"))
            text = con.execute("SELECT ST_AsText(ST_GeomFromWKB(g)) AS w FROM _wkb ORDER BY _i").pl()["w"]
        except Exception as exc:
            raise RuntimeError(f"读取 '{name}' 里的几何失败：{exc}") from exc
        return df.with_columns(text.alias(name))

    def _geometry(self, df: pl.DataFrame, name: str, con) -> pl.DataFrame:
        """Normalise a shape column to WKT text. Accepts WKT, hex WKB or binary WKB."""
        if df.schema[name] == pl.Binary:
            return self._to_wkt(df, name, con)
        # Blanks are not shapes; treat them as missing so they cannot decide the format below.
        df = df.with_columns(
            pl.when(pl.col(name).str.strip_chars() == "").then(None).otherwise(pl.col(name)).alias(name)
        )
        sample = df.get_column(name).drop_nulls().head(1).to_list()
        if sample:
            candidate = sample[0].strip()
            is_hex = len(candidate) % 2 == 0 and all(c in "0123456789abcdefABCDEF" for c in candidate)
            if is_hex:
                return self._to_wkt(df.with_columns(pl.col(name).str.decode("hex", strict=False)), name, con)
        return df

    def _settings(self) -> tuple[str, list[str], str]:
        cfg = self.settings_schema.measure
        name = (cfg.geometry_column.value or "").strip()
        chosen = list(cfg.measurements.value or [])
        if not chosen:
            raise ValueError("「要新增」是空的，请至少勾选一项。")
        unknown = [item for item in chosen if item not in MEASUREMENTS]
        if unknown:
            raise ValueError(f"「要新增」里有不认识的选项：{', '.join(unknown)}。")
        units = cfg.units.value or "kilometers"
        if units not in AREA_DIVISOR:
            raise ValueError(f"「单位」是 '{units}'，只能是 公里 / 米 / 英里。")
        return name, chosen, units

    def _new_columns(self, chosen: list[str]) -> list[tuple[str, object]]:
        """Output column names and dtypes, in the order they are added."""
        columns: list[tuple[str, object]] = []
        for item in chosen:
            if item == "centre_coords":
                columns.extend([("centre_lat", pl.Float64), ("centre_lon", pl.Float64)])
            else:
                columns.append(MEASUREMENTS[item])
        return columns

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        name, chosen, units = self._settings()
        lf = inputs[0]
        schema = dict(lf.collect_schema())
        self._check_shape_column(schema, name, "几何列")
        clashes = [column for column, _ in self._new_columns(chosen) if column in schema]
        if clashes:
            raise ValueError(
                f"数据里已经有 {', '.join(repr(c) for c in clashes)} 这些列了。"
                "请先重命名，或取消勾选对应的量算项。"
            )
        schema[name] = pl.Utf8
        for column, dtype in self._new_columns(chosen):
            schema[column] = dtype

        geom = "ST_GeomFromText(g)"
        flipped = f"ST_FlipCoordinates({geom})"
        kind = f"ST_GeometryType({geom})::VARCHAR"
        selects = {
            "area": f"ST_Area_Spheroid({flipped}) / {AREA_DIVISOR[units]} AS area",
            "length": (
                f"CASE WHEN {geom} IS NULL THEN NULL "
                f"WHEN {kind} IN ('POLYGON','MULTIPOLYGON') THEN ST_Perimeter_Spheroid({flipped}) "
                f"WHEN {kind} IN ('LINESTRING','MULTILINESTRING') THEN ST_Length_Spheroid({flipped}) "
                f"WHEN {kind} IN ('POINT','MULTIPOINT') THEN 0.0 "
                f"ELSE NULL END / {LENGTH_DIVISOR[units]} AS length"
            ),
            "centre_point": f"ST_AsText(ST_Centroid({geom})) AS centre",
            "centre_coords": (
                f"ST_Y(ST_Centroid({geom})) AS centre_lat, ST_X(ST_Centroid({geom})) AS centre_lon"
            ),
            "points": f"ST_NPoints({geom})::BIGINT AS points",
        }
        sql = f"SELECT {', '.join(selects[item] for item in chosen)} FROM _geoms ORDER BY _i"

        def work(chunk: pl.DataFrame, con) -> pl.DataFrame:
            prepared = self._geometry(chunk, name, con)
            con.register("_geoms", prepared.select(pl.col(name).alias("g")).with_row_index("_i"))
            try:
                measured = con.execute(sql).pl()
            except Exception as exc:
                raise RuntimeError(f"量算失败：{exc}") from exc
            return prepared.hstack(measured)

        return self._stream(lf, schema, work)

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        name, chosen, _ = self._settings()
        return inputs[0].with_columns(
            [pl.col(name).cast(pl.Utf8)]
            + [pl.lit(None, dtype=dtype).alias(column) for column, dtype in self._new_columns(chosen)]
        )
