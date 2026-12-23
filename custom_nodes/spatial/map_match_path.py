"""轨迹补全（路网）：把稀疏的抓拍点/低采样点，沿真实路网还原成它驶过的每一段路。

两种点之间的路不再用直线连，而是走百路段图层搭出的图：先把每个点吸附到最近的路段，
再在路段端点构成的图上跑最短路。所以「抓拍点 1 在甲高速、抓拍点 2 在乙高速」也能得到
两条高速上被真实驶过的那一串百米段；三个点、往返（去程一段、回程一段）同样按时间顺序
一段段还原，回程会再算一遍同样的路段。
"""

import heapq
import math
from typing import Any

import polars as pl

from flowfile import node_designer as nd

METERS_PER_DEGREE = 111_320.0


class Settings(nd.NodeSettings):
    points: nd.Section = nd.Section(
        title="抓拍点 / GPS 点",
        description="每个点一行，按「车辆」分组、按「时间」排序后依次连线。",
        track_id=nd.ColumnSelector(
            label="车辆 / 轨迹编号",
            description="同一辆车的点靠这一列分组；没有就选一列重复值。",
            required=True,
        ),
        time_column=nd.ColumnSelector(
            label="时间列",
            description="决定点的先后顺序（也是回程与去程的区分依据）。",
            required=True,
        ),
        lon_column=nd.ColumnSelector(label="经度列", data_types=[nd.Types.Numeric]),
        lat_column=nd.ColumnSelector(label="纬度列", data_types=[nd.Types.Numeric]),
        coord_column=nd.ColumnSelector(
            label="经纬度合并列（可选）",
            description="像 '31.2,120.5' 这样经纬度在一列里时选它，就不用再选经度、纬度列。",
        ),
        coord_order=nd.SingleSelect(
            label="合并列顺序",
            options=[("lat_lon", "纬度,经度"), ("lon_lat", "经度,纬度")],
            default="lat_lon",
        ),
    )

    roads: nd.Section = nd.Section(
        title="路网（右侧输入）",
        description="用来还原路径的路段图层：通常是百米段或路网线。属性列会带到结果里。",
        geometry_column=nd.ColumnSelector(
            label="路网几何列",
            data_types=[nd.Types.String, nd.Types.Binary],
            required=True,
        ),
        keep_columns=nd.ColumnSelector(
            label="保留属性列",
            description="写进结果的路网字段，例如路段编号、名称、方向。",
            multiple=True,
        ),
    )

    match: nd.Section = nd.Section(
        title="匹配条件",
        max_snap_m=nd.NumericInput(
            label="吸附距离上限（米）",
            description="点离最近路段超过这个距离就不匹配（多半是漂移点）。",
            default=300.0,
            min_value=10.0,
        ),
        direct_m=nd.NumericInput(
            label="直接连线的距离（米）",
            description="两点相距小于这个值时按相邻路段直接取，不再跑最短路（点很密时快很多）。",
            default=150.0,
            min_value=1.0,
        ),
        max_speed_kmh=nd.NumericInput(
            label="最大合理速度（km/h）",
            description="两点之间的等价速度超过它，认为中间有断点，这一段不还原。",
            default=200.0,
            min_value=1.0,
        ),
        min_move_m=nd.NumericInput(
            label="最小位移（米）",
            description="两点间直线距离小于它就当作原地停留（停车、怠速），不算驶过。",
            default=30.0,
            min_value=0.0,
        ),
        max_gap_s=nd.NumericInput(
            label="最大时间间隔（秒）",
            description="相邻两点超过这个间隔就断开，不再沿路网补全，避免停车/信号丢失产生跨路网假路线。",
            default=300.0,
            min_value=1.0,
        ),
    )

    out: nd.Section = nd.Section(
        title="输出",
        geometry_column=nd.TextInput(
            label="输出几何列名",
            description="把路段本身的形状带出来，方便直接接地图预览。",
            default="geometry",
        ),
        dedupe=nd.ToggleSwitch(
            label="相邻重复路段只留一次",
            description="点很密时会连续穿过同一个百米段，打开后每段只出现一次（时间和长度合并）。",
            default=True,
        ),
        interpolate=nd.ToggleSwitch(
            label="按距离插值时间",
            description="给每段算出进入时间，下游做 5 分钟分箱更准。",
            default=True,
        ),
    )


