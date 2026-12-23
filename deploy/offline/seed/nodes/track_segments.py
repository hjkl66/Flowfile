"""Split a timed track into the small line segments between neighbouring points.

Counting vehicles per road segment needs the *path*, not the points: a track
sampled every 20 seconds jumps ~500 m, so most 100 m segments hold no sample at
all. One row per consecutive pair — a two-vertex LINESTRING plus the time it took
— can then be intersected with a road layer, and every segment the vehicle
actually crossed is found.

Pairs are dropped when the move is impossible (faster than the speed limit you
give) or when the track paused for too long, so GPS jumps and parked vehicles do
not paint lines across the map. That leaves the usual QGIS "points to path"
output, one hop at a time.

Coordinates stay in whatever system the input uses; put a coordinate-system
conversion before this node if the road layer uses another datum.
"""

import polars as pl

from flowfile import node_designer as nd

_EARTH_M = 6371000.0


class TrackSegmentsSettings(nd.NodeSettings):
    track: nd.Section = nd.Section(
        title="① 轨迹点",
        description=(
            "同一个轨迹的点用「轨迹 ID」分组（一般是车牌），按「时间」排序后，"
            "相邻两点连成一段线。\n"
            "留空轨迹 ID = 整张表当成一条轨迹，适合单车单次的数据。"
        ),
        track_id=nd.ColumnSelector(
            label="轨迹 ID 列",
            description="留空 = 整张表一条轨迹。",
        ),
        time_column=nd.ColumnSelector(
            label="时间列（决定先后顺序）", data_types=[nd.Types.AnyDate, nd.Types.String, nd.Types.Numeric], required=True
        ),
        time_kind=nd.SingleSelect(
            label="时间列的类型",
            options=[
                ("auto", "自动识别"),
                ("datetime", "日期时间"),
                ("epoch_ms", "毫秒时间戳（如 1762050154000）"),
                ("epoch_s", "秒时间戳"),
            ],
            default="auto",
            description="很多卡口/GPS 平台把时间存成毫秒数字或数字字符串，自动识别也能处理。",
        ),
        lon_column=nd.ColumnSelector(
            label="经度列", data_types=nd.Types.Numeric
        ),
        lat_column=nd.ColumnSelector(
            label="纬度列", data_types=nd.Types.Numeric
        ),
        coord_column=nd.ColumnSelector(
            label="合并坐标列（可选，优先于上面两列）",
            data_types=nd.Types.String,
            description="很多卡口或 GPS 平台把坐标存在一列里，如 31.68,120.73。选了这一列就不用再选经、纬两列。",
        ),
        coord_order=nd.SingleSelect(
            label="合并列里的顺序",
            options=[
                ("lat_lon", "纬度在前（31.68,120.73）"),
                ("lon_lat", "经度在前（120.73,31.68）"),
            ],
            default="lat_lon",
        ),
    )

    clean: nd.Section = nd.Section(
        title="② 剔除不合理的跳跃",
        description=(
            "定位漂移会让相邻两点隔开几十公里，连出来就是一条横穿城市的假线，"
            "会把沿途所有路段都算成「经过」。超过下面阈值的连线直接丢弃。\n"
            "时间断档（停车、信号丢失）也一并切断，避免长线段跨过整张图。"
        ),
        max_speed_kmh=nd.NumericInput(
            label="速度上限（km/h）",
            default=200.0,
            min_value=1.0,
            description="默认 200，普通高速足够；直升机式跳点会被剔除。",
        ),
        max_gap_s=nd.NumericInput(
            label="最大时间间隔（秒）",
            default=180.0,
            min_value=1.0,
            description="相邻两点超过这个间隔就断开，不再连线。",
        ),
        max_length_m=nd.NumericInput(
            label="单段最长距离（米）",
            default=2000.0,
            min_value=1.0,
            description="两个采样点之间最多允许连线多远。仅靠速度过滤挡不住「间隔几分钟跳到 20 公里外」的伪线，这条才是关键。",
        ),
        drop_still=nd.ToggleSwitch(
            label="丢弃原地不动的段",
            default=True,
            description="两点坐标相同（停车、重复上报）连不出有意义的线，默认丢掉。",
        ),
    )

    out: nd.Section = nd.Section(
        title="③ 输出",
        description="每行一段：几何线 + 起止时间 + 用时 + 距离 + 速度。",
        geometry_name=nd.TextInput(label="几何列名", default="seg_geometry"),
    )


