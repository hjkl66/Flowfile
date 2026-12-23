import polars as pl
from flowfile import node_designer as nd
import html
import json
import math


class MapPreviewDeckGlSettings(nd.NodeSettings):
    map: nd.Section = nd.Section(
        title="地图",
        description="用 deck.gl（WebGL）把几何列画成交互地图，运行后从本节点的「产物」页签打开。支持拖动平移、滚轮缩放、右键倾斜；数据原样透传，「标签分档」启用时额外追加一列分组。",
        geometry_column=nd.ColumnSelector(
            label="几何列",
            required=True,
            data_types=[
                "Binary",
                "String",
            ],
        ),
        label_columns=nd.ColumnSelector(
            label="悬停显示",
            multiple=True,
        ),
        color_by_column=nd.ColumnSelector(
            label="按此列着色",
        ),
        max_features=nd.NumericInput(
            label="最多绘制",
            default=50000.0,
            min_value=1.0,
        ),
    )

    style: nd.Section = nd.Section(
        title="样式",
        description="底图只有浅色和彩色两种，均来自离线底图服务；默认浅色。",
        basemap=nd.SingleSelect(
            label="底图",
            options=[
                ("light", "浅色"),
                ("color", "彩色"),
            ],
            default="light",
        ),
        offline_map_url=nd.TextInput(
            label="离线底图服务地址",
            default="http://127.0.0.1:3033",
            placeholder="例如 http://127.0.0.1:3033",
        ),
        fill_color=nd.TextInput(
            label="图形颜色",
            default="#3D9BF2",
        ),
        stroke_color=nd.TextInput(
            label="轮廓颜色",
            default="#1B4F9C",
        ),
        point_radius=nd.NumericInput(
            label="点半径（像素）",
            default=2.5,
            min_value=0.5,
        ),
        line_width=nd.NumericInput(
            label="线宽（像素）",
            default=2.0,
            min_value=0.5,
        ),
        opacity=nd.NumericInput(
            label="透明度",
            default=0.85,
            min_value=0.05,
            max_value=1.0,
        ),
        pitch=nd.NumericInput(
            label="俯仰角（度）",
            default=0.0,
            min_value=0.0,
            max_value=80.0,
        ),
    )

    label: nd.Section = nd.Section(
        title="标签分档",
        description="按一个数值列排名分成几档：第一档、第二档、其余各一个标签一种颜色，并把这一列追加到输出。留空「排名依据」就不分档；第二档上限不大于第一档时变成两档。",
        rank_column=nd.ColumnSelector(
            label="排名依据（数值列）",
            data_types=[nd.Types.Numeric],
        ),
        rank_top_n=nd.NumericInput(
            label="第一档：前 N 名",
            default=20.0,
            min_value=1.0,
        ),
        rank_top_label=nd.TextInput(
            label="第一档标签",
            default="高发",
        ),
        rank_top_color=nd.TextInput(
            label="第一档颜色",
            default="#E5484D",
        ),
        rank_mid_n=nd.NumericInput(
            label="第二档：前 N 名（含第一档）",
            default=50.0,
            min_value=1.0,
        ),
        rank_mid_label=nd.TextInput(
            label="第二档标签",
            default="多发",
        ),
        rank_mid_color=nd.TextInput(
            label="第二档颜色",
            default="#F2994A",
        ),
        rank_other_label=nd.TextInput(
            label="其余标签",
            default="正常",
        ),
        rank_other_color=nd.TextInput(
            label="其余颜色",
            default="#9AA5B8",
        ),
        rank_label_column=nd.TextInput(
            label="追加列名",
            default="分组",
        ),
    )

    artifact: nd.Section = nd.Section(
        title="保存的地图",
        artifact_name=nd.TextInput(
            label="名称（留空自动按节点区分）",
            default="",
            placeholder="留空自动生成，如 map_preview_deckgl_22",
        ),
    )



