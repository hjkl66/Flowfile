"""Pick an area on a map and get it back as a shape you can filter another table with.

One node covers the three ways people name an area: click districts on the map, drag a box or
draw a polygon over your data, or paste coordinates you already have. Whatever you pick comes
out as a table of shapes, which is exactly what Spatial Join's second input wants.
"""

import html
import json
import math

import polars as pl
from flowfile import node_designer as nd


class MapAreaSettings(nd.NodeSettings):
    howto: nd.Section = nd.Section(
        title="怎么用（3 步）",
        description=(
            "① 在「行政区划文件」里选一个 .geojson（如 517.geojson）；也可以不选，把「读取空间数据」的输出接到本节点。\n"
            "② 运行一次本节点，让地图生成出来。\n"
            "③ 点「在地图上选范围」按钮，在弹窗里点选要的区/乡，关闭弹窗后点「应用」保存，再运行一次。"
        ),
    )

    data: nd.Section = nd.Section(
        title="① 数据：行政区划文件",
        description=(
            "先选行政区划文件，再点下面蓝色的「在地图上选范围」按钮打开地图点选。\n"
            "本节点直接读 GeoJSON，不用再拖「读取空间数据」；也可以把面数据接到本节点（上游优先）。"
            "Shapefile / GeoParquet 等请用「读取空间数据」节点接上来。"
        ),
        boundary_path=nd.FilePicker(
            label="行政区划文件（GeoJSON，可直接选）",
            default="",
            placeholder="选择 517.geojson 等工作区文件",
            file_types=["geojson", "json"],
        ),
        geometry_column=nd.ColumnSelector(label="几何列", data_types=["Binary", "String"]),
        lon_column=nd.ColumnSelector(label="经度列（无几何列时使用）", data_types=[nd.Types.Numeric]),
        lat_column=nd.ColumnSelector(label="纬度列（无几何列时使用）", data_types=[nd.Types.Numeric]),
        label_columns=nd.ColumnSelector(label="悬停显示 / 点选名称", multiple=True),
        max_features=nd.NumericInput(label="最多绘制", default=20000.0, min_value=1.0),
    )

    pick: nd.Section = nd.Section(
        title="② 范围（地图点选会自动填写）",
        description=(
            "「范围来源」决定读哪一组设置：\n"
            "· 点选面：用上面选的行政区划文件（或接进来的面数据），在地图上点选若干面，选中的面会自动填到「已选」；\n"
            "· 地图画框：在地图上拖矩形或逐点点出多边形，自动填到「范围 WKT」；\n"
            "· 矩形 / WKT：直接填写，适合参数化与复现。\n"
            "点「在地图上选范围」按钮打开地图，选好的结果会写回「已选」/「范围 WKT」。"
        ),
        mode=nd.SingleSelect(
            label="范围来源",
            options=[
                ("click", "点选地图上的面（行政区划）"),
                ("draw", "地图上画出的形状（自动填写）"),
                ("bbox", "矩形（四角经纬度）"),
                ("wkt", "手填图形（WKT）"),
            ],
            default="click",
        ),
        key_column=nd.ColumnSelector(label="点选用哪一列作标识（上游数据）", data_types=["String", "Numeric"]),
        key_field=nd.TextInput(
            label="点选用哪个字段作标识（选文件时填这里）",
            default="BZ1",
            placeholder="例如 BZ1（区县码）或 XZMC（乡镇名）",
        ),
        selected=nd.TextInput(
            label="已选（逗号分隔）",
            default="",
            placeholder="例如 640104, 640105  或  掌政镇, 通贵乡",
        ),
        wkt=nd.TextInput(
            label="范围 WKT",
            default="",
            placeholder="POLYGON ((106.2 38.4, 106.5 38.4, 106.5 38.7, 106.2 38.4))",
        ),
        west=nd.NumericInput(label="西经", default=0.0),
        south=nd.NumericInput(label="南纬", default=0.0),
        east=nd.NumericInput(label="东经", default=0.0),
        north=nd.NumericInput(label="北纬", default=0.0),
        area_name=nd.TextInput(label="范围名称", default="", placeholder="留空则自动生成"),
    )

    map: nd.Section = nd.Section(
        title="③ 地图外观（可选）",
        description=(
            "联网底图需要联网；选「离线底图 · 标准配色 / CARTO 浅色」即用内网离线矢量底图（填下面「离线底图服务地址」）；"
            "也可手填「自定义矢量样式」或「自定义栅格瓦片」，二者优先于上面的底图。"
            "高德坐标是 GCJ-02，底图会比数据偏移几百米，但不影响点选与计算结果；"
            "CARTO / OpenStreetMap 适合海外网络；选「无」则只用纯色背景，完全可离线。"
            "没接数据时地图打开在「默认经度 / 纬度」上。"
        ),
        basemap=nd.SingleSelect(
            label="底图",
            options=[
                ("offline_standard", "离线底图 · 标准配色"),
                ("offline_carto", "离线底图 · CARTO 浅色"),
                ("gaode", "高德路网（国内推荐）"),
                ("gaode_sat", "高德卫星（国内推荐）"),
                ("carto_light", "CARTO 浅灰街道"),
                ("carto_dark", "CARTO 深色街道"),
                ("osm", "OpenStreetMap 栅格"),
                ("none", "无（纯色背景，可离线）"),
            ],
            default="gaode",
        ),
        offline_map_url=nd.TextInput(
            label="离线底图服务地址（选「离线底图」时使用）",
            default="http://127.0.0.1:3033",
            placeholder="例如 http://127.0.0.1:3033",
        ),
        theme=nd.SingleSelect(label="主题", options=[("light", "浅色（白底）"), ("dark", "深色")], default="light"),
        style_url=nd.TextInput(
            label="自定义矢量样式（内网 style.json URL 或 JSON，优先于下面两项）",
            default="",
            placeholder="例如 http://server:3033/style/suzhou_offline",
        ),
        tile_url=nd.TextInput(
            label="自定义栅格瓦片（XYZ 图片模板，如 http://host/{z}/{x}/{y}.png）",
            default="",
        ),
        fill_color=nd.TextInput(label="数据颜色", default="#3D9BF2"),
        point_radius=nd.NumericInput(label="点半径（像素）", default=2.5, min_value=0.5),
        select_color=nd.TextInput(label="选中颜色", default="#E5484D"),
        center_lon=nd.NumericInput(label="默认经度", default=120.62),
        center_lat=nd.NumericInput(label="默认纬度", default=31.30),
        zoom=nd.NumericInput(label="默认缩放级别", default=10.0, min_value=1.0, max_value=20.0),
    )

    output: nd.Section = nd.Section(
        title="④ 输出列名（可选）",
        description=(
            "输出一张范围表：每个选中的面一行（点选多个区时就是多行），画框/矩形/WKT 为一到多行。"
            "把它的输出接到「空间连接」的第二个输入，第一个输入接要筛选的数据。"
        ),
        name_column=nd.TextInput(label="范围名称列名", default="range_name"),
        geometry_column=nd.TextInput(label="几何列名", default="geometry"),
    )

    artifact: nd.Section = nd.Section(
        title="⑤ 地图名称（可选）",
        description="这里只保存可视化的地图，供本节点和「产物」页签打开查看、继续选取。框选结果不在产物里，它是本节点的输出表：在「数据」页签看，或接到下游节点。",
        artifact_name=nd.TextInput(
            label="地图名称（留空自动按节点区分）",
            default="",
            placeholder="留空自动生成，如 map_area_22",
        ),
    )


