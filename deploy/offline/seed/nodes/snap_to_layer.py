"""Snap points to a reference layer — the geometric half of "data attachment".

The reference layer is a second input, so it can be a shapefile, a GeoJSON, a
spatial join's output, or any table with a shape column. Nothing about a
particular road network is written into this node; what the layer means is the
caller's business.

Output columns are appended, never overwritten:

    snap_lon / snap_lat   where the point lands on the layer (WGS84 degrees)
    snap_dist_m           ground distance from the original point, in metres
    snap_frac             0..1 position along the matched LINE (null for areas)
    snap_layer_id         the layer key column, when one is picked
    snap_status           ok / review / nomatch

``snap_frac`` is what makes linear referencing possible downstream: multiply it
by the segment's length (see the "Linear Reference" node) to get a station along
the road.

Shapes travel as WKT text in plain string columns (EPSG:4326), the shared
geospatial contract of this operator family. Binary WKB and hex WKB are accepted
and normalised.
"""

import threading

import polars as pl

from flowfile import node_designer as nd

METRES_PER_UNIT = {"meters": 1.0, "kilometers": 1000.0, "miles": 1609.344}

_ROW = "__ff_snap_row__"

_OUTPUTS: tuple[tuple[str, type], ...] = (
    ("snap_lon", pl.Float64),
    ("snap_lat", pl.Float64),
    ("snap_dist_m", pl.Float64),
    ("snap_frac", pl.Float64),
    ("snap_layer_id", pl.Utf8),
    ("snap_status", pl.Utf8),
)


class SnapToLayerSettings(nd.NodeSettings):
    points: nd.Section = nd.Section(
        title="① 点位（第一输入）",
        description=(
            "第一输入是点的表。有几何列就用几何列，没有就选经度、纬度两列。\n"
            "点表可以很大：它按块流式处理，参考图层整表只读一次。"
        ),
        geometry_column=nd.ColumnSelector(
            label="几何列（优先）", data_types=["Binary", "String"]
        ),
        lon_column=nd.ColumnSelector(
            label="经度列（无几何列时使用）", data_types=nd.Types.Numeric
        ),
        lat_column=nd.ColumnSelector(
            label="纬度列（无几何列时使用）", data_types=nd.Types.Numeric
        ),
    )

    layer: nd.Section = nd.Section(
        title="② 参考图层（第二输入）",
        description=(
            "要吸附到的那一层：百米段、路网、区县面……点、线、面都可以。\n"
            "想在上图/里程里认回是哪一条，就在下面选它的 ID 列。"
        ),
        geometry_column=nd.ColumnSelector(
            label="参考图层几何列", data_types=["Binary", "String"], required=True
        ),
        key_column=nd.ColumnSelector(label="要素 ID 列（可选）"),
        carry_columns=nd.ColumnSelector(
            label="带回的列（可选）",
            multiple=True,
            description="比如路名、方向、段长。选了的列会跟着挂到每个点上，下游不用再 join 一次。",
        ),
    )

    match: nd.Section = nd.Section(
        title="③ 怎么算匹配",
        description=(
            "半径内的候选里取最近的一个。\n"
            "超过「可信距离」的点仍然保留，只是标成 review，方便下游按 snap_status 筛掉。"
        ),
        radius=nd.NumericInput(label="搜索半径", default=50.0, min_value=0.0),
        unit=nd.SingleSelect(
            label="单位",
            options=[("meters", "米"), ("kilometers", "公里"), ("miles", "英里")],
            default="meters",
        ),
        ok_distance=nd.NumericInput(
            label="可信距离（超过标 review）", default=30.0, min_value=0.0
        ),
    )


