"""Sample a line every N metres and hand back the sample points, one per row.

This is the step between a trajectory and a segment match: a GPS track is a few
sparse vertices, and matching those vertices alone would skip every segment the
car passed between them. Sampling along the line first gives a point every few
tens of metres, which ``Snap To Layer`` can then attribute to the right segments.

The sampling is done in a metre-based projection (the line's own UTM zone), so
"N metres" means N metres on the ground, not N degrees. Spacing is capped so a
line shorter than the step still yields its start and end.

Output is one row per sample point, carrying the caller's key column so several
tracks can be told apart after the points are mixed back together.
"""

import threading

import polars as pl

from flowfile import node_designer as nd

_ROW = "__ff_densify_row__"

_OUTPUTS: tuple[tuple[str, type], ...] = (
    ("vertex_index", pl.Int64),
    ("lon", pl.Float64),
    ("lat", pl.Float64),
    ("geometry", pl.Utf8),
)


class LineDensifySettings(nd.NodeSettings):
    main: nd.Section = nd.Section(
        title="线",
        description=(
            "输入每行李一条线。按「间距」沿线取样，输出每个采样点一行。\n"
            "轨迹的下游通常接「吸附到图层」，把采样点分到百米段上。"
        ),
        geometry_column=nd.ColumnSelector(
            label="几何列", data_types=["Binary", "String"], required=True
        ),
        key_column=nd.ColumnSelector(
            label="携带的 ID 列（可选）",
            description="比如轨迹 ID。它会出现在每个输出点上，方便之后按轨迹聚合。",
        ),
    )

    sample: nd.Section = nd.Section(
        title="取样",
        description="间距越小越准，点数也越多。百米段场景下 20~50 米通常够用。",
        spacing=nd.NumericInput(label="间距（米）", default=25.0, min_value=1.0),
    )


class LineDensify(nd.CustomNodeBase):
    node_name: str = "Densify To Points"
    node_category: str = "Spatial"
    node_icon: str = "line_densify__icon.png"
    title: str = "线加密取点"
    intro: str = (
        "每隔 N 米沿线取一个点，输出每个点一行（带经纬度与 WKT）。"
        "把稀疏轨迹变成密集点，才能不漏段地吸附到百米段上。"
    )
    author: str = "flowfile-local"
    version: str = "0.1.0"
    tags: list[str] = ["geospatial", "densify", "sample", "line", "trajectory"]

    number_of_inputs: int = 1
    number_of_outputs: int = 1

    settings_schema: LineDensifySettings = LineDensifySettings()

    example_inputs: list[dict[str, list]] = [
        {"track_id": ["A"], "geometry": ["LINESTRING (120.85 31.25, 120.86 31.25)"]}
    ]
    example_settings: dict[str, dict] = {
        "main": {"geometry_column": "geometry", "key_column": "track_id"},
        "sample": {"spacing": 25},
    }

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
                f"离线机器请预置 spatial.duckdb_extension。底层错误：{exc}"
            ) from exc
        return con

    @staticmethod
    def _local_crs_sql(geom: str) -> str:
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

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        cfg = self.settings_schema.main
        geom_col = (cfg.geometry_column.value or "").strip()
        if not geom_col:
            raise ValueError("请选择线的几何列。")
        key_col = (cfg.key_column.value or "").strip()
        spacing = self.settings_schema.sample.spacing.value
        if spacing is None or float(spacing) <= 0:
            raise ValueError("请填写正的「间距（米）」。")
        spacing_m = float(spacing)

        lf = inputs[0]
        schema = dict(lf.collect_schema())
        if geom_col not in schema:
            raise ValueError(f"几何列 '{geom_col}' 不在数据里。现有列：{', '.join(schema)}")
        if key_col and key_col not in schema:
            raise ValueError(f"ID 列 '{key_col}' 不在数据里。现有列：{', '.join(schema)}")

        lock = threading.Lock()
        state: dict = {}

        def work(chunk: pl.DataFrame, con) -> pl.DataFrame:
            local = chunk.with_row_index(_ROW).with_columns(pl.col(_ROW).cast(pl.Int64))
            prepared = local.select(
                [
                    pl.col(_ROW),
                    pl.when(pl.col(geom_col).cast(pl.Utf8).str.strip_chars() == "")
                    .then(None)
                    .otherwise(pl.col(geom_col).cast(pl.Utf8))
                    .alias("g"),
                    (pl.col(key_col) if key_col else pl.lit(None, dtype=pl.Utf8)).alias("kid"),
                ]
            )
            con.register("_lines", prepared)
            crs = self._local_crs_sql("_g")
            made = con.execute(
                f"""
                WITH z AS (
                    SELECT "{_ROW}" AS r, kid, _g AS g, ({crs}) AS zone
                    FROM (SELECT "{_ROW}", kid, ST_GeomFromText(g) AS _g FROM _lines WHERE g IS NOT NULL)
                ),
                sampled AS (
                    SELECT r, kid,
                        ST_Transform(
                            ST_LineInterpolatePoints(
                                ST_Transform(g, 'EPSG:4326', zone, true),
                                least(1.0, {spacing_m} / greatest(ST_Length(ST_Transform(g, 'EPSG:4326', zone, true)), {spacing_m})),
                                true
                            ),
                            zone, 'EPSG:4326', true
                        ) AS mp
                    FROM z
                )
                SELECT r AS "{_ROW}", kid,
                       CAST(COALESCE((d.path)[1], 1) AS BIGINT) - 1 AS vertex_index,
                       ST_X(d.geom) AS lon, ST_Y(d.geom) AS lat,
                       ST_AsText(d.geom) AS geometry
                FROM (SELECT r, kid, unnest(ST_Dump(mp)) AS d FROM sampled)
                ORDER BY r, vertex_index
                """
            ).pl()
            out = local.join(made, on=_ROW, how="inner", maintain_order="left")
            if key_col:
                out = out.with_columns(pl.col("kid").alias(key_col))
            return out.select(
                ([key_col] if key_col else []) + ["vertex_index", "lon", "lat", "geometry"]
            )

        def apply(chunk: pl.DataFrame) -> pl.DataFrame:
            with lock:
                if "con" not in state:
                    state["con"] = self._connect()
                return work(chunk, state["con"])

        out_schema = dict.fromkeys([key_col] if key_col else [], pl.Utf8)
        out_schema.update({name: dtype for name, dtype in _OUTPUTS})
        return lf.map_batches(apply, schema=out_schema, streamable=True)

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        key_col = (self.settings_schema.main.key_column.value or "").strip()
        schema = dict.fromkeys([key_col] if key_col else [], pl.Utf8)
        schema.update({name: dtype for name, dtype in _OUTPUTS})
        return pl.LazyFrame(schema=schema)