class MapArea(nd.CustomNodeBase):
    node_name: str = "Map Area"
    node_category: str = "Spatial"
    node_icon: str = "map_area__icon.png"
    node_type: str = "process"
    title: str = "地图选范围"
    intro: str = (
        "在地图上点选行政区划、拖框或画多边形，得到一块（或一组）范围面。"
        "接到「空间连接」的第二个输入，就能查出范围内的记录。"
    )
    author: str = "flowfile-local"
    version: str = "1.0.0"
    tags: list[str] = ["geospatial", "map", "select", "district", "filter", "deckgl"]
    environment: str = "kernel"
    # A kernel baseline ships polars; declaring it lets the drawer match a kernel
    # for the user instead of leaving them to pick one blind.
    dependencies: list[str] = ["polars"]
    number_of_inputs: int = 1
    min_inputs: int = 0
    number_of_outputs: int = 1
    example_inputs: list[dict[str, list]] = [
        {
            "name": ["兴庆区", "金凤区"],
            "code": ["640104", "640106"],
            "geometry": [
                "POLYGON ((106.24 38.42, 106.52 38.42, 106.52 38.62, 106.24 38.62, 106.24 38.42))",
                "POLYGON ((106.16 38.42, 106.26 38.42, 106.26 38.60, 106.16 38.60, 106.16 38.42))",
            ],
        },
    ]
    example_settings: dict[str, dict] = {
        "data": {
            "boundary_path": "",
            "geometry_column": "geometry",
            "lon_column": "",
            "lat_column": "",
            "label_columns": ["name", "code"],
            "max_features": 20000,
        },
        "pick": {
            "mode": "click",
            "key_column": "code",
            "key_field": "BZ1",
            "selected": "640104",
            "wkt": "",
            "west": 0,
            "south": 0,
            "east": 0,
            "north": 0,
            "area_name": "",
        },
        "map": {
            "basemap": "gaode",
            "theme": "light",
            "fill_color": "#3D9BF2",
            "point_radius": 2.5,
            "select_color": "#E5484D",
            "center_lon": 120.62,
            "center_lat": 31.30,
            "zoom": 10,
        },
        "output": {"name_column": "range_name", "geometry_column": "geometry"},
        "artifact": {"artifact_name": "map_area"},
    }
    settings_schema: MapAreaSettings = MapAreaSettings()

    # --- settings ---------------------------------------------------------

    def _mode(self) -> str:
        mode = (self.settings_schema.pick.mode.value or "click").strip().lower()
        if mode not in ("click", "draw", "bbox", "wkt"):
            raise ValueError(f"「范围来源」是 '{mode}'，只支持 click / draw / bbox / wkt。")
        return mode

    def _names(self) -> tuple[str, str]:
        cfg = self.settings_schema.output
        name_column = (cfg.name_column.value or "range_name").strip() or "range_name"
        geometry_column = (cfg.geometry_column.value or "geometry").strip() or "geometry"
        if name_column == geometry_column:
            raise ValueError("范围名称列与几何列不能同名，请改一个。")
        return name_column, geometry_column

    def _label(self, fallback: str) -> str:
        return (self.settings_schema.pick.area_name.value or "").strip() or fallback

    # --- geometry helpers (stdlib only: the kernel has no shapely) --------

    def _parse_wkt_rings(self, text: str) -> list | None:
        """A polygon/multipolygon's rings as [(x, y), ...]; None when it is not one."""
        import re

        tokens = re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?|[A-Za-z]+|[(),]", text or "")
        if not tokens:
            return None
        position = 0

        def peek():
            return tokens[position] if position < len(tokens) else None

        def take():
            nonlocal position
            if position >= len(tokens):
                raise ValueError("WKT 意外结束")
            token = tokens[position]
            position += 1
            return token

        def read_point():
            if peek() == "(":
                take()
                point = read_point()
                take()
                return point
            numbers = []
            while peek() not in (",", ")", None):
                numbers.append(float(take()))
            if len(numbers) < 2:
                raise ValueError("坐标点缺少经度或纬度")
            return (numbers[0], numbers[1])

        def read_list(depth):
            take()
            items = []
            while True:
                items.append(read_point() if depth == 0 else read_list(depth - 1))
                if take() == ")":
                    return items

        try:
            name = take().upper()
            while peek() and peek().upper() in ("Z", "M", "ZM"):
                take()
            if name not in ("POLYGON", "MULTIPOLYGON"):
                return None
            parsed = read_list(1 if name == "POLYGON" else 2)
            rings = []
            for group in parsed:
                if name == "MULTIPOLYGON":
                    rings.extend(group)
                else:
                    rings.append(group)
            return rings or None
        except (IndexError, ValueError):
            return None

    def _ring_stats(self, ring: list) -> tuple[float, float, float]:
        """A ring's centroid (by area) and its ground area in square metres."""
        points = []
        for point in ring:
            if not points or points[-1] != point:
                points.append(point)
        if len(points) > 1 and points[0] == points[-1]:
            points = points[:-1]
        if len(points) < 3:
            return 0.0, 0.0, 0.0
        twice_area = 0.0
        cx = 0.0
        cy = 0.0
        for i in range(len(points)):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % len(points)]
            cross = x0 * y1 - x1 * y0
            twice_area += cross
            cx += (x0 + x1) * cross
            cy += (y0 + y1) * cross
        if abs(twice_area) < 1e-12:
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            return sum(xs) / len(xs), sum(ys) / len(ys), 0.0
        cx /= 3.0 * twice_area
        cy /= 3.0 * twice_area
        mean_lat = math.radians(sum(p[1] for p in points) / len(points))
        area_m2 = (
            abs(twice_area)
            / 2.0
            * (111_320.0 * math.cos(mean_lat))
            * 110_574.0
        )
        return cx, cy, area_m2

    def _decode_wkb(self, data: bytes):
        """WKB/EWKB to {'type': ..., 'coords': ...}; Z/M ordinates dropped."""
        import struct

        pos = 0

        def read_geometry():
            nonlocal pos
            if pos + 5 > len(data):
                return None
            little = data[pos] == 1
            prefix = "<" if little else ">"
            (type_code,) = struct.unpack_from(prefix + "I", data, pos + 1)
            pos += 5
            has_z = bool(type_code & 0x80000000)
            has_m = bool(type_code & 0x40000000)
            has_srid = bool(type_code & 0x20000000)
            base = type_code & 0x0FFFFFFF
            if base >= 1000:
                dims_flag, base = divmod(base, 1000)
                has_z = has_z or dims_flag in (1, 3)
                has_m = has_m or dims_flag in (2, 3)
            if has_srid:
                pos += 4
            ndim = 2 + int(has_z) + int(has_m)
            fmt = prefix + "d" * ndim
            size = 8 * ndim

            def read_point():
                nonlocal pos
                values = struct.unpack_from(fmt, data, pos)
                pos += size
                return (values[0], values[1])

            def read_ring():
                nonlocal pos
                (count,) = struct.unpack_from(prefix + "I", data, pos)
                pos += 4
                return [read_point() for _ in range(count)]

            if base == 1:
                return {"type": "Point", "coords": read_point()}
            if base == 2:
                return {"type": "LineString", "coords": read_ring()}
            if base == 3:
                (rings,) = struct.unpack_from(prefix + "I", data, pos)
                pos += 4
                return {"type": "Polygon", "coords": [read_ring() for _ in range(rings)]}
            if base in (4, 5, 6, 7):
                (count,) = struct.unpack_from(prefix + "I", data, pos)
                pos += 4
                members = []
                for _ in range(count):
                    member = read_geometry()
                    if member is None:
                        return None
                    members.append(member)
                name = {4: "MultiPoint", 5: "MultiLineString", 6: "MultiPolygon", 7: "GeometryCollection"}[base]
                return {"type": name, "coords": members}
            return None

        try:
            return read_geometry()
        except (struct.error, IndexError, KeyError):
            return None

    def _decode_wkt_geom(self, text: str):
        """2D WKT to the same shape as _decode_wkb."""
        import re

        tokens = re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?|[A-Za-z]+|[(),]", text or "")
        position = 0

        def peek():
            return tokens[position] if position < len(tokens) else None

        def take():
            nonlocal position
            token = tokens[position]
            position += 1
            return token

        def parse_point():
            if peek() == "(":
                take()
                point = parse_point()
                take()
                return point
            numbers = []
            while peek() not in (",", ")", None):
                numbers.append(float(take()))
            return (numbers[0], numbers[1])

        def parse_list(depth):
            take()
            items = []
            while True:
                items.append(parse_point() if depth == 0 else parse_list(depth - 1))
                if take() == ")":
                    return items

        def parse_geometry():
            name = take().upper()
            while peek() and peek().upper() in ("Z", "M", "ZM"):
                take()
            if peek() and peek().upper() == "EMPTY":
                take()
                return None
            if name == "POINT":
                take()
                point = parse_point()
                take()
                return {"type": "Point", "coords": point}
            if name == "LINESTRING":
                return {"type": "LineString", "coords": parse_list(0)}
            if name == "POLYGON":
                return {"type": "Polygon", "coords": parse_list(1)}
            if name == "MULTIPOINT":
                return {"type": "MultiPoint", "coords": [{"type": "Point", "coords": c} for c in parse_list(0)]}
            if name == "MULTILINESTRING":
                return {
                    "type": "MultiLineString",
                    "coords": [{"type": "LineString", "coords": c} for c in parse_list(1)],
                }
            if name == "MULTIPOLYGON":
                return {"type": "MultiPolygon", "coords": [{"type": "Polygon", "coords": c} for c in parse_list(2)]}
            if name == "GEOMETRYCOLLECTION":
                take()
                members = []
                while True:
                    member = parse_geometry()
                    if member is not None:
                        members.append(member)
                    if take() == ")":
                        return {"type": "GeometryCollection", "coords": members}
            return None

        try:
            return parse_geometry()
        except (IndexError, ValueError):
            return None

    def _flatten(self, geom: dict) -> list:
        kind = geom["type"]
        if kind == "Point":
            return [("point", geom["coords"])]
        if kind == "LineString":
            return [("line", geom["coords"])]
        if kind == "Polygon":
            return [("polygon", geom["coords"])]
        out = []
        for member in geom["coords"]:
            out.extend(self._flatten(member))
        return out

    # --- map features -----------------------------------------------------

    def _geojson_to_wkt(self, geom) -> str | None:
        """A GeoJSON geometry as WKT text (the kernel has no shapely/ogr)."""
        if not isinstance(geom, dict):
            return None
        kind = str(geom.get("type") or "")
        coords = geom.get("coordinates")

        def pair(point) -> str:
            return f"{round(float(point[0]), 7)} {round(float(point[1]), 7)}"

        def ring(points) -> str:
            return "(" + ", ".join(pair(p) for p in points) + ")"

        if kind == "Point" and coords:
            return f"POINT ({pair(coords)})"
        if kind == "MultiPoint" and coords:
            return "MULTIPOINT (" + ", ".join(f"({pair(p)})" for p in coords) + ")"
        if kind == "LineString" and coords:
            return "LINESTRING (" + ", ".join(pair(p) for p in coords) + ")"
        if kind == "MultiLineString" and coords:
            return "MULTILINESTRING (" + ", ".join(ring(line) for line in coords) + ")"
        if kind == "Polygon" and coords:
            return "POLYGON (" + ", ".join("(" + ", ".join(pair(p) for p in r) + ")" for r in coords) + ")"
        if kind == "MultiPolygon" and coords:
            parts = []
            for polygon in coords:
                parts.append("(" + ", ".join("(" + ", ".join(pair(p) for p in r) + ")" for r in polygon) + ")")
            return "MULTIPOLYGON (" + ", ".join(parts) + ")"
        return None

    def _geojson_frame(self, path: str) -> pl.DataFrame:
        """Read a GeoJSON file into rows: every property column plus a geometry (WKT) column."""
        import json as json_module
        import os

        text = os.path.expanduser((path or "").strip())
        if not text:
            return pl.DataFrame()
        if not os.path.exists(text):
            raise FileNotFoundError(f"找不到行政区划文件 '{text}'，请在「行政区划文件」里重新选一个。")
        with open(text, encoding="utf-8") as handle:
            document = json_module.load(handle)
        kind = str(document.get("type") or "")
        if kind == "FeatureCollection":
            features = document.get("features") or []
        elif kind == "Feature":
            features = [document]
        else:
            features = [{"type": "Feature", "properties": {}, "geometry": document}]

        rows = []
        for feature in features:
            if not isinstance(feature, dict):
                continue
            wkt = self._geojson_to_wkt(feature.get("geometry"))
            if not wkt:
                continue
            row = dict(feature.get("properties") or {})
            row["geometry"] = wkt
            rows.append(row)
        if not rows:
            raise ValueError(f"'{text}' 里没有可用的图形（需要 Polygon / MultiPolygon 等）。")
        try:
            return pl.from_dicts(rows)
        except Exception as exc:
            raise ValueError(f"读取 '{text}' 的属性时出错：{exc}") from exc

    def _key_of(self, frame: pl.DataFrame, key_column: str, index: int) -> str:
        """The value a click on row ``index`` reports: its key column, else its names, else the row."""
        if key_column and key_column in frame.columns and index < frame.height:
            value = frame[key_column][index]
            if value is not None and str(value).strip():
                return str(value)
        # Only fall back when the configured column is absent: a silent fallback while a key column
        # was asked for hands the map names where the node expects codes, and the pick then never
        # matches at run time.
        if key_column and key_column in frame.columns:
            return str(index)
        for column in self._label_columns(frame):
            if index < frame.height:
                value = frame[column][index]
                if value is not None and str(value).strip():
                    return str(value)
        return str(index)

    def _key_column(self) -> str:
        """The column (upstream) or field (file) a click reports: whichever the user filled in."""
        cfg = self.settings_schema.pick
        return (cfg.key_column.value or cfg.key_field.value or "").strip()

    def _label_columns(self, frame: pl.DataFrame) -> list:
        """Columns shown on hover; with none picked, everything but the shape is shown."""
        wanted = self.settings_schema.data.label_columns.value or []
        picked = [c for c in wanted if c in frame.columns]
        if picked:
            return picked
        geometry_column = (self.settings_schema.data.geometry_column.value or "geometry").strip()
        return [c for c in frame.columns if c != geometry_column][:8]

    def _features(self, frame: pl.DataFrame, max_features: int, key_column: str):
        """GeoJSON features for the map, each carrying the key a click reports."""
        if frame.height == 0:
            return []
        cfg = self.settings_schema.data
        geometry_column = (cfg.geometry_column.value or "").strip() or "geometry"
        lon_column = (cfg.lon_column.value or "").strip()
        lat_column = (cfg.lat_column.value or "").strip()
        labels = self._label_columns(frame)

        def props(index: int) -> dict:
            out = {"__row": index, "__key": self._key_of(frame, key_column, index)}
            for column in labels:
                value = frame[column][index]
                out[column] = None if value is None else str(value)
            return out

        features: list = []
        if geometry_column and geometry_column in frame.columns:
            for index, raw in enumerate(frame[geometry_column].head(max_features).to_list()):
                if isinstance(raw, str):
                    geom = self._decode_wkt_geom(raw)
                elif isinstance(raw, (bytes, bytearray)):
                    geom = self._decode_wkb(bytes(raw))
                else:
                    geom = None
                if geom is None:
                    continue
                properties = props(index)
                for kind, coords in self._flatten(geom):
                    if kind == "point":
                        geometry = {"type": "Point", "coordinates": [round(coords[0], 6), round(coords[1], 6)]}
                    elif kind == "line":
                        geometry = {"type": "LineString", "coordinates": [[round(x, 6), round(y, 6)] for x, y in coords]}
                    else:
                        geometry = {
                            "type": "Polygon",
                            "coordinates": [[[round(x, 6), round(y, 6)] for x, y in ring] for ring in coords],
                        }
                    features.append({"type": "Feature", "geometry": geometry, "properties": dict(properties)})
        elif lon_column and lat_column and lon_column in frame.columns and lat_column in frame.columns:
            for index, (lon, lat) in enumerate(
                zip(frame[lon_column].head(max_features).to_list(), frame[lat_column].head(max_features).to_list())
            ):
                if lon is None or lat is None:
                    continue
                features.append(
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [lon, lat]},
                        "properties": props(index),
                    }
                )
        return features

    def _bounds(self, features: list) -> list:
        west = south = math.inf
        east = north = -math.inf

        def grow(x, y):
            nonlocal west, south, east, north
            west, south = min(west, x), min(south, y)
            east, north = max(east, x), max(north, y)

        def walk(coords):
            if isinstance(coords, (list, tuple)) and len(coords) >= 2 and isinstance(coords[0], (int, float)):
                grow(coords[0], coords[1])
            elif isinstance(coords, (list, tuple)):
                for item in coords:
                    walk(item)

        for feature in features:
            walk(feature["geometry"]["coordinates"])
        if not (math.isfinite(west) and math.isfinite(east)):
            return self._center_bounds()
        if abs(east - west) < 1e-6 and abs(north - south) < 1e-6:
            return [[west - 0.01, south - 0.01], [east + 0.01, north + 0.01]]
        return [[west, south], [east, north]]

    def _center_bounds(self) -> list:
        """The view a map with no data opens on: a square around the configured centre."""
        cfg = self.settings_schema.map
        lon = float(cfg.center_lon.value if cfg.center_lon.value is not None else 120.62)
        lat = float(cfg.center_lat.value if cfg.center_lat.value is not None else 31.30)
        zoom = float(cfg.zoom.value if cfg.zoom.value is not None else 10.0)
        span = 360.0 / (2 ** max(1.0, min(20.0, zoom)))
        half_lon = span * max(0.2, math.cos(math.radians(lat)))
        return [[lon - half_lon, lat - span], [lon + half_lon, lat + span]]

    # --- the default extent ------------------------------------------------

    def _default_ring(self) -> list:
        """A rectangle around Suzhou (county-level cities included).

        The node is used to pick a district; with no file and nothing wired in it
        opened on a blank map centred elsewhere, which read as "this node does
        nothing". The extent stands in until a real boundary is chosen.
        """
        # Suzhou's administrative extent (119°55′–121°20′E, 30°47′–32°07′N). A
        # rectangle is enough for a stand-in frame: it is only here so the node is
        # not blank before a boundary file is chosen.
        west, south, east, north = 119.92, 30.78, 121.35, 32.07
        return [[west, south], [east, south], [east, north], [west, north], [west, south]]

    def _default_wkt(self) -> str:
        ring = ", ".join(f"{x} {y}" for x, y in self._default_ring())
        return f"POLYGON (({ring}))"

    def _default_feature(self) -> dict:
        return {
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [self._default_ring()]},
            "properties": {
                "__row": -1,
                "__key": "",
                # Not a choice: clicking it must not count as picking a district.
                "__default": "1",
                "名称": "苏州范围（矩形参考框）",
            },
        }

    # --- the page ---------------------------------------------------------

    def _theme_colors(self, theme: str) -> dict:
        if str(theme).lower() == "dark":
            return {
                "bg": "#111827",
                "ink": "#E5E7EB",
                "panel": "rgba(17,24,39,.93)",
                "panel_ink": "#E5E7EB",
                "panel_border": "rgba(255,255,255,.14)",
                "err_ink": "#FCA5A5",
            }
        return {
            "bg": "#FFFFFF",
            "ink": "#1F2937",
            "panel": "rgba(255,255,255,.96)",
            "panel_ink": "#1F2937",
            "panel_border": "rgba(15,23,42,.12)",
            "err_ink": "#B91C1C",
        }

    def _basemap_style(self, name, tile_url="", style_url="", offline_url=""):
        """An inline raster style (or style URL string) for the chosen basemap.

        Built-in entries stay inline on purpose: a remote style.json (CARTO's vector styles) is one
        more host that can be blocked, and a style that fails to load stops MapLibre from ever
        becoming ready. A vector style URL (offline preset or user-supplied) is returned as-is.
        """
        chosen = str(name or "none").lower()
        own = str(tile_url or "").strip()
        own_style = str(style_url or "").strip()
        if own_style:
            if own_style.startswith("{"):
                try:
                    return json.loads(own_style)
                except ValueError:
                    return own_style
            return own_style
        if chosen in ("offline_standard", "offline_carto"):
            base = str(offline_url or "").strip().rstrip("/")
            if base:
                style_name = "suzhou_offline_carto" if chosen == "offline_carto" else "suzhou_offline"
                return f"{base}/style/{style_name}"
        if own:
            return self._raster_style([own], 20, "", chosen or "tiles")
        raster = {
            "gaode": {
                "tiles": [
                    f"https://webrd0{n}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8"
                    "&x={x}&y={y}&z={z}"
                    for n in (1, 2, 3, 4)
                ],
                "maxzoom": 18,
                "attribution": "(c) 高德地图 AutoNavi",
            },
            "gaode_sat": {
                "tiles": [
                    f"https://webst0{n}.is.autonavi.com/appmaptile?style=6&x={{x}}&y={{y}}&z={{z}}"
                    for n in (1, 2, 3, 4)
                ],
                "maxzoom": 18,
                "attribution": "(c) 高德地图 AutoNavi",
            },
            "carto_light": {
                "tiles": ["https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}@2x.png"],
                "maxzoom": 20,
                "attribution": "(c) OpenStreetMap contributors (c) CARTO",
            },
            "carto_dark": {
                "tiles": ["https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png"],
                "maxzoom": 20,
                "attribution": "(c) OpenStreetMap contributors (c) CARTO",
            },
            "osm": {
                "tiles": ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
                "maxzoom": 19,
                "attribution": "(c) OpenStreetMap contributors",
            },
        }.get(chosen)
        if not raster:
            return None
        return self._raster_style(raster["tiles"], raster["maxzoom"], raster["attribution"], "base")

    def _raster_style(self, tiles, maxzoom, attribution, source_name):
        return {
            "version": 8,
            "sources": {
                source_name: {
                    "type": "raster",
                    "tiles": tiles,
                    "tileSize": 256,
                    "maxzoom": maxzoom,
                    "attribution": attribution,
                }
            },
            "layers": [{"id": "base", "type": "raster", "source": source_name}],
        }

    def _blank_style(self, colors: dict) -> dict:
        return {
            "version": 8,
            "sources": {},
            "layers": [{"id": "bg", "type": "background", "paint": {"background-color": colors["bg"]}}],
        }

    def _preselected(self) -> list:
        """The keys already saved in the settings, so reopening the map shows them lit."""
        raw = (self.settings_schema.pick.selected.value or "").strip()
        if not raw:
            return []
        return [part.strip() for part in raw.replace("，", ",").split(",") if part.strip()]

    def _page(self, features: list, bounds: list, style, colors: dict, mode: str, badge: str) -> str:
        payload = json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False)
        preselected = self._preselected()
        # Local first: core serves these three files at /vendor (routes/vendor.py), so
        # an air-gapped install never needs the public mirror list. The CDN entries
        # stay because an artifact downloaded to disk has no core to ask.
        deck_sources = [
            "https://unpkg.com/deck.gl@9.0.35/dist.min.js",
            "https://cdn.jsdelivr.net/npm/deck.gl@9.0.35/dist.min.js",
            "https://cdn.jsdmirror.com/npm/deck.gl@9.0.35/dist.min.js",
            "https://jsd.onmicrosoft.cn/npm/deck.gl@9.0.35/dist.min.js",
            "https://lib.baomitu.com/deck.gl/9.0.35/dist.min.js",
        ]
        cfg = self.settings_schema.map
        template = r"""
        <!DOCTYPE html>
        <html><head><meta charset="utf-8"><title>Map area</title>
        <style>
        html,body{margin:0;height:100%;overflow:hidden;background:__BG__}
        body{font:13px/1.4 -apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;color:__INK__}
        #map{position:absolute;inset:0}
        .panel{position:absolute;left:12px;top:12px;background:__PANEL__;color:__PANEL_INK__;border:1px solid __PANEL_BORDER__;box-shadow:0 1px 4px rgba(15,23,42,.16);padding:10px;border-radius:8px;font-size:12px;width:300px;max-height:calc(100% - 24px);overflow:auto;z-index:5}
        /* Embedded in the settings drawer the map is only ~420px tall: a 300px panel on top of it
           leaves almost no map to click. Shrink it to a compact bar along the bottom. */
        body.embedded .panel{left:auto;right:8px;top:auto;bottom:8px;width:auto;max-width:calc(100% - 16px);max-height:44%;padding:8px;display:flex;flex-direction:column;gap:4px}
        body.embedded .panel h3{display:none}
        body.embedded .panel .row{margin-bottom:0}
        body.embedded .panel .hint{display:none}
        body.embedded #out{height:40px}
        body.embedded .badge{display:none}
        /* Opened from the Artifacts tab the page answers "what did this run pick?" — the map is
           context, the result line is the answer. */
        body.reading #btn-copy,body.reading #paste,body.reading #btn-download{display:none}
        body.reading #out{display:none}
        .resultbar{position:absolute;left:12px;right:12px;bottom:12px;background:__PANEL__;color:__PANEL_INK__;border:1px solid __PANEL_BORDER__;box-shadow:0 1px 6px rgba(15,23,42,.2);border-radius:8px;padding:10px 12px;z-index:6;display:none}
        body.reading .resultbar{display:block}
        .resultbar__title{font-weight:600;font-size:12px;margin-bottom:6px;opacity:.75}
        .resultbar__body{font-size:13px;line-height:1.6;max-height:120px;overflow:auto}
        .resultbar__hint{font-size:11px;opacity:.6;margin-top:6px}
        .resultbar__none{opacity:.75}
        .resultbar__chip{display:inline-block;background:rgba(61,155,242,.16);border:1px solid rgba(61,155,242,.5);border-radius:10px;padding:1px 8px;margin:2px 4px 2px 0;font-size:12px}
        .panel h3{margin:0 0 8px;font-size:13px;font-weight:600}
        .row{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px}
        button{cursor:pointer;border:1px solid __PANEL_BORDER__;background:__PANEL__;color:__PANEL_INK__;border-radius:6px;padding:5px 9px;font-size:12px}
        button:hover{border-color:__SELECT__}
        button.on{background:__SELECT__;color:#fff;border-color:__SELECT__}
        textarea{width:100%;box-sizing:border-box;height:64px;resize:vertical;font:11px/1.4 'Fira Code',monospace;color:__PANEL_INK__;background:transparent;border:1px solid __PANEL_BORDER__;border-radius:6px;padding:6px}
        .hint{opacity:.68;margin:4px 0 8px;line-height:1.45}
        .count{font-weight:600;color:__SELECT__}
        .selbox{margin:2px 0 8px;max-height:96px;overflow:auto;font-size:11px;line-height:1.7}
        .chip{display:inline-block;background:rgba(127,127,127,.14);border:1px solid __PANEL_BORDER__;border-radius:10px;padding:0 7px;margin:2px 4px 2px 0;white-space:nowrap}
        .badge{position:absolute;left:12px;bottom:12px;background:__PANEL__;color:__PANEL_INK__;border:1px solid __PANEL_BORDER__;padding:6px 10px;border-radius:6px;font-size:12px;pointer-events:none;z-index:3}
        .warn{position:absolute;right:12px;bottom:12px;background:__PANEL__;color:__SELECT__;border:1px solid __PANEL_BORDER__;padding:6px 10px;border-radius:6px;font-size:12px;z-index:3;display:none}
        .err{position:absolute;inset:0;display:none;place-content:center;padding:24px;color:__ERR_INK__;text-align:center;background:__BG__;white-space:pre-wrap;z-index:9}
        </style></head><body>
        <div id="map"></div>
        <div class="panel">
          <h3>选范围</h3>
          <div class="row">
            <button id="btn-click">◎ 点选面</button>
            <button id="btn-rect">▭ 矩形</button>
            <button id="btn-poly">⬠ 多边形</button>
            <button id="btn-clear">清空</button>
          </div>
          <div class="hint" id="hint"></div>
          <div class="selbox" id="selbox" style="display:none"></div>
          <div class="row"><button id="btn-copy">复制结果</button><button id="btn-download">下载 GeoJSON</button></div>
          <textarea id="out" spellcheck="false" placeholder="选中的编码或画出的 WKT 会出现在这里"></textarea>
          <div class="hint" id="paste"></div>
        </div>
        <div class="resultbar" id="resultbar">
          <div class="resultbar__title">本次范围结果</div>
          <div class="resultbar__body" id="resultbar-body"></div>
          <div class="resultbar__hint">下游节点接这个节点的输出即可；结果表在「数据」页签里可看全部行。</div>
        </div>
        <div class="badge">__BADGE__</div>
        <div class="warn" id="warn">当前环境不允许写剪贴板，请手动选中文本框复制。</div>
        <div id="err" class="err"></div>
        <script>(function(){
        // Core serves the drawing libraries at /vendor (routes/vendor.py), so an air-gapped
        // install never needs the public mirror list. This page is a sandboxed srcdoc, so
        // location.origin is "null" (opaque origin) - document.baseURI still carries the app's
        // URL, and that is what makes the local copy reachable from inside the frame.
        function vendorDirs(){
          var out=[];
          function add(u){ if(u && out.indexOf(u)<0) out.push(u); }
          try{
            var m=/^(https?:\/\/[^\/?#]+)([^?#]*)/.exec(String(document.baseURI||''));
            if(m){
              var cut=m[2].indexOf('/api/');
              add(m[1]+(cut>=0?m[2].slice(0,cut):'')+'/api/vendor/');
            }
          }catch(e){}
          // A desktop build serves the app from tauri.localhost while core listens on a loopback
          // port of its own, so /api/ on that origin answers nothing; 63578 is core's default.
          add('http://127.0.0.1:63578/vendor/');
          return out;
        }
        var VD=vendorDirs();
        function vendored(file, remotes){
          var out=[]; VD.forEach(function(d){ out.push(d+file); });
          return out.concat(remotes);
        }
        var DECK_SRC=vendored('deck.gl.min.js', __SOURCES__), STYLE=__STYLE__;
        var ML_JS=vendored('maplibre-gl.js', ["https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js","https://cdn.jsdelivr.net/npm/maplibre-gl@4.7.1/dist/maplibre-gl.js","https://cdn.jsdmirror.com/npm/maplibre-gl@4.7.1/dist/maplibre-gl.js","https://jsd.onmicrosoft.cn/npm/maplibre-gl@4.7.1/dist/maplibre-gl.js","https://lib.baomitu.com/maplibre-gl/4.7.1/dist/maplibre-gl.js"]);
        var ML_CSS=vendored('maplibre-gl.css', ["https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css","https://cdn.jsdelivr.net/npm/maplibre-gl@4.7.1/dist/maplibre-gl.css","https://cdn.jsdmirror.com/npm/maplibre-gl@4.7.1/dist/maplibre-gl.css","https://jsd.onmicrosoft.cn/npm/maplibre-gl@4.7.1/dist/maplibre-gl.css","https://lib.baomitu.com/maplibre-gl/4.7.1/dist/maplibre-gl.css"]);
        var DATA=__DATA__, BOUNDS=__BOUNDS__, MODE=__MODE__, PRESELECTED=__PRESELECTED__;
        var FILL='__FILL__', PR=__POINT_RADIUS__, SELECT='__SELECT__', OPACITY=0.35, LW=2.6;

        function fail(m){var e=document.getElementById('err');e.style.display='grid';e.textContent=m;}
        function rgba(h,a){var n=parseInt(String(h).slice(1),16);return [(n>>16)&255,(n>>8)&255,n&255,Math.round(a*255)];}
        // Race every mirror instead of trying them one by one: an unreachable host costs the
        // browser a full connection timeout, and chaining five of them keeps the map blank for a
        // minute. Whichever script defines the global first wins.
        function loadAny(list,ready,done){
          if(!list.length){ done(false); return; }
          var settled=false, pending=list.length;
          function settle(ok){ if(settled) return; settled=true; done(ok); }
          function one(ok){ if(settled) return; if(ok&&ready()){ settle(true); } else if(--pending<=0){ settle(ready()); } }
          list.forEach(function(src){
            var s=document.createElement('script');
            s.src=src; s.async=true;
            s.onload=function(){ one(true); };
            s.onerror=function(){ one(false); };
            document.head.appendChild(s);
          });
          setTimeout(function(){ settle(ready()); }, 15000);
        }
        // The copy core serves answers instantly and is the only source an air-gapped install
        // has, so the local candidates are tried one by one first; the mirrors are raced only
        // when none of them answers.
        function split(list){
          var locals=[], remotes=[];
          list.forEach(function(src){
            var s=String(src||''), local=false;
            for(var i=0;i<VD.length;i++){ if(s.indexOf(VD[i])===0){ local=true; break; } }
            (local?locals:remotes).push(src);
          });
          return {locals:locals, remotes:remotes};
        }
        function loadLib(list,ready,done){
          var s=split(list);
          (function next(i){
            if(i>=s.locals.length){ loadAny(s.remotes,ready,done); return; }
            loadAny([s.locals[i]],ready,function(ok){ if(ok){ done(true); } else { next(i+1); } });
          })(0);
        }
        function linkOne(href){
          var l=document.createElement('link'); l.rel='stylesheet'; l.href=href;
          document.head.appendChild(l);
          return l;
        }
        function addStyles(list){
          var s=split(list);
          (function next(i){
            if(i>=s.locals.length){ s.remotes.forEach(linkOne); return; }
            linkOne(s.locals[i]).onerror=function(){ next(i+1); };
          })(0);
        }

        var state={mode:null,ring:null,drawing:false,start:null,points:[],picked:{},hover:null,cursor:null};
        // What each clickable key stands for: the shape's own name, and how many shapes carry it
        // (a county key covers every township in it, so the key itself reads better than one name).
        var KEYINFO={};
        (function(){
          (DATA.features||[]).forEach(function(f){
            var p=f.properties||{}, k=String(p.__key||'');
            if(!k) return;
            if(!KEYINFO[k]) KEYINFO[k]={count:0, name:''};
            KEYINFO[k].count++;
            if(!KEYINFO[k].name){
              for(var n in p){ if(String(n).indexOf('__')!==0 && p[n]){ KEYINFO[k].name=String(p[n]); break; } }
            }
          });
        })();
        PRESELECTED.forEach(function(k){ if(k){ state.picked[String(k)]=true; } });
        var HINTS={
          click:'点击地图上的面来选中/取消，可以多选；选择会直接写回表单。',
          rect:'按住鼠标左键拖动，松开即得到矩形；结果会写回「范围 WKT」。',
          poly:'逐点单击添加顶点，双击闭合；Esc 取消。结果会写回「范围 WKT」。'
        };
        var PASTE={click:'已在上方设置面板内：直接点选即可', rect:'已写回「范围 WKT」', poly:'已写回「范围 WKT」'};
        // Both hosts render this document with <iframe srcdoc>, so there is no URL to read the
        // context from. The settings drawer answers a hello handshake; the Artifacts reader does
        // not. Reading is the default because only the form can turn the map into a control.
        var EMBEDDED=false;
        document.body.className='reading';
        try{
          if(window.parent && window.parent!==window){
            window.parent.postMessage({source:'__SRC__',hello:1},'*');
          }
        }catch(e){}
        window.addEventListener('message',function(ev){
          var d=ev.data||{};
          if(d.source==='__SRC__' && d.host==='form') setControlMode();
        });
        // A tight frame gets the compact bar; a roomy one (the pick dialog) keeps the full panel.
        function setControlMode(){
          if(EMBEDDED) return;
          EMBEDDED=true;
          document.body.className = (window.innerWidth < 720 || window.innerHeight < 560)
            ? 'embedded' : 'control';
          var bar=document.getElementById('resultbar');
          if(bar) bar.style.display='none';
          try{ if(typeof map!=='undefined' && map) map.resize(); }catch(e){}
        }

        function dedupe(points){
          var out=[];
          points.forEach(function(p){
            var last=out[out.length-1];
            if(!last||Math.abs(last[0]-p[0])>1e-9||Math.abs(last[1]-p[1])>1e-9){ out.push(p); }
          });
          return out;
        }
        function ringWkt(ring){
          if(!ring||ring.length<3) return '';
          var pts=dedupe(ring);
          if(pts.length<3) return '';
          if(pts[0][0]!==pts[pts.length-1][0]||pts[0][1]!==pts[pts.length-1][1]) pts.push(pts[0]);
          return 'POLYGON ((' + pts.map(function(p){return p[0].toFixed(6)+' '+p[1].toFixed(6);}).join(', ') + '))';
        }
        function currentRing(){
          if(state.ring) return state.ring;
          if(state.points.length>=3) return state.points.concat([state.points[0]]);
          return null;
        }
        function pickedKeys(){
          return Object.keys(state.picked).filter(function(k){return state.picked[k];}).sort();
        }
        function currentText(){
          if(state.mode==='click') return pickedKeys().join(', ');
          var ring=currentRing();
          return ring?ringWkt(ring):'';
        }
        function syncText(){
          var text=currentText();
          document.getElementById('out').value=text;
          var keys=pickedKeys();
          document.getElementById('btn-copy').textContent = state.mode==='click' ? ('复制结果'+(keys.length?('（'+keys.length+'）'):'')) : '复制结果';
          // In an embedded frame the pick is already in the form: the copy button and the
          // "paste it into …" line would only add noise.
          if(EMBEDDED){
            document.getElementById('btn-copy').style.display='none';
            document.getElementById('paste').style.display='none';
          }
          // Embedded in the node's settings drawer: hand the choice back to the form so it is
          // saved with the node, no copy-and-paste. The two fields are separate settings: click
          // mode fills "selected", the drawing modes fill "wkt" — never both.
          try{
            if(window.parent && window.parent!==window){
              window.parent.postMessage({
                source:'flowfile-map-area',
                selected: state.mode==='click' ? keys.join(', ') : '',
                wkt: state.mode==='click' ? '' : text
              }, '*');
            }
          }catch(e){}
          var box=document.getElementById('selbox');
          if(state.mode==='click' && keys.length){
            var chips=keys.map(function(k){
              var info=KEYINFO[k]||{count:1,name:k};
              var label = info.count>1 ? (k+' · '+info.count+' 个面') : (info.name||k);
              return '<span class="chip">'+esc(label)+'</span>';
            }).join('');
            box.innerHTML='已选 <span class="count">'+keys.length+'</span> 项'+(keys.length?('：'+chips):'');
            box.style.display='block';
          } else { box.style.display='none'; box.innerHTML=''; }
          renderResultBar(keys, text);
          return text;
        }
        // The Artifacts tab asks "what did this run pick?" — answer that in words, above the map.
        function renderResultBar(keys, text){
          var host=document.getElementById('resultbar-body');
          if(!host) return;
          if(state.mode==='click'){
            if(!keys.length){ host.innerHTML='<span class="resultbar__none">这次运行没有选中任何面。</span>'; return; }
            host.innerHTML = '选中 '+keys.length+' 个：' + keys.map(function(k){
              var info=KEYINFO[k]||{count:1,name:k};
              return '<span class="resultbar__chip">'+esc(info.count>1?(k+' · '+info.count+' 个面'):(info.name||k))+'</span>';
            }).join('');
            return;
          }
          host.innerHTML = text
            ? '<span class="resultbar__chip">画出的范围</span>' + esc(text.length>70 ? text.slice(0,70)+'…' : text)
            : '<span class="resultbar__none">这次运行没有画出范围。</span>';
        }
        function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
        function selectionLayer(){
          var ring=currentRing();
          var features=[];
          if(ring){ features.push({type:'Feature',geometry:{type:'Polygon',coordinates:[ring]},properties:{}}); }
          // While a polygon is being clicked out, show the path so far plus a rubber band to the
          // cursor — without it the clicks leave no trace until the shape is closed.
          var trail=state.points.slice();
          if(trail.length && state.cursor){
            features.push({type:'Feature',geometry:{type:'LineString',coordinates:trail.concat([state.cursor])},
                           properties:{__trail:1}});
          }
          state.points.forEach(function(p){ features.push({type:'Feature',geometry:{type:'Point',coordinates:p},properties:{__vertex:1}}); });
          return new deck.GeoJsonLayer({
            id:'selection', data:{type:'FeatureCollection',features:features},
            filled:true, stroked:true, pickable:false,
            getFillColor:function(f){
              var p=f.properties||{};
              return p.__trail||p.__vertex ? [0,0,0,0] : rgba(SELECT,0.16);
            },
            getLineColor:function(f){
              var p=f.properties||{};
              return p.__trail ? rgba(SELECT,0.85) : rgba(SELECT,1);
            },
            getLineWidth:function(f){ return (f.properties||{}).__trail ? 2 : 2.5; },
            lineWidthUnits:'pixels',
            getPointRadius:5, pointRadiusUnits:'pixels'
          });
        }
        function anyPicked(){ for(var k in state.picked){ if(state.picked[k]) return true; } return false; }
        function dataLayer(){
          return new deck.GeoJsonLayer({
            id:'data', data:DATA, filled:true, stroked:true, pickable:true,
            // Selection reads as "these are lit, everything else steps back": a strong red fill and
            // a heavy outline, while unselected shapes dim once anything is picked.
            getFillColor:function(f){
              var p=f.properties||{}, k=String(p.__key||'');
              if(state.picked[k]) return rgba(SELECT,0.62);
              return anyPicked() ? rgba(FILL,0.14) : rgba(FILL,OPACITY);
            },
            getLineColor:function(f){
              var p=f.properties||{}, k=String(p.__key||'');
              if(state.picked[k]) return rgba(SELECT,1);
              if(state.hover===k) return rgba(FILL,1);
              return anyPicked() ? rgba(FILL,0.45) : rgba(FILL,0.95);
            },
            getPointRadius:PR, pointRadiusUnits:'pixels', pointRadiusMinPixels:PR,
            getLineWidth:function(f){
              var p=f.properties||{}, k=String(p.__key||'');
              if(state.picked[k]) return 4.2;
              if(state.hover===k) return 3.4;
              return LW;
            },            lineWidthUnits:'pixels', lineWidthMinPixels:LW,
            onHover:function(info){
              if(state.mode!=='click'){ return; }
              var k=info&&info.object?String((info.object.properties||{}).__key||''):null;
              if(state.hover===k) return;
              state.hover=k;
              redraw();
            },
            onClick:function(info){
              if(state.mode!=='click'||!info.object) return false;
              var p=info.object.properties||{};
              // The default city extent is a reference, not a district to pick.
              if(p.__default==='1') return false;
              var key=String(p.__key);
              state.picked[key]=!state.picked[key];
              redraw();
              return true;
            },
            getTooltip:function(info){
              var p=info&&info.object&&info.object.properties; if(!p) return null;
              var out=[]; for(var k in p){ if(String(k).indexOf('__')===0) continue; out.push(k+': '+p[k]); }
              return out.length?{text:out.join('\n'),style:{backgroundColor:'rgba(17,24,39,.92)',color:'#F9FAFB',padding:'8px 10px',borderRadius:'6px',fontSize:'12px',whiteSpace:'pre-wrap'}}:null;
            }
          });
        }

        var map=null, overlay=null;
        function redraw(){
          if(overlay){ overlay.setProps({layers:[dataLayer(),selectionLayer()]}); }
          syncText();
        }
        function setMode(mode){
          // Stays put: a mode button that toggled itself off hid the result box and looked like the
          // selection was lost. Switching is enough; 清空 is the way to drop everything.
          state.mode = mode;
          document.getElementById('btn-click').className = state.mode==='click'?'on':'';
          document.getElementById('btn-rect').className = state.mode==='rect'?'on':'';
          document.getElementById('btn-poly').className = state.mode==='poly'?'on':'';
          if(state.mode!=='rect'){ state.ring=null; }
          if(state.mode!=='poly'){ state.points=[]; }
          if(state.mode!=='poly'){ state.cursor=null; }
          document.getElementById('hint').textContent = HINTS[state.mode] || '先选一种方式：点选面、拖矩形，或画多边形。';
          document.getElementById('paste').textContent = PASTE[state.mode] || '';
          var cur=map.getCanvas();
          if(state.mode==='rect'){ cur.style.cursor='crosshair'; map.dragPan.disable(); map.doubleClickZoom.disable(); }
          else if(state.mode==='poly'){ cur.style.cursor='crosshair'; map.dragPan.enable(); map.doubleClickZoom.disable(); }
          else { cur.style.cursor=''; map.dragPan.enable(); map.doubleClickZoom.enable(); }
          redraw();
        }
        function boundsOfPoints(points){
          var w=Infinity,s=Infinity,e=-Infinity,n=-Infinity;
          points.forEach(function(p){ w=Math.min(w,p[0]);s=Math.min(s,p[1]);e=Math.max(e,p[0]);n=Math.max(n,p[1]); });
          return [[w,s],[e,n]];
        }

        function bindDraw(){
          // The host, not the canvas: deck.gl's overlay canvas sits above MapLibre's own.
          var host=document.getElementById('map');
          var canvas=map.getCanvas();
          function pointAt(ev){
            var rect=canvas.getBoundingClientRect();
            var ll=map.unproject([ev.clientX-rect.left, ev.clientY-rect.top]);
            return [ll.lng, ll.lat];
          }
          host.addEventListener('mousedown',function(ev){
            if(state.mode!=='rect'||ev.button!==0) return;
            ev.preventDefault(); ev.stopPropagation();
            state.drawing=true; state.start=pointAt(ev); state.ring=null;
            if(map.dragPan) map.dragPan.disable();
          },true);
          window.addEventListener('mousemove',function(ev){
            if(state.mode!=='rect'||!state.drawing||!state.start) return;
            ev.preventDefault();
            var rect=canvas.getBoundingClientRect();
            var x=Math.max(rect.left, Math.min(rect.right, ev.clientX));
            var y=Math.max(rect.top, Math.min(rect.bottom, ev.clientY));
            var a=state.start, b=pointAt({clientX:x, clientY:y});
            state.ring=[[a[0],a[1]],[b[0],a[1]],[b[0],b[1]],[a[0],b[1]],[a[0],a[1]]];
            redraw();
          },true);
          window.addEventListener('mouseup',function(){
            if(state.mode!=='rect'||!state.drawing) return;
            state.drawing=false;
            if(state.ring && Math.abs(state.ring[0][0]-state.ring[1][0])>1e-8 && Math.abs(state.ring[1][1]-state.ring[2][1])>1e-8){
              map.fitBounds(boundsOfPoints(state.ring),{padding:60,duration:400});
            } else { state.ring=null; }
            redraw();
          },true);
          map.on('click',function(ev){
            if(state.mode!=='poly') return;
            state.points.push([ev.lngLat.lng, ev.lngLat.lat]);
            redraw();
          });
          // The rubber band needs the cursor position; without it the pending shape is invisible.
          map.on('mousemove',function(ev){
            if(state.mode!=='poly'||!state.points.length) return;
            state.cursor=[ev.lngLat.lng, ev.lngLat.lat];
            redraw();
          });
          map.on('dblclick',function(){
            if(state.mode!=='poly') return;
            // A double click arrives as two clicks first, so the corner is already pushed twice.
            if(state.points.length>=2){
              var a=state.points[state.points.length-1], b=state.points[state.points.length-2];
              if(Math.abs(a[0]-b[0])<1e-9 && Math.abs(a[1]-b[1])<1e-9){ state.points.pop(); }
            }
            if(state.points.length>=3){
              state.ring=state.points.concat([state.points[0]]);
              state.points=[];
              state.cursor=null;
              map.fitBounds(boundsOfPoints(state.ring),{padding:60,duration:400});
            }
            redraw();
          });
          document.addEventListener('keydown',function(ev){
            if(ev.key==='Escape'&&state.mode==='poly'){ state.points=[]; state.cursor=null; redraw(); }
          });
        }

        function flash(m){
          var b=document.querySelector('.badge'); if(!b) return;
          var old=b.textContent; b.textContent=m;
          setTimeout(function(){ b.textContent=old; },1800);
        }
        function showWarn(){
          var w=document.getElementById('warn'); w.style.display='block';
          var t=document.getElementById('out'); t.focus(); t.select();
          setTimeout(function(){ w.style.display='none'; },4000);
        }
        function copyText(){
          var text=currentText();
          if(!text){ flash('还没有选中内容'); return; }
          var area=document.getElementById('out');
          // The preview runs in a sandboxed iframe, where navigator.clipboard is often denied;
          // execCommand on the selected textarea still works there.
          function fallback(){
            try{
              area.focus(); area.select();
              var ok=document.execCommand && document.execCommand('copy');
              if(ok){ flash('已复制'); } else { showWarn(); }
            }catch(e){ showWarn(); }
          }
          try{
            if(navigator.clipboard && navigator.clipboard.writeText){
              navigator.clipboard.writeText(text).then(function(){ flash('已复制'); }, fallback);
              return;
            }
          }catch(e){}
          fallback();
        }
        function downloadGeoJson(){
          var features=[];
          if(state.mode==='click'){
            var keys=pickedKeys();
            DATA.features.forEach(function(f){
              if(keys.indexOf(String((f.properties||{}).__key))>=0){ features.push(f); }
            });
          } else {
            var ring=currentRing();
            if(!ring){ flash('还没有画出范围'); return; }
            features.push({type:'Feature',geometry:{type:'Polygon',coordinates:[ring]},properties:{}});
          }
          if(!features.length){ flash('还没有选中内容'); return; }
          var blob=new Blob([JSON.stringify({type:'FeatureCollection',features:features},null,2)],{type:'application/geo+json'});
          var a=document.createElement('a');
          a.href=URL.createObjectURL(blob); a.download='area.geojson';
          document.body.appendChild(a); a.click(); document.body.removeChild(a);
        }

        function start(){
          map=new maplibregl.Map({
            container:'map', style:STYLE,
            center:[(BOUNDS[0][0]+BOUNDS[1][0])/2,(BOUNDS[0][1]+BOUNDS[1][1])/2],
            zoom:9, maxZoom:21, maxPitch:85, attributionControl:{compact:true}
          });
          map.on('load',function(){
            try{
              overlay=new deck.MapboxOverlay({interleaved:false,layers:[dataLayer(),selectionLayer()]});
              map.addControl(overlay);
              map.fitBounds(BOUNDS,{padding:60,duration:0});
              bindDraw();
              document.getElementById('btn-click').onclick=function(){ setMode('click'); };
              document.getElementById('btn-rect').onclick=function(){ setMode('rect'); };
              document.getElementById('btn-poly').onclick=function(){ setMode('poly'); };
              document.getElementById('btn-clear').onclick=function(){
                state.ring=null; state.points=[]; state.picked={}; state.hover=null; state.cursor=null; redraw();
              };
              document.getElementById('btn-copy').onclick=copyText;
              document.getElementById('btn-download').onclick=downloadGeoJson;
              window.__map=map; window.__overlay=overlay;
              if(MODE){ setMode(MODE); }
              redraw();
            }catch(err){ fail('deck.gl 叠加到底图失败: '+err.message); }
          });
          map.on('error',function(e){ if(e&&e.error&&!map.loaded()) fail('底图加载失败：'+e.error.message); });
        }

        loadLib(DECK_SRC,function(){return !!window.deck;},function(ok){
          if(!ok||!window.deck){ fail('地图组件加载失败：本机 /vendor 与 npm 镜像（unpkg / jsDelivr / jsdmirror）都没取到。断网环境请确认 flowfile_core 的 /vendor 可访问。'); return; }
          addStyles(ML_CSS);
          loadLib(ML_JS,function(){return !!window.maplibregl;},function(okMap){
            if(!okMap||!window.maplibregl||!deck.MapboxOverlay){ fail('地图组件加载失败：本机 /vendor 与 npm 镜像（unpkg / jsDelivr / jsdmirror）都没取到。断网环境请确认 flowfile_core 的 /vendor 可访问。'); return; }
            start();
          });
        });
        })();</script></body></html>
        """
        page = template
        for token, value in (
            ("__SOURCES__", json.dumps(deck_sources)),
            ("__STYLE__", json.dumps(style)),
            ("__DATA__", payload.replace("</", "<\\/")),
            ("__BOUNDS__", json.dumps(bounds)),
            ("__MODE__", json.dumps(mode if mode in ("click", "rect", "poly") else None)),
            ("__PRESELECTED__", json.dumps(preselected if mode == "click" else [])),
            ("__FILL__", str(cfg.fill_color.value or "#3D9BF2")),
            ("__POINT_RADIUS__", str(float(cfg.point_radius.value or 2.5))),
            ("__SELECT__", str(cfg.select_color.value or "#E5484D")),
            ("__BADGE__", html.escape(badge)),
            ("__SRC__", "flowfile-map-area"),
            ("__BG__", colors["bg"]),
            ("__INK__", colors["ink"]),
            ("__PANEL__", colors["panel"]),
            ("__PANEL_INK__", colors["panel_ink"]),
            ("__PANEL_BORDER__", colors["panel_border"]),
            ("__ERR_INK__", colors["err_ink"]),
        ):
            page = page.replace(token, value)
        return page

    # --- run --------------------------------------------------------------

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame | None:
        try:
            name_column, geometry_column = self._names()
        except ValueError:
            return None
        return pl.LazyFrame(
            schema={
                name_column: pl.Utf8,
                geometry_column: pl.Utf8,
                "longitude": pl.Float64,
                "latitude": pl.Float64,
                "area_km2": pl.Float64,
            }
        )

    def _area_rows(self, shapes: list) -> pl.DataFrame:
        """One output row per (label, WKT) shape."""
        name_column, geometry_column = self._names()
        labels, geometries, lons, lats, areas = [], [], [], [], []
        for label, text in shapes:
            rings = self._parse_wkt_rings(text)
            if not rings:
                continue
            cx, cy, area_m2 = self._ring_stats(rings[0])
            labels.append(str(label))
            geometries.append(text)
            lons.append(cx)
            lats.append(cy)
            areas.append(area_m2 / 1e6)
        return pl.DataFrame(
            {
                name_column: pl.Series(name_column, labels, dtype=pl.Utf8),
                geometry_column: pl.Series(geometry_column, geometries, dtype=pl.Utf8),
                "longitude": pl.Series("longitude", lons, dtype=pl.Float64),
                "latitude": pl.Series("latitude", lats, dtype=pl.Float64),
                "area_km2": pl.Series("area_km2", areas, dtype=pl.Float64),
            }
        )

    def _selected_shapes(self, frame: pl.DataFrame) -> list:
        """Rows whose key value was picked on the map, as (label, wkt) pairs."""
        cfg = self.settings_schema.pick
        raw = (cfg.selected.value or "").strip()
        if not raw:
            flowfile_ctx.log_warning(  # noqa: F821
                "还没有选范围：运行后在设置面板下方的地图上点选要的面，选择会直接写回「已选」，再运行一次即可。"
            )
            return []
        wanted = {part.strip() for part in raw.replace("，", ",").split(",") if part.strip()}
        key_column = self._key_column()
        geometry_column = (self.settings_schema.data.geometry_column.value or "").strip() or "geometry"
        if geometry_column not in frame.columns:
            raise ValueError(
                "找不到几何列。请把带几何的面数据接到本节点，或在「行政区划文件」里选一个 GeoJSON。"
            )

        shapes = []
        for index in range(frame.height):
            key = self._key_of(frame, key_column, index)
            if key not in wanted:
                continue
            value = frame[geometry_column][index]
            text = value.decode("utf-8", "ignore") if isinstance(value, (bytes, bytearray)) else value
            if isinstance(text, str) and text.strip():
                shapes.append((key, text.strip()))
        if not shapes:
            raise ValueError(
                f"数据里没有「已选」中的任何一个标识：{', '.join(sorted(wanted)[:6])}。"
                "请确认「点选用哪一列作标识」选对了列，并且粘贴的是地图上给出的值。"
            )
        return shapes

    def _build_document(self, inputs):
        """The map HTML for the settings as they are, plus the shapes it drew.

        Split out of process() so the settings drawer can open the map before the node
        has run: this node has no data to compute, the map follows the settings and the
        boundary file alone (an upstream connection is only a fallback shape source,
        and is never touched here — that collect belongs to process(), on the worker).
        """
        map_cfg = self.settings_schema.map
        colors = self._theme_colors(map_cfg.theme.value or "light")
        mode = self._mode()
        key_column = self._key_column()
        max_features = max(1, int(self.settings_schema.data.max_features.value or 20000))

        # The boundary file is the shape source whenever one is given: the node reports the code
        # of a district, so it has to read the file that has that code. An upstream connection is
        # only a fallback for feeding shapes in from another node.
        boundary_path = (self.settings_schema.data.boundary_path.value or "").strip()
        if boundary_path:
            frame = self._geojson_frame(boundary_path)
        elif inputs:
            frame = inputs[0].collect()
        else:
            frame = pl.DataFrame()

        page_mode = {"click": "click", "draw": "rect", "bbox": "rect", "wkt": "poly"}.get(mode)
        features = self._features(frame, max_features, key_column) if frame.height else []
        # Nothing chosen and nothing wired in: draw the city extent instead of an
        # empty canvas, and let it stand in as the range below.
        default_extent = not features
        if default_extent:
            features = [self._default_feature()]
        bounds = self._bounds(features)
        style = self._basemap_style(
            map_cfg.basemap.value or "carto_light",
            getattr(map_cfg, "tile_url", None) and map_cfg.tile_url.value,
            getattr(map_cfg, "style_url", None) and map_cfg.style_url.value,
            getattr(map_cfg, "offline_map_url", None) and map_cfg.offline_map_url.value,
        ) or self._blank_style(colors)
        badge = f"{len(features)} 个图形" if not default_extent else "未选区县：先显示苏州范围（矩形参考框），可换成行政区划文件"
        return self._page(features, bounds, style, colors, page_mode, badge), frame, default_extent

    def render_settings_preview(self) -> str:
        """The map for the settings as they are now, for the drawer to show before a run.

        Core calls this when the map button is pressed and the node has no artifact
        yet, so picking an area never requires running a node that computes nothing.
        """
        document, _, _ = self._build_document(None)
        return document

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        cfg = self.settings_schema.pick
        mode = self._mode()
        configured_name = (self.settings_schema.artifact.artifact_name.value or "").strip()
        if configured_name in ("", "map_area"):
            try:
                node_id = flowfile_ctx._get_context_value("node_id")  # noqa: F821
            except Exception:
                node_id = None
            artifact_name = f"map_area_{node_id}" if node_id is not None else "map_area"
        else:
            artifact_name = configured_name

        document, frame, default_extent = self._build_document(inputs)

        try:
            flowfile_ctx.delete_artifact(artifact_name)  # noqa: F821
        except Exception:
            pass
        flowfile_ctx.publish_artifact(artifact_name, document, preview=True)  # noqa: F821
        flowfile_ctx.log_info(f"地图已生成：'{artifact_name}'")  # noqa: F821

        if mode == "click":
            raw_selected = (cfg.selected.value or "").strip()
            drawn = (cfg.wkt.value or "").strip()
            # A drawn shape is a complete range answer on its own. Reading only "selected" here
            # turned a large hand-drawn area into zero rows whenever the mode selector still said
            # click, which looked like the last node had lost the data.
            if not raw_selected and drawn:
                flowfile_ctx.log_info(  # noqa: F821
                    "「已选」为空但「范围 WKT」有内容：按画出的范围计算。"
                    "也可以把「范围来源」改成「粘贴地图上画出的形状」。"
                )
                shapes = [(self._label("画出的范围"), drawn)]
            elif not raw_selected and default_extent:
                # Nothing was chosen: answering with the city extent beats an empty
                # output, as long as the log says so.
                flowfile_ctx.log_info(  # noqa: F821
                    "没有选择任何区县，按「苏州范围」矩形参考框输出。"
                    "要缩小范围：选行政区划文件后在地图上点选区/乡。"
                )
                shapes = [(self._label("苏州范围"), self._default_wkt())]
            else:
                shapes = self._selected_shapes(frame)
        elif mode == "draw":
            text = (cfg.wkt.value or "").strip()
            if not text:
                raise ValueError(
                    "「范围 WKT」是空的。请在本节点的「产物」页签打开地图，拖出矩形或多边形，"
                    "点「复制结果」再粘贴到这里。"
                )
            shapes = [(self._label("画出的范围"), text)]
        elif mode == "wkt":
            text = (cfg.wkt.value or "").strip()
            if not text:
                raise ValueError("「范围 WKT」是空的。请填写 POLYGON / MULTIPOLYGON。")
            shapes = [(self._label("粘贴的范围"), text)]
        else:
            west, south, east, north = (cfg.west.value, cfg.south.value, cfg.east.value, cfg.north.value)
            if None in (west, south, east, north):
                raise ValueError("矩形范围需要四个数字：西经、南纬、东经、北纬。")
            west, south, east, north = float(west), float(south), float(east), float(north)
            if east <= west or north <= south:
                raise ValueError("矩形范围应满足 西 < 东 且 南 < 北，请检查四个数字。")
            text = (
                f"POLYGON (({west} {south}, {east} {south}, {east} {north}, "
                f"{west} {north}, {west} {south}))"
            )
            shapes = [(self._label(f"{west:.4f},{south:.4f} ~ {east:.4f},{north:.4f}"), text)]

        result = self._area_rows(shapes)
        if result.height == 0:
            if mode == "click":
                # Nothing picked yet: a green node with an empty range table, so the first run stops
                # at the map instead of failing.
                flowfile_ctx.log_info("尚未选择面：输出 0 行范围。运行后在设置面板的地图上点选即可。")  # noqa: F821
                return result.lazy()
            raise ValueError("选出的范围不是可读的面（POLYGON / MULTIPOLYGON），请重新在地图上选一次。")
        flowfile_ctx.log_info(f"范围 {result.height} 行，输出列：{', '.join(result.columns)}")  # noqa: F821
        return result.lazy()