class TrackSegments(nd.CustomNodeBase):
    node_name: str = "Track Segments"
    node_category: str = "Spatial"
    node_icon: str = "track_segments__icon.png"
    title: str = "轨迹分段"
    intro: str = (
        "把轨迹按相邻点切成一段段短连线，并算出每段的用时、距离和速度。"
        "路段流量、路径还原的第一步：点太稀时只看点位会大面积漏计，连成线才能和路网求交。"
    )
    author: str = "flowfile-local"
    version: str = "0.1.0"
    tags: list[str] = ["geospatial", "trajectory", "path", "segment", "speed"]

    number_of_inputs: int = 1
    input_labels: list[str] = ["轨迹点"]
    number_of_outputs: int = 1

    settings_schema: TrackSegmentsSettings = TrackSegmentsSettings()

    example_inputs: list[dict[str, list]] = [
        {
            "plate": ["苏E12345", "苏E12345", "苏E12345"],
            "t": ["2025-11-04 16:00:00", "2025-11-04 16:00:20", "2025-11-04 16:00:41"],
            "lon": [120.7201, 120.7256, 120.7312],
            "lat": [31.3102, 31.3140, 31.3179],
        }
    ]
    example_settings: dict[str, dict] = {
        "track": {"track_id": "plate", "time_column": "t", "lon_column": "lon", "lat_column": "lat"},
        "clean": {"max_speed_kmh": 200, "max_gap_s": 180, "max_length_m": 2000, "drop_still": True},
        "out": {"geometry_name": "seg_geometry"},
    }

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        track, ts, lon, lat, coord, coord_order, time_kind, max_speed, max_gap, max_len, drop_still, geom_name = (
            self._settings()
        )
        lf = inputs[0]
        schema = dict(lf.collect_schema())
        if ts not in schema:
            raise ValueError(f"「时间列」'{ts}' 不在数据里。现有列：{', '.join(schema)}")
        if coord:
            if coord not in schema:
                raise ValueError(f"「合并坐标列」'{coord}' 不在数据里。现有列：{', '.join(schema)}")
        else:
            for name, label in ((lon, "经度列"), (lat, "纬度列")):
                if name not in schema:
                    raise ValueError(f"「{label}」'{name}' 不在数据里。现有列：{', '.join(schema)}")
        if geom_name in schema:
            raise ValueError(f"数据里已经有 '{geom_name}' 这一列了，请换一个「几何列名」。")

        time_expr = self._time_expr(ts, schema, time_kind)
        track_col = pl.col(track) if track else pl.lit("1", dtype=pl.Utf8)
        if coord:
            parts = pl.col(coord).str.split(",")
            first = parts.list.get(0).cast(pl.Float64, strict=False)
            second = parts.list.get(1).cast(pl.Float64, strict=False)
            x = first if coord_order == "lon_lat" else second
            y = second if coord_order == "lon_lat" else first
        else:
            x = pl.col(lon).cast(pl.Float64, strict=False)
            y = pl.col(lat).cast(pl.Float64, strict=False)
        frame = (
            lf.select(
                track_col.cast(pl.Utf8).alias("_track"),
                time_expr.alias("_t"),
                x.alias("_x"),
                y.alias("_y"),
            )
            .filter(pl.col("_track").is_not_null() & pl.col("_t").is_not_null())
            .drop_nulls(["_x", "_y"])
            .sort(["_track", "_t"])
        )

        frame = frame.with_columns(
            pl.col("_x").shift(1).over("_track").alias("_px"),
            pl.col("_y").shift(1).over("_track").alias("_py"),
            pl.col("_t").shift(1).over("_track").alias("_pt"),
        ).filter(pl.col("_px").is_not_null())

        frame = frame.with_columns(
            (pl.col("_t").dt.epoch("ms") - pl.col("_pt").dt.epoch("ms")).alias("_dt_ms"),
            _haversine().alias("_dist_m"),
        )

        keep = (
            (pl.col("_dt_ms") > 0)
            & (pl.col("_dt_ms") <= max_gap * 1000)
            & (pl.col("_dist_m") <= max_len)
            & ((pl.col("_dist_m") / (pl.col("_dt_ms") / 1000.0)) <= max_speed / 3.6)
        )
        if drop_still:
            keep = keep & (pl.col("_dist_m") > 0)
        frame = frame.filter(keep)

        frame = frame.with_columns(
            pl.format(
                "LINESTRING ({} {}, {} {})",
                pl.col("_px"),
                pl.col("_py"),
                pl.col("_x"),
                pl.col("_y"),
            ).alias(geom_name)
        ).with_columns(
            pl.col("_track").alias("track_id"),
            pl.col("_pt").alias("t_start"),
            pl.col("_t").alias("t_end"),
            (pl.col("_dt_ms") / 1000.0).alias("dt_s"),
            pl.col("_dist_m").round(2).alias("dist_m"),
            (pl.col("_dist_m") / (pl.col("_dt_ms") / 1000.0) * 3.6).round(2).alias("speed_kmh"),
            # 段末点的坐标：下游做坐标系转换时，数值列与几何列会一起被换算
            pl.col("_x").alias("lon"),
            pl.col("_y").alias("lat"),
        )

        return frame.select(
            ["track_id", "t_start", "t_end", "dt_s", "dist_m", "speed_kmh", "lon", "lat", geom_name]
        )

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame | None:
        ts, geom_name = self._settings()[1], self._settings()[-1]
        dtype = pl.Datetime
        if inputs:
            dtype = dict(inputs[0].collect_schema()).get(ts, pl.Datetime)
        return pl.LazyFrame(
            schema={
                "track_id": pl.Utf8,
                "t_start": dtype,
                "t_end": dtype,
                "dt_s": pl.Float64,
                "dist_m": pl.Float64,
                "speed_kmh": pl.Float64,
                "lon": pl.Float64,
                "lat": pl.Float64,
                geom_name: pl.Utf8,
            }
        )

    def _time_expr(self, name: str, schema: dict, kind: str) -> pl.Expr:
        """The time column as a Datetime, whatever the source kept it in."""
        dtype = schema.get(name)
        if isinstance(dtype, pl.Datetime) or dtype == pl.Date:
            return pl.col(name).cast(pl.Datetime)
        if kind == "datetime":
            return pl.col(name).cast(pl.Datetime, strict=False)
        raw = pl.col(name).cast(pl.Int64, strict=False)
        if kind == "epoch_s":
            return (raw * 1000).cast(pl.Datetime("ms"))
        if kind == "epoch_ms":
            return raw.cast(pl.Datetime("ms"))
        # auto: 数字或数字字符串，按大小判断是秒还是毫秒
        return pl.when(raw > 100_000_000_000).then(raw.cast(pl.Datetime("ms"))).otherwise(
            (raw * 1000).cast(pl.Datetime("ms"))
        )

    def _settings(self) -> tuple[str, str, str, str, str, str, str, float, float, float, bool, str]:
        cfg = self.settings_schema
        ts = (cfg.track.time_column.value or "").strip()
        lon = (cfg.track.lon_column.value or "").strip()
        lat = (cfg.track.lat_column.value or "").strip()
        coord = (cfg.track.coord_column.value or "").strip()
        coord_order = cfg.track.coord_order.value or "lat_lon"
        time_kind = cfg.track.time_kind.value or "auto"
        if not ts:
            raise ValueError("「时间列」没有选，请选决定先后顺序的那一列。")
        if not coord and (not lon or not lat):
            raise ValueError("没选「合并坐标列」时，「经度列」和「纬度列」都要选。")
        max_speed = cfg.clean.max_speed_kmh.value
        max_gap = cfg.clean.max_gap_s.value
        max_len = cfg.clean.max_length_m.value
        if max_speed is None or float(max_speed) <= 0:
            raise ValueError("「速度上限」必须大于 0。")
        if max_gap is None or float(max_gap) <= 0:
            raise ValueError("「最大时间间隔」必须大于 0。")
        if max_len is None or float(max_len) <= 0:
            raise ValueError("「单段最长距离」必须大于 0。")
        geom_name = (cfg.out.geometry_name.value or "seg_geometry").strip() or "seg_geometry"
        return (
            (cfg.track.track_id.value or "").strip(),
            ts,
            lon,
            lat,
            coord,
            coord_order,
            time_kind,
            float(max_speed),
            float(max_gap),
            float(max_len),
            bool(cfg.clean.drop_still.value),
            geom_name,
        )


def _haversine() -> pl.Expr:
    """Ground distance in metres between the previous point and this one."""
    la1 = pl.col("_py").radians()
    la2 = pl.col("_y").radians()
    dlat = (la2 - la1) / 2
    dlon = (pl.col("_x").radians() - pl.col("_px").radians()) / 2
    h = dlat.sin() ** 2 + la1.cos() * la2.cos() * dlon.sin() ** 2
    return 2 * _EARTH_M * h.sqrt().clip(0, 1).arcsin()