class MapMatchPath(nd.CustomNodeBase):
    node_name: str = "Map Match Path"
    node_category: str = "Spatial"
    node_icon: str = "map_match_path__icon.png"
    title: str = "轨迹补全（路网）"
    intro: str = (
        "把稀疏的点沿真实路网连起来：点在甲高速、下一个点在乙高速，也能得到两条高速上"
        "真实驶过的每一段路；去程、回程各算一次，直接用来统计路段流量。"
    )
    author: str = "flowfile-local"
    version: str = "0.1.0"
    tags: list[str] = ["geospatial", "map matching", "routing", "trajectory"]
    number_of_inputs: int = 2
    input_labels: list[str] = ["抓拍点", "路网"]

    settings_schema: Settings = Settings()

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _time_expr(frame: pl.DataFrame, column: str, kind: str = "auto") -> pl.Expr:
        """Read a time column whatever it holds: datetime, text, or epoch numbers.

        A text column is tried as epoch digits first: GPS exports put ``1762050154000``
        there, and parsing that as a date would only yield nulls.
        """
        raw = pl.col(column)
        dtype = frame.schema[column]
        if dtype == pl.Datetime:
            return raw
        text = raw.cast(pl.Utf8)
        number = text.cast(pl.Int64, strict=False)
        if kind == "epoch_s":
            seconds = number * 1_000_000
        elif kind == "epoch_ms":
            seconds = number * 1_000
        else:
            # 1e11 separates seconds from milliseconds (year 5138 vs 1970)
            seconds = (
                pl.when(number > 100_000_000_000)
                .then(number * 1_000)
                .otherwise(number * 1_000_000)
            )
        parsed = text.str.to_datetime(strict=False).fill_null(
            text.str.replace(r"\.\d+$", "").str.to_datetime("%Y-%m-%d %H:%M:%S", strict=False)
        )
        return pl.coalesce([seconds.cast(pl.Datetime("us")), parsed])

    @staticmethod
    def _haversine(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
        r = 6_371_008.8
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dp = p2 - p1
        dl = math.radians(lon2 - lon1)
        a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        return 2 * r * math.asin(min(1.0, math.sqrt(a)))

    def _project(self, px: float, py: float, ax: float, ay: float, bx: float, by: float):
        """Fraction along a-b closest to p, plus that distance in metres."""
        dx, dy = bx - ax, by - ay
        span = dx * dx + dy * dy
        t = 0.0 if span == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / span))
        cx, cy = ax + t * dx, ay + t * dy
        return t, self._haversine(px, py, cx, cy)

    def _build_graph(self, roads: pl.DataFrame, geometry_column: str):
        """Vertices keyed by rounded coordinate, edges as (a, b, seg_index, length_m)."""
        import shapely

        edges: list[tuple] = []
        parts: list[list[tuple[float, float]]] = []
        geoms = shapely.from_wkt(roads[geometry_column].to_list())
        for index, geom in enumerate(geoms):
            if geom is None or geom.is_empty:
                parts.append([])
                continue
            if geom.geom_type in ("MultiLineString", "GeometryCollection"):
                lines = [g for g in geom.geoms if g.geom_type == "LineString"]
            elif geom.geom_type == "LineString":
                lines = [geom]
            else:
                lines = []
            coords: list[tuple[float, float]] = []
            for line in lines:
                coords.extend(shapely.get_coordinates(line).tolist())
            parts.append(coords)
            if len(coords) >= 2:
                a = (round(coords[0][0], 6), round(coords[0][1], 6))
                b = (round(coords[-1][0], 6), round(coords[-1][1], 6))
                length = float(shapely.length(geom) * METERS_PER_DEGREE)
                edges.append((a, b, index, max(length, 0.5)))

        graph: dict[tuple, list[tuple]] = {}
        for a, b, index, length in edges:
            graph.setdefault(a, []).append((b, index, length))
            graph.setdefault(b, []).append((a, index, length))

        # A coarse grid keeps "nearest edge" cheap: a 0.01° cell is about 1.1 km. Every edge is
        # stamped into each cell it crosses, not only where its vertices fall, so a long line
        # is still found from a point beside its middle.
        grid: dict[tuple[int, int], set[int]] = {}
        cell = 0.01
        for index, coords in enumerate(parts):
            for (ax, ay), (bx, by) in zip(coords, coords[1:]):
                steps = int(max(abs(bx - ax), abs(by - ay)) / cell) + 1
                for step in range(steps + 1):
                    x = ax + (bx - ax) * step / steps
                    y = ay + (by - ay) * step / steps
                    grid.setdefault((int(x // cell), int(y // cell)), set()).add(index)
        return graph, edges, parts, grid, cell

    def _nearest_edge(self, px: float, py: float, edges, parts, grid, cell):
        """Index of the closest road row, the fraction along it, and the distance."""
        best = (None, 0.0, math.inf)
        cx, cy = int(px // cell), int(py // cell)
        seen: set[int] = set()
        for radius in range(0, 13):
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    for index in grid.get((cx + dx, cy + dy), ()):
                        if index in seen:
                            continue
                        seen.add(index)
                        coords = parts[index]
                        for (ax, ay), (bx, by) in zip(coords, coords[1:]):
                            t, distance = self._project(px, py, ax, ay, bx, by)
                            if distance < best[2]:
                                best = (index, t, distance)
            # One extra ring after the first hit: a neighbour cell may hold a closer edge.
            if best[0] is not None and radius >= 1:
                break
        return best

    def _route(self, graph, start, goal, cache):
        """Shortest path between two vertices: (metres, [seg_index, ...])."""
        if start == goal:
            return 0.0, []
        key = (start, goal)
        if key in cache:
            return cache[key]
        distances = {start: 0.0}
        previous: dict[Any, tuple] = {}
        queue = [(0.0, start)]
        done: set = set()
        while queue:
            cost, node = heapq.heappop(queue)
            if node in done:
                continue
            done.add(node)
            if node == goal:
                break
            for neighbour, index, length in graph.get(node, ()):
                if neighbour in done:
                    continue
                candidate = cost + length
                if candidate < distances.get(neighbour, math.inf):
                    distances[neighbour] = candidate
                    previous[neighbour] = (node, index)
                    heapq.heappush(queue, (candidate, neighbour))
        if goal not in distances:
            cache[key] = (math.inf, [])
            return cache[key]
        path: list[int] = []
        cursor = goal
        while cursor in previous:
            cursor, index = previous[cursor]
            path.append(index)
        path.reverse()
        cache[key] = (distances[goal], path)
        return cache[key]

    # ---------------------------------------------------------------- process
    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        cfg = self.settings_schema
        track = (cfg.points.track_id.value or "").strip()
        time_column = (cfg.points.time_column.value or "").strip()
        if not track or not time_column:
            raise ValueError("「车辆 / 轨迹编号」和「时间列」都要选。")

        points = inputs[0].collect()
        roads = inputs[1].collect() if len(inputs) > 1 else None
        if roads is None or roads.height == 0:
            raise ValueError("右侧输入要接路网图层（百米段 / 路网线）。")

        lon_column = (cfg.points.lon_column.value or "").strip()
        lat_column = (cfg.points.lat_column.value or "").strip()
        coord_column = (cfg.points.coord_column.value or "").strip()
        if coord_column:
            parts = pl.col(coord_column).cast(pl.Utf8).str.split(",")
            first = parts.list.get(0).cast(pl.Float64, strict=False)
            second = parts.list.get(1).cast(pl.Float64, strict=False)
            if (cfg.points.coord_order.value or "lat_lon") == "lon_lat":
                points = points.with_columns(first.alias("__lon__"), second.alias("__lat__"))
            else:
                points = points.with_columns(second.alias("__lon__"), first.alias("__lat__"))
            lon_column, lat_column = "__lon__", "__lat__"
        for label, column in (("经度列", lon_column), ("纬度列", lat_column)):
            if column not in points.columns:
                raise ValueError(f"「{label}」列 '{column}' 不在抓拍点数据里。")

        points = (
            points.with_columns(
                self._time_expr(points, time_column).alias("__t__"),
                pl.col(lon_column).cast(pl.Float64, strict=False).alias("__lon__"),
                pl.col(lat_column).cast(pl.Float64, strict=False).alias("__lat__"),
            )
            .filter(pl.col("__t__").is_not_null() & pl.col("__lon__").is_not_null() & pl.col("__lat__").is_not_null())
            .sort([track, "__t__"])
        )

        geometry_column = (cfg.roads.geometry_column.value or "").strip()
        if geometry_column not in roads.columns:
            raise ValueError(
                f"「路网几何列」'{geometry_column}' 不在路网数据里。现有列：{', '.join(roads.columns)}"
            )
        keep = [c for c in (cfg.roads.keep_columns.value or []) if c in roads.columns]
        geometry_name = (cfg.out.geometry_column.value or "geometry").strip() or "geometry"
        roads = roads.with_row_index("__row__")

        graph, edges, parts, grid, cell = self._build_graph(roads, geometry_column)
        max_snap = float(cfg.match.max_snap_m.value or 300.0)
        direct_m = float(cfg.match.direct_m.value or 150.0)
        max_speed = float(cfg.match.max_speed_kmh.value or 200.0) / 3.6
        min_move = float(cfg.match.min_move_m.value or 30.0)
        max_gap = float(cfg.match.max_gap_s.value or 300.0)
        cache: dict = {}

        rows: list[dict] = []
        edge_of_row = {e[2]: e for e in edges}
        dropped_snap = 0
        dropped_gap = 0
        dropped_speed = 0
        dropped_route = 0

        # Most pairs in a dense feed snap to the same edge twice; the lookup is the hot spot.
        snap_cache: dict = {}

        def snap(lon: float, lat: float):
            key = (round(lon, 5), round(lat, 5))
            hit = snap_cache.get(key)
            if hit is None:
                hit = snap_cache[key] = self._nearest_edge(lon, lat, edges, parts, grid, cell)
            return hit

        for (vehicle,), group in points.group_by([track], maintain_order=True):
            sequence = group.select(["__t__", "__lon__", "__lat__"]).rows()
            for (t0, lon0, lat0), (t1, lon1, lat1) in zip(sequence, sequence[1:]):
                dt = (t1 - t0).total_seconds()
                if dt <= 0:
                    continue
                if dt > max_gap:
                    dropped_gap += 1
                    continue
                straight = self._haversine(lon0, lat0, lon1, lat1)
                if straight < min_move:
                    continue
                if straight > max_speed * dt:
                    dropped_speed += 1
                    continue
                first = snap(lon0, lat0)
                last = snap(lon1, lat1)
                if first[0] is None or last[0] is None or first[2] > max_snap or last[2] > max_snap:
                    dropped_snap += 1
                    continue

                if first[0] == last[0]:
                    traversed = [first[0]]
                    total = max(straight, 1.0)
                elif straight < direct_m:
                    # Points this close sit on one road: no routing needed, and the next
                    # pair picks the neighbours up. This is what keeps a dense GPS feed fast.
                    traversed = [first[0], last[0]] if first[0] != last[0] else [first[0]]
                    total = max(straight, 1.0)
                else:
                    start_edge = edge_of_row[first[0]]
                    end_edge = edge_of_row[last[0]]
                    best = (math.inf, None)
                    for start_node, start_offset in (
                        (start_edge[0], first[1] * start_edge[3]),
                        (start_edge[1], (1 - first[1]) * start_edge[3]),
                    ):
                        for end_node, end_offset in (
                            (end_edge[0], last[1] * end_edge[3]),
                            (end_edge[1], (1 - last[1]) * end_edge[3]),
                        ):
                            distance, path = self._route(graph, start_node, end_node, cache)
                            total = distance + start_offset + end_offset
                            if total < best[0]:
                                best = (total, [first[0]] + path + [last[0]])
                    if best[1] is None:
                        dropped_route += 1
                        continue
                    traversed, total = best[1], best[0]
                    if straight > direct_m * 2 and total > straight * 8:
                        # A detour that long means the two points were never on one road.
                        dropped_speed += 1
                        continue

                if total > max_speed * dt:
                    # Check routed length (not just straight distance) against the speed limit;
                    # otherwise a long time gap can be routed into a huge phantom path.
                    dropped_speed += 1
                    continue

                length_sum = sum(edge_of_row[i][3] for i in traversed) or 1.0
                walked = 0.0
                average_speed = round((length_sum / max(dt, 0.001)) * 3.6, 1)
                for index in traversed:
                    edge = edge_of_row[index]
                    walked += edge[3]
                    stamp = t0 + (t1 - t0) * (walked / length_sum) if cfg.out.interpolate.value else None
                    row = {
                        track: vehicle,
                        "seq": len(rows),
                        "t_start": stamp,
                        "t_end": t1 if index == traversed[-1] else None,
                        "dist_m": round(edge[3], 1),
                        "speed_kmh": average_speed,
                    }
                    for column in keep:
                        row[column] = roads[column][int(edge[2])]
                    row[geometry_name] = roads[geometry_column][int(edge[2])]
                    rows.append(row)

        dropped_total = dropped_snap + dropped_gap + dropped_speed + dropped_route
        try:
            flowfile_ctx.log_info(  # noqa: F821
                f"路网还原：{points.height} 个点 → 输出 {len(rows)} 段；丢弃 {dropped_total} 对相邻点"
                f"（吸附失败 {dropped_snap}、间隔过大 {dropped_gap}、速度/绕路 {dropped_speed}、无路网路径 {dropped_route}）"
            )
        except Exception:
            pass
        if not rows:
            raise ValueError(
                "一段路都没还原出来：检查吸附距离上限、点是否落在路网附近，"
                f"或把「吸附距离上限」调大（本次丢了 {dropped_total} 段相邻点："
                f"吸附失败 {dropped_snap}、间隔过大 {dropped_gap}、速度/绕路 {dropped_speed}、无路径 {dropped_route}）。"
            )

        schema = {
            track: points.schema[track],
            "seq": pl.Int64,
            "t_start": pl.Datetime("us"),
            "t_end": pl.Datetime("us"),
            "dist_m": pl.Float64,
            "speed_kmh": pl.Float64,
        }
        for column in keep:
            schema[column] = roads.schema[column]
        schema[geometry_name] = roads.schema[geometry_column]
        out = pl.DataFrame(rows, schema=schema, strict=False)
        segment_column = "seg_id" if "seg_id" in out.columns else None
        if cfg.out.dedupe.value and segment_column:
            # Dense points cross the same 100 m segment several times in a row; keep one row
            # per pass, with the run's first entry and last exit time.
            kept: list[dict] = []
            for row in out.to_dicts():
                previous = kept[-1] if kept else None
                if (
                    previous is not None
                    and previous[track] == row[track]
                    and previous[segment_column] == row[segment_column]
                ):
                    if row["t_end"] is not None:
                        previous["t_end"] = row["t_end"]
                    continue
                kept.append(row)
            out = pl.DataFrame(kept, schema=out.schema, strict=False)
        return out.lazy()

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame | None:
        first = inputs[0]
        cfg = self.settings_schema
        track = (cfg.points.track_id.value or "").strip() or "track_id"
        keep = list(cfg.roads.keep_columns.value or [])
        columns = {
            track: first.collect_schema().get(track, pl.Utf8),
            "seq": pl.Int64,
            "t_start": pl.Datetime("us"),
            "t_end": pl.Datetime("us"),
            "dist_m": pl.Float64,
            "speed_kmh": pl.Float64,
        }
        for column in keep:
            columns[column] = pl.Utf8
        columns[(cfg.out.geometry_column.value or "geometry").strip() or "geometry"] = pl.Utf8
        return pl.LazyFrame(schema=columns)
