"""Turn a table of timed points into one line per track (a trajectory).

One row in, one line out. Order comes from a time column, so a shuffled input
still yields a correct path — the same thing QGIS does when you "points to path".

The output is a plain WKT LINESTRING, the shared geospatial contract of this
operator family, so it feeds straight into "Densify To Points" and "Snap To
Layer".

A track with a single point is dropped rather than emitted as a one-vertex
"line" that every geometry function would refuse.
"""

import polars as pl

from flowfile import node_designer as nd


class TracksToLineSettings(nd.NodeSettings):
    main: nd.Section = nd.Section(
        title="轨迹点",
        description=(
            "同一个轨迹的所有点用「轨迹 ID」分组，按「时间」排序后连成一条线。\n"
            "有几何列就用几何列，没有就选经度、纬度两列。"
        ),
        track_id=nd.ColumnSelector(
            label="轨迹 ID 列",
            description="留空 = 整张表当成一条轨迹（单车/单次的抓拍数据就是这种）。",
        ),
        time_column=nd.ColumnSelector(
            label="排序或时间列（决定点的顺序）",
            data_types=[nd.Types.AnyDate, nd.Types.Numeric],
            required=True,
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

    out: nd.Section = nd.Section(
        title="输出",
        description="每行一条轨迹。只有一个点的轨迹会被丢掉（构不成线）。",
        geometry_name=nd.TextInput(label="几何列名", default="track_geometry"),
    )


class TracksToLine(nd.CustomNodeBase):
    node_name: str = "Tracks To Line"
    node_category: str = "Spatial"
    node_icon: str = "tracks_to_line__icon.png"
    title: str = "轨迹→线"
    intro: str = (
        "把带时间的点按轨迹 ID 分组、按时间排序，连成一条 LINESTRING。"
        "输出每行一条轨迹，可直接接「线加密取点」和「吸附到图层」。"
    )
    author: str = "flowfile-local"
    version: str = "0.1.0"
    tags: list[str] = ["geospatial", "track", "trajectory", "line", "points-to-path"]

    number_of_inputs: int = 1
    number_of_outputs: int = 1

    settings_schema: TracksToLineSettings = TracksToLineSettings()

    example_inputs: list[dict[str, list]] = [
        {
            "car": ["A", "A", "A", "B"],
            "ts": [1, 2, 3, 1],
            "lon": [120.85, 120.851, 120.852, 120.9],
            "lat": [31.25, 31.251, 31.252, 31.3],
        }
    ]
    example_settings: dict[str, dict] = {
        "main": {"track_id": "car", "time_column": "ts", "lon_column": "lon", "lat_column": "lat"},
        "out": {"geometry_name": "track_geometry"},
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

    def _names(self) -> tuple[str, str, str, str, str]:
        cfg = self.settings_schema.main
        return (
            (cfg.track_id.value or "").strip(),
            (cfg.time_column.value or "").strip(),
            (cfg.geometry_column.value or "").strip(),
            (cfg.lon_column.value or "").strip(),
            (cfg.lat_column.value or "").strip(),
        )

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        track, ts, geom, lon, lat = self._names()
        if not ts:
            raise ValueError("请选择决定点顺序的列（时间或序号）。")

        df = inputs[0].collect()
        schema = dict(df.schema)
        if ts not in schema:
            raise ValueError(f"排序列 '{ts}' 不在数据里。现有列：{', '.join(schema)}")
        if track and track not in schema:
            raise ValueError(f"轨迹 ID 列 '{track}' 不在数据里。现有列：{', '.join(schema)}")

        if geom and geom in schema:
            if schema[geom] == pl.Binary:
                raise ValueError(
                    "二进制的几何列暂不支持；请先用「读取空间数据」或「坐标→点」得到 WKT 文本列。"
                )
            point_sql = 'ST_GeomFromText("g")'
            prepared = df.select(
                (pl.col(track) if track else pl.lit("1", dtype=pl.Utf8)).alias("tid"),
                pl.col(ts).alias("ts"),
                pl.col(geom).alias("g"),
            )
        elif lon and lat and lon in schema and lat in schema:
            point_sql = 'ST_Point(CAST("x" AS DOUBLE), CAST("y" AS DOUBLE))'
            prepared = df.select(
                (pl.col(track) if track else pl.lit("1", dtype=pl.Utf8)).alias("tid"),
                pl.col(ts).alias("ts"),
                pl.col(lon).alias("x"),
                pl.col(lat).alias("y"),
            )
        else:
            raise ValueError("没有可用的几何列，也没有可用的经度/纬度列。")

        prepared = prepared.filter(pl.col("tid").is_not_null() & pl.col("ts").is_not_null())
        con = self._connect()
        try:
            con.register("_track_pts", prepared)
            out = con.execute(
                f"""
                SELECT CAST(tid AS VARCHAR) AS track_id,
                       ST_AsText(ST_MakeLine(array_agg({point_sql} ORDER BY ts))) AS track_geometry,
                       count(*) AS point_count,
                       min(ts) AS order_start,
                       max(ts) AS order_end
                FROM _track_pts
                GROUP BY tid
                HAVING count(*) >= 2
                ORDER BY track_id
                """
            ).pl()
        finally:
            con.close()

        name = (self.settings_schema.out.geometry_name.value or "track_geometry").strip() or "track_geometry"
        out = out.rename({"track_geometry": name})
        return out.lazy()

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        name = (self.settings_schema.out.geometry_name.value or "track_geometry").strip() or "track_geometry"
        order_dtype = pl.Utf8
        if inputs:
            ts = (self.settings_schema.main.time_column.value or "").strip()
            order_dtype = dict(inputs[0].collect_schema()).get(ts, pl.Utf8)
        return pl.LazyFrame(
            schema={
                "track_id": pl.Utf8,
                name: pl.Utf8,
                "point_count": pl.Int64,
                "order_start": order_dtype,
                "order_end": order_dtype,
            }
        )