class MapPreviewDeckGl(nd.CustomNodeBase):
    node_name: str = "Map Preview DeckGL"
    node_category: str = "Spatial"
    node_icon: str = "map_preview_deckgl__icon.png"
    title: str = "地图预览DeckGL"
    intro: str = "用 WebGL（deck.gl）把图形画成交互地图，可平移、缩放、倾斜。点很密集或需要真实地图手感时用它；需要「前 N 名 / 其余」两档着色时用「标签分档」。"
    author: str = "flowfile-local"
    version: str = "0.7.0"
    tags: list[str] = [
        "geospatial",
        "map",
        "deckgl",
        "webgl",
        "preview",
    ]
    environment: str = "kernel"
    # A kernel baseline ships polars; declaring it lets the drawer match a kernel
    # for the user instead of leaving them to pick one blind.
    dependencies: list[str] = ["polars"]
    example_inputs: list[dict[str, list]] = [
        {
            "geometry": [
                "POINT (4.9001 52.3789)",
                "LINESTRING (4.8850 52.3650, 4.8950 52.3700, 4.9050 52.3760)",
                "POLYGON ((4.88 52.36, 4.92 52.36, 4.92 52.39, 4.88 52.39, 4.88 52.36))",
            ],
            "kind": [
                "stop",
                "route",
                "district",
            ],
        },
    ]
    example_settings: dict[str, dict] = {
        "map": {
            "geometry_column": "geometry",
            "label_columns": [
                "kind",
            ],
            "color_by_column": "kind",
            "max_features": 50000,
        },
        "label": {
            "rank_column": "",
            "rank_top_n": 20,
            "rank_top_label": "高发",
            "rank_top_color": "#E5484D",
            "rank_mid_n": 50,
            "rank_mid_label": "多发",
            "rank_mid_color": "#F2994A",
            "rank_other_label": "正常",
            "rank_other_color": "#9AA5B8",
            "rank_label_column": "分组",
        },
        "style": {
            "fill_color": "#3D9BF2",
            "stroke_color": "#1B4F9C",
            "point_radius": 5,
            "line_width": 2,
            "opacity": 0.85,
            "pitch": 0,
        },
        "artifact": {
            "artifact_name": "map_preview_deckgl",
        },
    }
    settings_schema: MapPreviewDeckGlSettings = MapPreviewDeckGlSettings()


    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        cfg = self.settings_schema.map
        style = self.settings_schema.style
        colors = self._theme_colors("light")
        configured_name = (self.settings_schema.artifact.artifact_name.value or "").strip()
        if configured_name in ("", "map_preview_deckgl"):
            try:
                node_id = flowfile_ctx._get_context_value("node_id")  # noqa: F821
            except Exception:
                node_id = None
            artifact_name = f"map_preview_deckgl_{node_id}" if node_id is not None else "map_preview_deckgl"
        else:
            artifact_name = configured_name
        geometry_column = (cfg.geometry_column.value or "geometry").strip() or "geometry"
        max_features = max(1, int(cfg.max_features.value or 50000))

        lf = inputs[0]
        df = lf.collect()
        df, ranked = self._apply_rank(df)
        self._rank = ranked
        self._rank_missing = getattr(self, "_rank_missing", None)

        if geometry_column not in df.columns:
            document = self._message_page(
                "找不到几何列",
                f"输入里没有列 '{geometry_column}'。当前列：{', '.join(df.columns) or '(无)'}。",
                colors,
            )
        elif df.height == 0:
            document = self._message_page("没有可绘制的数据", "输入没有数据行。", colors)
        else:
            features, null_count, unsupported = self._features(df, cfg, max_features)
            if not features:
                document = self._message_page(
                    "没有可绘制的图形",
                    f"共 {df.height} 行，但几何列里没有能解析的 WKT/WKB。",
                    colors,
                )
            else:
                notes = [f"{len(features)} 个图形"]
                if null_count:
                    notes.append(f"跳过 {null_count} 个空几何")
                if unsupported:
                    notes.append(f"跳过 {unsupported} 个无法解析的几何")
                if df.height > max_features:
                    notes.append(f"只画前 {max_features} 行")
                if ranked:
                    series = df[ranked["name"]].value_counts()
                    counts = {row[0]: row[1] for row in series.iter_rows()}
                    parts = [f"{tier['label']} {counts.get(tier['label'], 0)}" for tier in ranked["tiers"]]
                    rest = ranked["rest"]["label"]
                    parts.append(f"{rest} {counts.get(rest, 0)}")
                    notes.append(" · ".join(parts))
                elif getattr(self, "_rank_missing", None):
                    notes.append(f"排名依据列 '{self._rank_missing}' 不存在，已跳过")
                if getattr(self, "_shrink_step", 1) > 1:
                    notes.append(f"普通图形按 1/{self._shrink_step} 抽稀")
                bounds = self._bounds()
                pitch = float(style.pitch.value or 0.0)
                document = self._page(features, bounds, pitch, style, colors, " · ".join(notes))

        # A node that published under this name may be gone while its artifact stays behind,
        # and publishing an existing name is refused - replace it instead of failing.
        try:
            flowfile_ctx.delete_artifact(artifact_name)  # noqa: F821
        except Exception:
            pass
        flowfile_ctx.publish_artifact(artifact_name, document, preview=True)  # noqa: F821
        flowfile_ctx.log_info(f"Published deck.gl map '{artifact_name}' ({len(document)} bytes)")  # noqa: F821
        return df.lazy() if ranked else lf

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        """Data passes through, plus the label column when「排名依据」is set."""
        rank = self._rank_settings()
        if rank is None:
            return inputs[0]
        return inputs[0].with_columns(pl.lit(rank["rest"]["label"], dtype=pl.String).alias(rank["name"]))

    @staticmethod
    def _class_sort_key(value: str):
        """Order class labels like "10–20" by their lower bound."""
        head = value.split("–")[0].strip()
        try:
            return (0, float(head))
        except ValueError:
            return (1, value)

    def _class_column(self, df: pl.DataFrame, column: str) -> str:
        """Fold a high-cardinality numeric column into at most 6 readable classes."""
        if column not in df.columns or not df[column].dtype.is_numeric():
            return column
        distinct = df[column].n_unique()
        if distinct <= 6:
            return column
        series = df[column].drop_nulls().cast(pl.Float64)
        if series.len() == 0:
            return column
        quantiles = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
        edges = [float(series.quantile(q) or 0.0) for q in quantiles]
        edges = sorted(set(edges))
        if len(edges) < 2:
            return column
        name = f"{column}_档"
        expr = pl.lit(f"{edges[-1]:.0f} 以上", dtype=pl.Utf8)
        for low, high in reversed(list(zip(edges[:-1], edges[1:]))):
            expr = (
                pl.when(pl.col(column).cast(pl.Float64, strict=False) < high)
                .then(pl.lit(f"{low:.0f}–{high:.0f}", dtype=pl.Utf8))
                .otherwise(expr)
            )
        df.insert_column(df.width, expr.alias(name))
        return name

    def _rank_settings(self) -> dict | None:
        """The label bucketing settings, or None when「排名依据」is empty."""
        section = getattr(self.settings_schema, "label", None)
        if section is None:
            return None
        column = (section.rank_column.value or "").strip()
        if not column:
            return None

        def text(component, fallback: str) -> str:
            return (getattr(section, component).value or "").strip() or fallback

        top_n = max(1, int(section.rank_top_n.value or 20))
        tiers = [{"upto": top_n, "label": text("rank_top_label", "高发"), "color": text("rank_top_color", "#E5484D")}]
        mid_n = int(section.rank_mid_n.value or 0)
        if mid_n > top_n:
            tiers.append(
                {"upto": mid_n, "label": text("rank_mid_label", "多发"), "color": text("rank_mid_color", "#F2994A")}
            )
        rest = {"label": text("rank_other_label", "正常"), "color": text("rank_other_color", "#9AA5B8")}
        weights = {tiers[0]["label"]: 1.0}
        if len(tiers) > 1:
            weights[tiers[1]["label"]] = 1.0
        return {
            "column": column,
            "tiers": tiers,
            "rest": rest,
            "weights": weights,
            "emphasis": {tier["label"] for tier in tiers},
            "name": text("rank_label_column", "分组"),
        }

    def _apply_rank(self, df: pl.DataFrame):
        """Add the label column: rank descends on the metric, ties share a rank.

        Returns (frame, rank settings) — the settings are None when bucketing is off or
        the named column is absent (recorded in self._rank_missing for the badge note).
        """
        rank = self._rank_settings()
        if rank is None:
            return df, None
        if rank["column"] not in df.columns:
            self._rank_missing = rank["column"]
            return df, None
        metric = pl.col(rank["column"]).cast(pl.Float64, strict=False).fill_null(float("-inf"))
        label = pl.lit(rank["rest"]["label"])
        for tier in reversed(rank["tiers"]):
            label = pl.when(pl.col("__ff_rank__") <= tier["upto"]).then(pl.lit(tier["label"])).otherwise(label)
        labeled = (
            df.with_columns(metric.rank("min", descending=True).alias("__ff_rank__"))
            .with_columns(label.alias(rank["name"]))
            .drop("__ff_rank__")
        )
        return labeled, rank

    def _looks_like_hex_wkb(self, value: str) -> bool:
        """True for the hex text a PostGIS geometry column arrives as.

        A cheap shape test only: even length and every character a hex digit.
        WKT starts with a letter cluster (`POLYGON`, `POINT`, …) and a `(`, so it
        never passes; the decoder still rejects anything malformed.
        """
        text = value.strip()
        if len(text) < 10 or len(text) % 2 != 0:
            return False
        return all(c in "0123456789abcdefABCDEF" for c in text)

    def _decode_wkb(self, data: bytes) -> dict | None:
        """Decode WKB/EWKB into {'type': ..., 'coords': ...} using the stdlib only.

        Points -> (x, y); lines -> [(x, y), ...]; polygons -> [ring, ...];
        multi-geometries -> a list of the member dicts. Z/M ordinates are dropped.
        Returns None for unsupported or malformed input.
        """
        import struct

        pos = 0

        def read_geometry() -> dict | None:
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

            def read_point() -> tuple:
                nonlocal pos
                values = struct.unpack_from(fmt, data, pos)
                pos += size
                return (values[0], values[1])

            def read_ring() -> list:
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

    def _decode_wkt(self, text: str) -> dict | None:
        """Parse 2D WKT into the same shape as _decode_wkb. Z/M are dropped; EMPTY returns None."""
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
                return {
                    "type": "MultiPoint",
                    "coords": [{"type": "Point", "coords": c} for c in parse_list(0)],
                }
            if name == "MULTILINESTRING":
                return {
                    "type": "MultiLineString",
                    "coords": [{"type": "LineString", "coords": c} for c in parse_list(1)],
                }
            if name == "MULTIPOLYGON":
                return {
                    "type": "MultiPolygon",
                    "coords": [{"type": "Polygon", "coords": c} for c in parse_list(2)],
                }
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
        """Break a geometry into drawable primitives: ('point', (x,y)) / ('line', [...]) / ('polygon', [rings])."""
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

    def _features(self, df: pl.DataFrame, cfg, max_features: int):
        """GeoJSON features, plus the number of rows skipped for a null/unreadable shape."""
        palette = [
            "#3D9BF2", "#F2994A", "#27AE60", "#EB5757", "#9B51E0",
            "#2D9CDB", "#F2C94C", "#56CCF2", "#BB6BD9", "#6FCF97",
        ]
        geometry_column = (cfg.geometry_column.value or "geometry").strip() or "geometry"
        label_columns = [c for c in (cfg.label_columns.value or []) if c in df.columns]
        rank = getattr(self, "_rank", None)
        if rank is not None:
            # The bucket and the metric it came from are the point of the map - always show them.
            for extra in (rank["name"], rank["column"]):
                if extra in df.columns and extra not in label_columns:
                    label_columns.append(extra)

        requested_color = cfg.color_by_column.value or None
        color_column = requested_color if requested_color in df.columns else None

        colors: dict[str, str] = {}
        if rank is not None and (color_column is None or color_column == rank["name"]):
            color_column = rank["name"]
            for tier in rank["tiers"]:
                colors[tier["label"]] = tier["color"]
            colors.setdefault(rank["rest"]["label"], rank["rest"]["color"])
        elif color_column is not None:
            # A numeric column (speed, flow, area…) has hundreds of distinct values, so one
            # colour per value paints a meaningless rainbow. Fold it into a few quantile
            # classes and colour those instead.
            color_column = self._class_column(df, color_column)
            values = [str(v) for v in df[color_column].to_list() if v is not None]
            for value in sorted(set(values), key=self._class_sort_key):
                colors[value] = palette[len(colors) % len(palette)]

        features: list = []
        null_count = 0
        unsupported = 0

        parsed: list = []
        for index, raw in enumerate(df[geometry_column].head(max_features).to_list()):
            geom = None
            if isinstance(raw, (bytes, bytearray)):
                geom = self._decode_wkb(bytes(raw))
            elif isinstance(raw, str):
                geom = self._decode_wkt(raw)
                # A PostGIS geometry column reaches us as the server's hex text
                # (`0101000020E6100000…`), not as WKT and not as bytes. Without
                # this the whole table reads as unparseable and the map is blank.
                if geom is None and self._looks_like_hex_wkb(raw):
                    geom = self._decode_wkb(bytes.fromhex(raw.strip()))
            if geom is None:
                if raw is None:
                    null_count += 1
                else:
                    unsupported += 1
                continue
            props = {"__row": index}
            for column in label_columns:
                value = df[column][index]
                props[column] = None if value is None else str(value)
            if color_column is not None:
                value = df[color_column][index]
                props["__color"] = colors.get("null" if value is None else str(value), "#8297A8")
            emphasized = False
            if rank is not None:
                weight = rank["weights"].get(props.get(rank["name"]), 1.0)
                if weight > 1:
                    props["__weight"] = weight
                emphasized = props.get(rank["name"]) in rank["emphasis"]
            parsed.append((geom, props, emphasized))

        # A 1:1 map of a whole road network embeds hundreds of thousands of vertices. Thin the
        # unhighlighted shapes down to a point budget - the highlighted ones keep every vertex.
        # 12k highway segments need ~41k vertices, so a 40k budget used to thin them 1/2 and the
        # road broke into dashes; the budget leaves room for that case and still caps huge maps.
        point_budget = 200000
        light_points = sum(self._point_count(g) for g, _, emph in parsed if not emph)
        step = 1 if light_points <= point_budget else math.ceil(light_points / point_budget)
        self._shrink_step = step

        bbox = [math.inf, math.inf, -math.inf, -math.inf]
        sample: list = []
        seen = 0

        def grow(x: float, y: float) -> None:
            nonlocal seen
            bbox[0] = min(bbox[0], x)
            bbox[1] = min(bbox[1], y)
            bbox[2] = max(bbox[2], x)
            bbox[3] = max(bbox[3], y)
            # A sampled copy feeds the trimmed view bounds below: one stray GPS fix
            # must not zoom the whole map out.
            seen += 1
            if seen % 29 == 0 and len(sample) < 60000:
                sample.append((x, y))

        for geom, props, emphasized in parsed:
            thin = 1 if emphasized else step
            points_out: list = []
            lines_out: list = []
            polygons_out: list = []
            raw_points: list = []
            raw_lines: list = []
            raw_polygons: list = []
            for kind, coords in self._flatten(geom):
                if kind == "point":
                    raw_points.append(coords)
                elif kind == "line":
                    raw_lines.append(coords)
                else:
                    raw_polygons.append(coords)
            for coords in raw_points:
                x, y = round(coords[0], 6), round(coords[1], 6)
                grow(x, y)
                points_out.append([x, y])
            for coords in self._stitch(raw_lines):
                line = [[round(x, 6), round(y, 6)] for x, y in self._thin(coords, thin)]
                for x, y in line:
                    grow(x, y)
                lines_out.append(line)
            for coords in raw_polygons:
                rings = [[[round(x, 6), round(y, 6)] for x, y in self._thin(ring, thin)] for ring in coords]
                for ring in rings:
                    for x, y in ring:
                        grow(x, y)
                polygons_out.append(rings)
            for geometry in self._geometry_payload(points_out, lines_out, polygons_out):
                features.append({"type": "Feature", "geometry": geometry, "properties": dict(props)})

        self._bbox = bbox if features else None
        self._sample = sample
        self._colors = colors
        self._color_column = color_column
        return features, null_count, unsupported

    @staticmethod
    def _geometry_payload(points: list, lines: list, polygons: list) -> list:
        """One feature per shape family: a Multi* keeps a road's fragments under one tooltip.

        A unioned road arrives as hundreds of separate LineStrings; emitting one feature each
        would repeat the row's properties (and the GeoJSON scaffolding) that many times.
        """
        present = [k for k, values in (("point", points), ("line", lines), ("polygon", polygons)) if values]
        if len(present) == 1:
            kind = present[0]
            if kind == "point":
                single = len(points) == 1
                return [
                    {
                        "type": "Point" if single else "MultiPoint",
                        "coordinates": points[0] if single else points,
                    }
                ]
            if kind == "line":
                single = len(lines) == 1
                return [
                    {
                        "type": "LineString" if single else "MultiLineString",
                        "coordinates": lines[0] if single else lines,
                    }
                ]
            single = len(polygons) == 1
            return [
                {
                    "type": "Polygon" if single else "MultiPolygon",
                    "coordinates": polygons[0] if single else polygons,
                }
            ]
        out = [{"type": "Point", "coordinates": point} for point in points]
        out += [{"type": "LineString", "coordinates": line} for line in lines]
        out += [{"type": "Polygon", "coordinates": rings} for rings in polygons]
        return out

    def _point_count(self, geom: dict) -> int:
        kind = geom["type"]
        if kind == "Point":
            return 1
        if kind == "LineString":
            return len(geom["coords"])
        if kind == "Polygon":
            return sum(len(ring) for ring in geom["coords"])
        return sum(self._point_count(member) for member in geom["coords"])

    @staticmethod
    def _stitch(lines: list) -> list:
        """Join fragments whose endpoints meet, so one road becomes a few chains, not dozens.

        A unioned road arrives as many short stubs; thinning them one by one can only keep or
        drop a whole stub, while a joined chain can lose interior vertices and keep its shape.
        """
        if len(lines) <= 1:
            return list(lines)
        chains: list = []
        current = list(lines[0])
        for nxt in lines[1:]:
            if not current or not nxt:
                current = list(nxt)
            elif current[-1] == nxt[0]:
                current.extend(nxt[1:])
            elif current[0] == nxt[-1]:
                current = list(nxt[:-1]) + current
            else:
                chains.append(current)
                current = list(nxt)
        chains.append(current)
        return chains

    @staticmethod
    def _thin(points: list, step: int, ordinal: int = 0) -> list:
        """Keep every ``step``-th vertex plus the last one, so the shape keeps its extent."""
        if step <= 1 or len(points) <= 2:
            return points
        kept = points[::step]
        if kept[-1] != points[-1]:
            kept.append(points[-1])
        return kept

    def _bounds(self) -> list:
        """[[west, south], [east, north]] for deck's own fitBounds.

        Trimmed to the 0.5–99.5 percentile of a coordinate sample, so a handful of bad
        fixes cannot push the real data into a corner of an oversized view.
        """
        bbox = self._bbox
        if bbox is None:
            return [[-1.0, -1.0], [1.0, 1.0]]
        sample = getattr(self, "_sample", None) or []
        if len(sample) >= 40:
            xs = sorted(x for x, _ in sample)
            ys = sorted(y for _, y in sample)
            lo = max(0, int(len(xs) * 0.005))
            hi = min(len(xs) - 1, int(len(xs) * 0.995))
            trimmed = [xs[lo], ys[lo], xs[hi], ys[hi]]
            if trimmed[2] > trimmed[0] and trimmed[3] > trimmed[1]:
                bbox = trimmed
        if bbox[2] - bbox[0] < 1e-6 and bbox[3] - bbox[1] < 1e-6:
            return [[bbox[0] - 0.01, bbox[1] - 0.01], [bbox[2] + 0.01, bbox[3] + 0.01]]
        return [[bbox[0], bbox[1]], [bbox[2], bbox[3]]]

    def _legend_html(self, cfg) -> str:
        column = getattr(self, "_color_column", None)
        colors = getattr(self, "_colors", None)
        if not column or not colors:
            return ""
        items = "".join(
            f"<span><i style='background:{color}'></i>{html.escape(name)}</span>"
            for name, color in list(colors.items())[:12]
        )
        return f"<strong>{html.escape(str(column))}</strong>{items}"

    def _theme_colors(self, theme: str) -> dict:
        """Page and overlay colours for the light (white) or dark card."""
        if str(theme).lower() == "dark":
            return {
                "bg": "#111827",
                "ink": "#E5E7EB",
                "panel": "rgba(17,24,39,.86)",
                "panel_ink": "#E5E7EB",
                "panel_border": "rgba(255,255,255,.12)",
                "err_ink": "#FCA5A5",
            }
        return {
            "bg": "#FFFFFF",
            "ink": "#1F2937",
            "panel": "rgba(255,255,255,.94)",
            "panel_ink": "#1F2937",
            "panel_border": "rgba(15,23,42,.12)",
            "err_ink": "#B91C1C",
        }

    def _basemap_max_zoom(self, name, style_url=""):
        """The offline vector basemap supports overzoom to 22."""
        return 22

    def _basemap_style(self, name, offline_url=""):
        """A MapLibre style URL for the chosen offline basemap (light or color)."""
        chosen = str(name or "light").strip().lower()
        base = str(offline_url or "").strip().rstrip("/") or "http://127.0.0.1:3033"
        style_name = "suzhou_offline" if chosen in ("color", "彩色") else "suzhou_offline_carto"
        return f"{base}/style/{style_name}"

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

    def _page(self, features: list, bounds: list, pitch: float, cfg, colors: dict, badge: str) -> str:
        payload = json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False)
        # Local first: core serves these at /vendor (routes/vendor.py), so an
        # air-gapped install never needs the public mirror list. The CDN entries
        # stay because an artifact downloaded to disk has no core to ask.
        deck_sources = [
            "https://unpkg.com/deck.gl@9.0.35/dist.min.js",
            "https://cdn.jsdelivr.net/npm/deck.gl@9.0.35/dist.min.js",
            "https://cdn.jsdmirror.com/npm/deck.gl@9.0.35/dist.min.js",
            "https://jsd.onmicrosoft.cn/npm/deck.gl@9.0.35/dist.min.js",
            "https://lib.baomitu.com/deck.gl/9.0.35/dist.min.js",
        ]
        style = self._basemap_style(
            getattr(getattr(cfg, "basemap", None), "value", None),
            getattr(getattr(cfg, "offline_map_url", None), "value", None),
        )
        max_zoom = self._basemap_max_zoom(getattr(getattr(cfg, "basemap", None), "value", None))
        template = r"""
        <!DOCTYPE html>
                <html><head><meta charset="utf-8"><title>Map preview (deck.gl)</title>
                <style>
                html,body{margin:0;height:100%;overflow:hidden;background:__BG__}
                body{font:13px/1.4 -apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;color:__INK__}
                #deck{position:absolute;inset:0}
                .legend{position:absolute;left:12px;top:12px;background:__PANEL__;color:__PANEL_INK__;border:1px solid __PANEL_BORDER__;box-shadow:0 1px 3px rgba(15,23,42,.12);padding:8px 10px;border-radius:6px;font-size:12px;max-width:260px;display:none;z-index:2}
                .legend strong{display:block;margin-bottom:4px;font-weight:600}
                .legend span{display:inline-flex;align-items:center;gap:6px;margin:2px 10px 2px 0}
                .legend i{display:inline-block;width:10px;height:10px;border-radius:2px;box-shadow:inset 0 0 0 1px rgba(15,23,42,.18)}
                .badge{position:absolute;left:12px;bottom:12px;background:__PANEL__;color:__PANEL_INK__;border:1px solid __PANEL_BORDER__;box-shadow:0 1px 3px rgba(15,23,42,.12);padding:6px 10px;border-radius:6px;font-size:12px;pointer-events:none;z-index:2}
                .err{position:absolute;inset:0;display:none;place-content:center;padding:24px;color:__ERR_INK__;text-align:center;background:__BG__;white-space:pre-wrap;z-index:3}
                .pinned{position:absolute;right:12px;top:12px;background:__PANEL__;color:__PANEL_INK__;border:1px solid __PANEL_BORDER__;box-shadow:0 1px 3px rgba(15,23,42,.12);padding:8px 10px;border-radius:6px;font-size:12px;max-width:280px;white-space:pre-wrap;display:none;z-index:2}
                </style></head><body>
                <div id="deck"></div>
                <div id="legend" class="legend"></div>
                <div id="pinned" class="pinned"></div>
                <div class="badge">__BADGE__</div>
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
                var DATA=__DATA__, BOUNDS=__BOUNDS__, PITCH=__PITCH__;
                var FILL='__FILL__', STROKE='__STROKE__', OPACITY=__OPACITY__, PR=__POINT_RADIUS__, LW=__LINE_WIDTH__;

                function fail(m){var e=document.getElementById('err');e.style.display='grid';e.textContent=m;}
                function rgba(h,a){var n=parseInt(String(h).slice(1),16);return [(n>>16)&255,(n>>8)&255,n&255,Math.round(a*255)];}
                function loadScript(list,i,done){
          // Race the mirrors; chaining them one by one costs a full connection timeout each.
          // A mirror that is blocked may still answer with an HTML error page, which fires onload
          // on a half-built global, so success is "the layer constructor exists", not "onload ran".
          var settled=false, pending=list.length;
          if(!pending){done(false);return;}
          function ready(){ return !!(window.deck && window.deck.GeoJsonLayer); }
          function settle(ok){ if(settled) return; settled=true; done(ok); }
          function one(ok){
            if(settled) return;
            if(ok && ready()){ settle(true); }
            else if(--pending<=0){ settle(ready()); }
          }
          list.forEach(function(src){
            var s=document.createElement('script');s.src=src;s.async=true;
            s.onload=function(){one(true);};s.onerror=function(){one(false);};
            document.head.appendChild(s);
          });
          setTimeout(function(){ settle(ready()); },15000);
                }
                // The copy core serves answers instantly and is the only source an air-gapped
                // install has, so the local candidates are tried one by one first; the mirrors
                // are raced only when none of them answers.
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
            if(i>=s.locals.length){ loadScript(s.remotes,0,done); return; }
            loadScript([s.locals[i]],0,function(ok){ if(ok){ done(true); } else { next(i+1); } });
          })(0);
                }
                function addStyle(href){
          var l=document.createElement('link');l.rel='stylesheet';l.href=href;
          document.head.appendChild(l);
          return l;
                }
                function addStyles(list){
          var s=split(list);
          (function next(i){
            if(i>=s.locals.length){ s.remotes.forEach(addStyle); return; }
            addStyle(s.locals[i]).onerror=function(){ next(i+1); };
          })(0);
                }
                function tooltipText(info){
          var p=info&&info.object&&info.object.properties; if(!p) return '';
          var out=[]; for(var k in p){ if(String(k).indexOf('__')===0) continue; out.push(k+': '+p[k]); }
          return out.join('\n');
                }
                function tooltipFor(info){
          var text=tooltipText(info);
          return text ? {text:text, style:{backgroundColor:'rgba(17,24,39,.92)',color:'#F9FAFB',padding:'8px 10px',borderRadius:'6px',fontSize:'12px',whiteSpace:'pre-wrap',maxWidth:'320px'}} : null;
                }
                function showPinned(info){
          var el=document.getElementById('pinned');
          var text=tooltipText(info);
          if(!text){ el.style.display='none'; el.textContent=''; return; }
          el.textContent=text;
          el.style.display='block';
                }
                function makeLayer(){
          return new deck.GeoJsonLayer({
            id:'shapes', data:DATA, filled:true, stroked:true, pickable:true,
            getFillColor:function(f){ return rgba((f.properties&&f.properties.__color)||FILL, OPACITY); },
            getLineColor:function(f){ return rgba((f.properties&&f.properties.__color)||STROKE, 1); },
            getPointRadius:function(f){ return PR*((f.properties&&f.properties.__weight)||1); },
            pointRadiusUnits:'pixels', pointRadiusMinPixels:PR,
            getLineWidth:function(f){ return LW*((f.properties&&f.properties.__weight)||1); },
            lineWidthUnits:'pixels', lineWidthMinPixels:LW,
            getTooltip:tooltipFor
          });
                }
                function showLegend(){
          var lg=document.getElementById('legend');
          lg.innerHTML=__LEGEND__;
          if(lg.innerHTML){ lg.style.display='block'; }
                }
                function startView(){
          var el=document.getElementById('deck');
          var vs={longitude:(BOUNDS[0][0]+BOUNDS[1][0])/2,latitude:(BOUNDS[0][1]+BOUNDS[1][1])/2,zoom:1,pitch:PITCH,bearing:0};
          try{
            if(deck.WebMercatorViewport){
              var fit=new deck.WebMercatorViewport({width:el.clientWidth||window.innerWidth,height:el.clientHeight||window.innerHeight})
                .fitBounds(BOUNDS,{padding:48});
              vs={longitude:fit.longitude,latitude:fit.latitude,zoom:fit.zoom,pitch:PITCH,bearing:0};
            }
          }catch(e){}
          return vs;
                }
                function initDeck(){
          try{
            window.__deck=new deck.Deck({container:'deck',controller:true,initialViewState:startView(),layers:[makeLayer()],views:[new deck.MapView({repeat:true})],getTooltip:tooltipFor,onClick:showPinned});
            showLegend();
          }catch(err){ fail('deck.gl 运行出错: '+err.message); }
                }
                function loadStyle(style, done){
          if(!style || typeof style !== 'string'){ done(style||null); return; }
          fetch(style,{mode:'cors'}).then(function(r){
            if(!r.ok) throw new Error('HTTP '+r.status);
            return r.json();
          }).then(function(obj){
            // Offline services often bake localhost into the style JSON; rewrite it to the
            // host the browser actually reached so remote clients load tiles and fonts too.
            try{
              var u=new URL(style);
              if(u.hostname){
                var text=JSON.stringify(obj).replace(/http:\/\/(localhost|127\.0\.0\.1)(?=:)/g, u.protocol+'//'+u.hostname);
                obj=JSON.parse(text);
              }
              // No icon-image layers means the sprite is never used; dropping it avoids a
              // cross-origin fetch that older offline nginx setups serve without CORS headers.
              if(obj && obj.sprite && Array.isArray(obj.layers) && !obj.layers.some(function(l){ return JSON.stringify(l||{}).indexOf('icon-image')>=0; })){
                delete obj.sprite;
              }
            }catch(e){}
            done(obj);
          }).catch(function(err){
            console.warn('底图样式加载失败: '+style+' '+err.message);
            var b=document.querySelector('.badge');
            if(b){ b.textContent=b.textContent+' · 底图未加载'; }
            done(null);
          });
                }
                function initMap(styleObj){
          try{
            var vs=startView();
            var map=new maplibregl.Map({container:'deck',style:styleObj,center:[vs.longitude,vs.latitude],zoom:vs.zoom,pitch:vs.pitch,bearing:0,maxZoom:__MAXZOOM__,maxPitch:85,attributionControl:{compact:true}});
            var fellBack=false;
            // A blocked vector style (the style.json host is unreachable) would leave a blank page;
            // deck can draw the shapes on its own, so drop the basemap instead of the map.
            map.on('error',function(e){
              if(fellBack||map.loaded()) return;
              fellBack=true;
              // Out of the error callback: MapLibre does not like being torn down while it is
              // still reporting.
              setTimeout(function(){ try{ map.remove(); }catch(err){} initDeck(); },0);
            });
            map.on('load',function(){
              if(fellBack) return;
              try{
                var overlay=new deck.MapboxOverlay({interleaved:false,layers:[makeLayer()],getTooltip:tooltipFor,onClick:showPinned});
                window.__deck=overlay;
                map.addControl(overlay);
                map.fitBounds(BOUNDS,{padding:48,pitch:PITCH,duration:0});
                showLegend();
              }catch(err){ fail('deck.gl 叠加到底图失败: '+err.message); }
            });
          }catch(err){ fail('MapLibre 初始化失败: '+err.message); }
                }
                loadLib(DECK_SRC,function(){return !!(window.deck&&window.deck.GeoJsonLayer);},function(ok){
          if(!ok||!window.deck){ fail('无法加载 deck.gl：本机 /vendor 与 npm 镜像（unpkg / jsDelivr / jsdmirror）都没取到。断网环境请确认 flowfile_core 的 /vendor 可访问；桌面端受 CSP 限制时请改用地图预览-Python。'); return; }
          if(!STYLE){ initDeck(); return; }
          loadStyle(STYLE,function(styleObj){
            if(!styleObj){ initDeck(); return; }
            addStyles(ML_CSS);
            loadLib(ML_JS,function(){return !!window.maplibregl;},function(okMap){
              if(!okMap||!window.maplibregl||!deck.MapboxOverlay){ initDeck(); return; }
              initMap(styleObj);
            });
          });
                });
                })();</script>
                </body></html>
        """
        page = template
        for token, value in (
            ("__SOURCES__", json.dumps(deck_sources)),
            ("__STYLE__", json.dumps(style)),
            ("__MAXZOOM__", str(max_zoom)),
            ("__DATA__", payload.replace("</", "<\\/")),
            ("__BOUNDS__", json.dumps(bounds)),
            ("__PITCH__", str(pitch)),
            ("__FILL__", str(cfg.fill_color.value or "#3D9BF2")),
            ("__STROKE__", str(cfg.stroke_color.value or "#1B4F9C")),
            ("__OPACITY__", str(float(cfg.opacity.value or 0.85))),
            ("__POINT_RADIUS__", str(float(cfg.point_radius.value or 2.5))),
            ("__LINE_WIDTH__", str(float(cfg.line_width.value or 2.0))),
            ("__BADGE__", html.escape(badge)),
            ("__LEGEND__", json.dumps(self._legend_html(self.settings_schema.map))),
            ("__BG__", colors["bg"]),
            ("__INK__", colors["ink"]),
            ("__PANEL__", colors["panel"]),
            ("__PANEL_INK__", colors["panel_ink"]),
            ("__PANEL_BORDER__", colors["panel_border"]),
            ("__ERR_INK__", colors["err_ink"]),
        ):
            page = page.replace(token, value)
        return page

    def _message_page(self, title: str, message: str, colors: dict) -> str:
        template = r"""<!DOCTYPE html>
        <html><head><meta charset="utf-8"><title>Map preview (deck.gl)</title>
        <style>html,body{margin:0;height:100%;background:__BG__;color:__INK__;font:13px/1.5 -apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}
        .box{display:grid;place-content:center;height:100%;padding:24px;text-align:center}.t{font-size:15px;font-weight:600;margin-bottom:6px}</style>
        </head><body><div class="box"><div><div class="t">__TITLE__</div><div>__MESSAGE__</div></div></div></body></html>"""
        return (
            template.replace("__TITLE__", html.escape(title))
            .replace("__MESSAGE__", html.escape(message))
            .replace("__BG__", colors["bg"])
            .replace("__INK__", colors["ink"])
        )