class SnapToLayer(nd.CustomNodeBase):
    node_name: str = "Snap To Layer"
    node_category: str = "Spatial"
    node_icon: str = "snap_to_layer__icon.png"
    title: str = "吸附到图层"
    intro: str = (
        "把每个点拉到参考图层上最近的一个要素，给出吸附坐标、地面距离和沿线比例。"
        "参考图层从第二输入接进来，可以是任意来源的 shp / geojson / 表。"
    )
    author: str = "flowfile-local"
    version: str = "0.1.0"
    tags: list[str] = ["geospatial", "snap", "nearest", "join", "linear-reference"]

    number_of_inputs: int = 2
    input_labels: list[str] = ["点位", "参考图层"]
    number_of_outputs: int = 1

    settings_schema: SnapToLayerSettings = SnapToLayerSettings()

    example_inputs: list[dict[str, list]] = [
        {"lon": [120.8503, 120.7739], "lat": [31.2503, 31.3730]},
        {
            "geometry": [
                "LINESTRING (120.85 31.25, 120.86 31.26)",
                "LINESTRING (120.77 31.37, 120.78 31.38)",
            ],
            "seg_id": ["S1", "S2"],
        },
    ]
    example_settings: dict[str, dict] = {
        "points": {"lon_column": "lon", "lat_column": "lat"},
        "layer": {"geometry_column": "geometry", "key_column": "seg_id"},
        "match": {"radius": 100, "unit": "meters", "ok_distance": 50},
    }

    # ── settings helpers ────────────────────────────────────────────────────

    def _radius_m(self) -> float:
        match = self.settings_schema.match
        if match.radius.value is None:
            raise ValueError("请填写「搜索半径」。")
        unit = match.unit.value or "meters"
        if unit not in METRES_PER_UNIT:
            raise ValueError(f"单位 '{unit}' 不是以下之一：meters, kilometers, miles。")
        return float(match.radius.value) * METRES_PER_UNIT[unit]

    def _ok_m(self) -> float:
        value = self.settings_schema.match.ok_distance.value
        return float(value) if value is not None else self._radius_m()

    def _point_source(self, schema: dict) -> str:
        """'geom' when the points carry a shape column, 'lonlat' when they carry coordinates."""
        cfg = self.settings_schema.points
        geom = (cfg.geometry_column.value or "").strip()
        if geom and geom in schema:
            return "geom"
        lon = (cfg.lon_column.value or "").strip()
        lat = (cfg.lat_column.value or "").strip()
        if lon and lat and lon in schema and lat in schema:
            return "lonlat"
        raise ValueError(
            "点位输入里既没有选中的几何列，也没有可用的经度/纬度列。"
            "请在第一输入选一个几何列，或选经度、纬度两列。"
        )

    # ── geometry plumbing ───────────────────────────────────────────────────

    @staticmethod
    def _connect():
        import duckdb

        con = duckdb.connect()
        try:
            con.execute("INSTALL spatial")
            con.execute("LOAD spatial")
        except Exception as exc:  # pragma: no cover - offline machines
            con.close()
            raise RuntimeError(
                "无法加载 DuckDB 的 spatial 扩展（首次使用需要联网下载）。"
                "离线机器请把 spatial.duckdb_extension 预置到 DuckDB 的扩展目录。"
                f"底层错误：{exc}"
            ) from exc
        return con

    @staticmethod
    def _local_crs_sql(geom: str) -> str:
        """A metre-based system for a feature: its UTM zone, or azimuthal equidistant near the poles."""
        longitude = f"ST_X(ST_Centroid({geom}))"
        latitude = f"ST_Y(ST_Centroid({geom}))"
        zone = f"least(60, greatest(1, floor(({longitude} + 180.0) / 6.0)::INTEGER + 1))"
        polar = (
            f"'+proj=aeqd +lat_0=' || {latitude} || ' +lon_0=' || {longitude} "
            "|| ' +datum=WGS84 +units=m +no_defs'"
        )
        return (
            f"CASE WHEN {latitude} > 84.0 OR {latitude} < -80.0 THEN {polar} "
            f"ELSE 'EPSG:' || ((CASE WHEN {latitude} >= 0 THEN 32600 ELSE 32700 END) + {zone}) END"
        )

    @staticmethod
    def _envelope_sql(geom: str, metres: float) -> str:
        """The shape's box in degrees, grown by the distance, so the spatial index finds candidates."""
        latitude = f"ST_Y(ST_Centroid({geom}))"
        dy = f"{metres * 1.05} / 110574.0"
        dx = f"{metres * 1.05} / (111320.0 * greatest(cos(radians({latitude})), 0.01))"
        return (
            f"ST_MakeEnvelope(ST_XMin({geom}) - {dx}, ST_YMin({geom}) - {dy}, "
            f"ST_XMax({geom}) + {dx}, ST_YMax({geom}) + {dy})"
        )

    @staticmethod
    def _to_wkt(df: pl.DataFrame, name: str, con) -> pl.DataFrame:
        """Rewrite a binary WKB shape column as WKT text, so it stays readable downstream."""
        try:
            con.register("_wkb", df.select(pl.col(name).alias("g")).with_row_index("_i"))
            text = con.execute(
                "SELECT ST_AsText(ST_GeomFromWKB(g)) AS w FROM _wkb ORDER BY _i"
            ).pl()["w"]
        except Exception as exc:
            raise RuntimeError(f"无法读取 '{name}' 列里的图形：{exc}") from exc
        return df.with_columns(text.alias(name))

    def _normalise(self, df: pl.DataFrame, name: str, con) -> pl.DataFrame:
        """Make a shape column plain WKT text. Accepts WKT, hex WKB or binary WKB."""
        if df.schema[name] == pl.Binary:
            return self._to_wkt(df, name, con)
        df = df.with_columns(
            pl.when(pl.col(name).str.strip_chars() == "")
            .then(None)
            .otherwise(pl.col(name))
            .alias(name)
        )
        sample = df.get_column(name).drop_nulls().head(1).to_list()
        if sample:
            candidate = sample[0].strip()
            is_hex = len(candidate) % 2 == 0 and all(
                c in "0123456789abcdefABCDEF" for c in candidate
            )
            if is_hex:
                return self._to_wkt(
                    df.with_columns(pl.col(name).str.decode("hex", strict=False)), name, con
                )
        return df

    # ── the query ───────────────────────────────────────────────────────────

    def _sql(self, radius_m: float, has_key: bool, carry: list[tuple[str, str]]) -> str:
        layer_id = "s.lid" if has_key else "NULL"
        # The layer view already exposes the carried columns under their output names.
        carried = "".join(f', s."{dst}"' for _, dst in carry)
        carried_names = "".join(f', "{dst}"' for _, dst in carry)
        return f"""
        WITH candidates AS (
            SELECT p."{_ROW}" AS k,
                   {layer_id} AS lid{carried},
                   ST_Distance(
                       ST_Transform(p.g, 'EPSG:4326', p.zone, true),
                       ST_Transform(s.g, 'EPSG:4326', p.zone, true)
                   ) AS d,
                   ST_ClosestPoint(s.g, p.g) AS cp,
                   CASE WHEN ST_GeometryType(s.g) IN ('LINESTRING', 'MULTILINESTRING')
                        THEN ST_LineLocatePoint(ST_Force2D(s.g), p.g) END AS frac
            FROM _pts_z p
            JOIN _layer s ON ST_Intersects(p.env, s.g)
            WHERE ST_DWithin(
                ST_Transform(p.g, 'EPSG:4326', p.zone, true),
                ST_Transform(s.g, 'EPSG:4326', p.zone, true),
                {radius_m}
            )
        ),
        nearest AS (SELECT *, row_number() OVER (PARTITION BY k ORDER BY d) AS rn FROM candidates)
        SELECT k AS "{_ROW}",
               ST_X(cp) AS snap_lon, ST_Y(cp) AS snap_lat,
               d AS snap_dist_m, frac AS snap_frac,
               CAST(lid AS VARCHAR) AS snap_layer_id{carried_names}
        FROM nearest WHERE rn = 1
        """

    # ── execution ───────────────────────────────────────────────────────────

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        if len(inputs) < 2:
            raise ValueError(
                "「吸附到图层」需要两个输入：第一端口接点位，第二端口接参考图层。"
            )
        pts_lf, layer_lf = inputs[0], inputs[1]
        pts_schema = dict(pts_lf.collect_schema())
        mode = self._point_source(pts_schema)

        layer_cfg = self.settings_schema.layer
        layer_col = (layer_cfg.geometry_column.value or "").strip()
        if not layer_col:
            raise ValueError("请在第二输入里选择参考图层的几何列。")
        key_col = (layer_cfg.key_column.value or "").strip()
        carry_cols = [c for c in (layer_cfg.carry_columns.value or []) if c]

        layer_schema = dict(layer_lf.collect_schema())
        unknown = [c for c in carry_cols if c not in layer_schema]
        if unknown:
            raise ValueError(
                f"参考图层里没有这些列：{', '.join(unknown)}。"
                f"现有列：{', '.join(layer_schema)}"
            )
        # 同名时加后缀，绝不用图层的列覆盖调用方自己的列
        carry = [
            (src, f"{src}_layer" if src in pts_schema or src == "snap_layer_id" else src)
            for src in carry_cols
        ]
        carry_dtypes = [layer_schema[src] for src, _ in carry]

        radius_m = self._radius_m()
        ok_m = self._ok_m()

        out_schema = dict(pts_schema)
        out_schema.update({name: dtype for name, dtype in _OUTPUTS})
        out_schema.update(dict(zip([dst for _, dst in carry], carry_dtypes)))
        lock = threading.Lock()
        state: dict = {}

        def work(chunk: pl.DataFrame, con) -> pl.DataFrame:
            if "layer" not in state:
                layer = self._normalise(layer_lf.collect(), layer_col, con)
                if layer_col not in layer.columns:
                    raise ValueError(f"参考图层里没有 '{layer_col}' 这一列。")
                prepared = layer.select(
                    [
                        pl.col(layer_col).alias("g"),
                        (
                            pl.col(key_col).cast(pl.Utf8)
                            if key_col
                            else pl.lit(None, dtype=pl.Utf8)
                        ).alias("lid"),
                    ]
                    + [pl.col(src).alias(dst) for src, dst in carry]
                )
                con.register("_layer_raw", prepared)
                extra = "".join(f', "{dst}"' for _, dst in carry)
                con.execute(
                    "CREATE OR REPLACE TEMP VIEW _layer AS "
                    f"SELECT ST_GeomFromText(g) AS g, lid{extra} FROM _layer_raw WHERE g IS NOT NULL"
                )
                state["layer"] = True

            local = chunk.with_row_index(_ROW)
            if mode == "geom":
                geom_col = (self.settings_schema.points.geometry_column.value or "").strip()
                local = self._normalise(local, geom_col, con)
                points = local.select(pl.col(_ROW), pl.col(geom_col).alias("g"))
            else:
                lon = (self.settings_schema.points.lon_column.value or "").strip()
                lat = (self.settings_schema.points.lat_column.value or "").strip()
                points = local.select(
                    pl.col(_ROW),
                    pl.when(pl.col(lon).is_not_null() & pl.col(lat).is_not_null())
                    .then(
                        pl.format(
                            "POINT ({} {})",
                            pl.col(lon).cast(pl.Utf8),
                            pl.col(lat).cast(pl.Utf8),
                        )
                    )
                    .otherwise(None)
                    .alias("g"),
                )

            con.register("_pts_raw", points)
            con.execute(
                f"""
                CREATE OR REPLACE TEMP VIEW _pts_z AS
                SELECT "{_ROW}" AS "{_ROW}",
                       _g AS g,
                       {self._envelope_sql("_g", radius_m)} AS env,
                       ({self._local_crs_sql("_g")}) AS zone
                FROM (SELECT "{_ROW}", ST_GeomFromText(g) AS _g FROM _pts_raw WHERE g IS NOT NULL)
                """
            )
            matched = con.execute(self._sql(radius_m, bool(key_col), carry)).pl()

            out = local.join(matched, on=_ROW, how="left", maintain_order="left").drop(_ROW)
            status = (
                pl.when(pl.col("snap_dist_m").is_null())
                .then(pl.lit("nomatch", dtype=pl.Utf8))
                .when(pl.col("snap_dist_m") <= ok_m)
                .then(pl.lit("ok", dtype=pl.Utf8))
                .otherwise(pl.lit("review", dtype=pl.Utf8))
                .alias("snap_status")
            )
            casts = [
                pl.col("snap_lon").cast(pl.Float64),
                pl.col("snap_lat").cast(pl.Float64),
                pl.col("snap_dist_m").cast(pl.Float64),
                pl.col("snap_frac").cast(pl.Float64),
                pl.col("snap_layer_id").cast(pl.Utf8),
                status,
            ] + [pl.col(dst).cast(dtype) for (_, dst), dtype in zip(carry, carry_dtypes)]
            return out.with_columns(casts).select(list(out_schema))

        def apply(chunk: pl.DataFrame) -> pl.DataFrame:
            with lock:
                if "con" not in state:
                    state["con"] = self._connect()
                return work(chunk, state["con"])

        return pts_lf.map_batches(apply, schema=out_schema, streamable=True)
    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        """No database, no geometry work: the new columns as empty shells."""
        frame = inputs[0].with_columns(
            [pl.lit(None, dtype=dtype).alias(name) for name, dtype in _OUTPUTS]
        )
        if len(inputs) > 1:
            layer_schema = dict(inputs[1].collect_schema())
            pts_names = set(dict(inputs[0].collect_schema()))
            for src in (self.settings_schema.layer.carry_columns.value or []):
                if src in layer_schema:
                    dst = f"{src}_layer" if src in pts_names or src == "snap_layer_id" else src
                    frame = frame.with_columns(pl.lit(None, dtype=layer_schema[src]).alias(dst))
        return frame
