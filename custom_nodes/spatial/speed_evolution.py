"""One road network per time bucket: click a bar and the map shows that slice.

Linked views (the half-hour bars and the map) live in a single self-contained
page on purpose: Flowfile nodes pass data, not "the user clicked bar 17", so two
separate nodes cannot drive each other.

Compared with ``map_time_link`` this one is built for **speed**, not flow:

* buckets are configurable (30 min → 48 a day, or 60 min → 24), not fixed at 24;
* a bucket without data stays grey instead of being painted as "slow";
* colour runs the other way — high speed is green, low speed is red.
"""

import html
import json

import polars as pl
from flowfile import node_designer as nd


class SpeedEvolutionSettings(nd.NodeSettings):
    data: nd.Section = nd.Section(
        title="数据（长表：一个路段 × 一个时间桶一行）",
        description=(
            "接一张长表：每行是「某个路段在某半小时的平均速度」。本节点按路段把一天的时间桶收成一组，"
            "几何只存一份、不按桶复制，所以产物很小。路段可以是线/面（几何列），也可以是点（经纬度列）。"
        ),
        key_column=nd.ColumnSelector(label="路段列（link 段 / 段名等）", data_types=["String", "Numeric"]),
        hour_column=nd.ColumnSelector(label="时间桶列（0 起；半小时粒度 0–47）", data_types=[nd.Types.Numeric]),
        value_column=nd.ColumnSelector(label="速度列（km/h）", data_types=[nd.Types.Numeric]),
        bucket_minutes=nd.SingleSelect(
            label="时间粒度",
            options=[
                ("5", "5 分钟（一天 288 个桶，跟推送频率一致）"),
                ("15", "15 分钟（一天 96 个桶）"),
                ("30", "30 分钟（一天 48 个桶）"),
                ("60", "1 小时（一天 24 个桶）"),
            ],
            default="30",
        ),
        geometry_column=nd.ColumnSelector(label="几何列（GeoJSON 或 WKT，优先）", data_types=["String"]),
        lon_column=nd.ColumnSelector(label="经度列（无几何列时用）", data_types=[nd.Types.Numeric]),
        lat_column=nd.ColumnSelector(label="纬度列（无几何列时用）", data_types=[nd.Types.Numeric]),
        label_columns=nd.ColumnSelector(label="悬停显示的其他列", multiple=True),
    )

    style: nd.Section = nd.Section(
        title="样式",
        description=(
            "纯矢量渲染，不依赖任何在线底图，断网也能打开。颜色按**绝对速度**分三档（km/h）："
            "高于「畅通下限」为绿，低于「缓行下限」为红，中间为黄。没有数据的桶显示为灰色。"
        ),
        theme=nd.SingleSelect(
            label="主题",
            options=[("light", "浅色（白底）"), ("dark", "深色")],
            default="light",
        ),
        size=nd.NumericInput(label="线宽 / 点半径（像素）", default=3.0, min_value=0.5),
        mid_min=nd.NumericInput(label="缓行下限（km/h，低于它算拥堵）", default=20.0, min_value=0.0),
        high_min=nd.NumericInput(label="畅通下限（km/h，高于它算畅通）", default=40.0, min_value=0.0),
        missing_style=nd.SingleSelect(
            label="无数据路段",
            options=[
                ("green", "绿色（当畅通，把路网画满）"),
                ("grey", "灰色（区分有/无数据）"),
                ("hide", "不画（只看有数据的段）"),
            ],
            default="green",
        ),
        zero_is_missing=nd.ToggleSwitch(
            label="速度 0 当无数据（绿色）",
            default=True,
            description="百度推送里 speed=0 通常是没有该时段的读数，而不是真停了；关掉则 0 按拥堵上色。",
        ),
    )

    artifact: nd.Section = nd.Section(
        title="产物",
        description="运行后从本节点的「产物」页签打开这张图。",
        artifact_name=nd.TextInput(label="图名称", default="速度演变"),
    )


class SpeedEvolution(nd.CustomNodeBase):
    node_name: str = "Speed Evolution"
    node_category: str = "Spatial"
    node_icon: str = "speed_evolution__icon.png"
    title: str = "速度演变"
    intro: str = (
        "上半是地图、下半是时间柱状图（半小时可 48 根），两者联动：点一根柱子，"
        "地图就切到那个时段，看整个路网的速度分布；点地图上的一段路，柱子就换成这一段自己的一天。"
        "颜色按速度跑：越快越绿，越慢越红，没数据的时段是灰色。"
    )
    author: str = "flowfile-local"
    version: str = "1.0.0"
    tags: list[str] = ["geospatial", "map", "time", "speed", "congestion", "linked"]
    environment: str = "kernel"
    # A kernel baseline ships polars; declaring it lets the drawer match a kernel
    # for the user instead of leaving them to pick one blind.
    dependencies: list[str] = ["polars"]
    number_of_inputs: int = 1
    number_of_outputs: int = 1
    example_inputs: list[dict[str, list]] = [
        {
            "seg": ["S001", "S001", "S002", "S002"],
            "bucket": [14, 15, 14, 15],
            "speed": [52.0, 18.0, 47.5, 33.0],
            "geometry": [
                "LINESTRING (120.62 31.31, 120.63 31.32)",
                "LINESTRING (120.62 31.31, 120.63 31.32)",
                "LINESTRING (120.66 31.30, 120.67 31.31)",
                "LINESTRING (120.66 31.30, 120.67 31.31)",
            ],
        },
    ]
    example_settings: dict[str, dict] = {
        "data": {
            "key_column": "seg",
            "hour_column": "bucket",
            "value_column": "speed",
            "bucket_minutes": "30",
            "geometry_column": "geometry",
            "lon_column": "",
            "lat_column": "",
            "label_columns": [],
        },
        "style": {"theme": "light", "size": 3, "mid_min": 20, "high_min": 40},
        "artifact": {"artifact_name": "速度演变"},
    }
    settings_schema: SpeedEvolutionSettings = SpeedEvolutionSettings()

    # --- settings ---------------------------------------------------------

    def _column(self, component, fallback: str = "") -> str:
        value = getattr(self.settings_schema.data, component).value
        return (str(value).strip() if value is not None else "") or fallback

    def _theme_colors(self, theme: str) -> dict:
        if str(theme).lower() == "dark":
            return {"bg": "#0F172A", "ink": "#E5E7EB", "panel": "rgba(17,24,39,.9)",
                    "panel_ink": "#E5E7EB", "panel_border": "rgba(255,255,255,.14)",
                    "bar": "#3B82F6", "bar_dim": "rgba(148,163,184,.45)", "grid": "rgba(255,255,255,.12)"}
        return {"bg": "#FFFFFF", "ink": "#1F2937", "panel": "rgba(255,255,255,.96)",
                "panel_ink": "#1F2937", "panel_border": "rgba(15,23,42,.12)",
                "bar": "#2E8FE6", "bar_dim": "rgba(148,163,184,.45)", "grid": "rgba(15,23,42,.08)"}

    # --- data -------------------------------------------------------------

    def _collect(self, df: pl.DataFrame) -> tuple[list, list, int, str]:
        """Fold the long table into one entry per segment, each holding one value per bucket.

        Buckets hold the **mean** speed of the rows that land in them, and an empty
        bucket stays ``None`` so the map can draw it grey: a speed of 0 exists, and
        colouring "no data" as "stopped" would lie about the network.
        """
        key_col = self._column("key_column")
        hour_col = self._column("hour_column")
        value_col = self._column("value_column")
        lon_col = self._column("lon_column")
        lat_col = self._column("lat_column")
        geometry_col = self._column("geometry_column")
        # The key column is already the label fallback; keeping it here would alias
        # the group-by key and Polars refuses the duplicate.
        labels = [
            c
            for c in (self.settings_schema.data.label_columns.value or [])
            if c in df.columns and c != key_col
        ]

        needed = [key_col, hour_col, value_col]
        needed += [geometry_col] if geometry_col else [lon_col, lat_col]
        missing = [name for name in needed if name not in df.columns]
        if missing:
            raise ValueError(f"输入里缺少列：{', '.join(missing)}。当前列：{', '.join(df.columns)}。")

        # A module-level constant is a NameError in the kernel: only the class is
        # executed there, so the bucket count stays local.
        minutes = str(getattr(self.settings_schema.data, "bucket_minutes").value or "30")
        try:
            bucket_minutes = int(minutes)
        except ValueError:
            bucket_minutes = 30
        buckets = max(1, 1440 // bucket_minutes)
        # One shape per key: the long table repeats it once per bucket, and parsing
        # 12k coordinate strings 48 times over is the slowest thing in this node.
        shapes = self._shapes(df, key_col, geometry_col, lon_col, lat_col)
        # Every shape gets a slot up front, so a segment with no traffic that day is
        # still drawn (grey) instead of punching a hole in the network.
        points: dict[str, dict] = {
            key: {"key": key, "geom": shape, "sum": {}, "cnt": {}}
            for key, shape in shapes.items()
            if shape is not None
        }
        city: list = [None] * buckets
        city_n = [0] * buckets
        rows = 0
        zero_is_missing = bool(getattr(self.settings_schema.style, "zero_is_missing").value)
        for key, hour, value in df.select([key_col, hour_col, value_col]).iter_rows():
            if key is None or hour is None or value is None:
                continue
            index = int(hour)
            if not 0 <= index < buckets:
                continue
            slot = points.get(str(key))
            if slot is None:
                continue
            amount = float(value)
            # speed 0 is "no reading" in the push feed, not a stopped road: dropping
            # it leaves the bucket empty, so the segment keeps the no-data colour.
            if zero_is_missing and amount <= 0:
                continue
            # Sparse per segment: a whole-city network has 12k segments but only a
            # few hundred carry data, and a dense 288-slot array each made a 22 MB
            # artifact out of nothing.
            slot["sum"][index] = slot["sum"].get(index, 0.0) + amount
            slot["cnt"][index] = slot["cnt"].get(index, 0) + 1
            city[index] = amount if city[index] is None else city[index] + amount
            city_n[index] += 1
            rows += 1

        for slot in points.values():
            slot["h"] = {
                str(idx): round(total / slot["cnt"][idx], 2) for idx, total in slot["sum"].items()
            }
            slot.pop("sum", None)
            slot.pop("cnt", None)
        city = [None if count == 0 else round(total / count, 2) for total, count in zip(city, city_n)]

        # Label text per point, so a hover reads without a lookup back into the frame.
        if labels:
            first = df.group_by(key_col).agg([pl.col(c).drop_nulls().first().alias(c) for c in labels])
            by_key = {str(row[key_col]): row for row in first.iter_rows(named=True)}
            for key, slot in points.items():
                row = by_key.get(key)
                if row:
                    slot["label"] = " · ".join(str(row[c]) for c in labels if row.get(c) is not None)
        # Busiest-looking first is meaningless for speed; keep a stable order with
        # the emptiest segments last so the map legend still reads sensibly.
        ordered = sorted(points.values(), key=lambda p: -sum(p["h"].values()))
        for slot in ordered:
            slot.setdefault("label", slot["key"])
        return ordered, [None if v is None else round(v, 3) for v in city], rows, key_col, buckets

    def _shapes(self, df: pl.DataFrame, key_col: str, geometry_col: str, lon_col: str, lat_col: str) -> dict:
        """One GeoJSON geometry per key, parsed once instead of once per hour."""
        columns = [key_col] + ([geometry_col] if geometry_col else [lon_col, lat_col])
        shapes: dict = {}
        unique = df.select(columns).unique(subset=[key_col], keep="first")
        for row in unique.iter_rows(named=True):
            key = row.get(key_col)
            if key is None:
                continue
            if geometry_col:
                shapes[str(key)] = self._geometry(row.get(geometry_col))
                continue
            lon, lat = row.get(lon_col), row.get(lat_col)
            shapes[str(key)] = (
                None if lon is None or lat is None else {"type": "Point", "coordinates": [float(lon), float(lat)]}
            )
        return shapes

    @staticmethod
    def _coords(text: str) -> list:
        """``106.1 38.4, 106.2 38.5`` -> ``[[106.1, 38.4], [106.2, 38.5]]``."""
        out = []
        for chunk in text.replace("(", " ").replace(")", " ").split(","):
            parts = chunk.split()
            if len(parts) >= 2:
                try:
                    out.append([float(parts[0]), float(parts[1])])
                except ValueError:
                    continue
        return out

    def _geometry(self, raw) -> dict | None:
        """A GeoJSON geometry from a JSON object, GeoJSON text or WKT text."""
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, (bytes, bytearray)):
            try:
                raw = raw.decode("utf-8")
            except UnicodeDecodeError:
                return None
        if not isinstance(raw, str):
            return None
        text = raw.strip()
        if not text:
            return None
        if text.startswith("{"):
            try:
                return json.loads(text)
            except ValueError:
                return None
        if "(" not in text:
            return None
        head = text.split("(", 1)[0].strip().upper()
        body = text.split("(", 1)[1].rsplit(")", 1)[0]
        if head == "POINT":
            coords = self._coords(body)
            return {"type": "Point", "coordinates": coords[0]} if coords else None
        if head == "LINESTRING":
            coords = self._coords(body)
            return {"type": "LineString", "coordinates": coords} if len(coords) >= 2 else None
        if head.startswith("MULTILINESTRING"):
            parts = [self._coords(part) for part in body.split("),(")]
            parts = [part for part in parts if len(part) >= 2]
            return {"type": "MultiLineString", "coordinates": parts} if parts else None
        return None

    def _bounds(self, points: list) -> list:
        """[[west, south], [east, north]] from every feature's coordinates."""
        lons: list = []
        lats: list = []

        def walk(node) -> None:
            if isinstance(node, list) and len(node) >= 2 and isinstance(node[0], (int, float)):
                lons.append(float(node[0]))
                lats.append(float(node[1]))
                return
            if isinstance(node, list):
                for item in node:
                    walk(item)

        for slot in points:
            walk((slot.get("geom") or {}).get("coordinates"))
        if not lons:
            return [[-1.0, -1.0], [1.0, 1.0]]
        west, east, south, north = min(lons), max(lons), min(lats), max(lats)
        if east - west < 1e-6:
            west, east = west - 0.01, east + 0.01
        if north - south < 1e-6:
            south, north = south - 0.01, north + 0.01
        return [[west, south], [east, north]]

    # --- page -------------------------------------------------------------

    def _page(self, points: list, city: list, bounds: list, colors: dict, size: float, badge: str, buckets: int) -> str:
        # Compact keys and integer hours: a 12k-segment network is mostly payload,
        # and every byte here is parsed by the browser before the first frame.
        payload = json.dumps(
            [
                {
                    "k": slot["key"],
                    "l": slot.get("label") or slot["key"],
                    "h": slot["h"],
                    "g": slot["geom"],
                }
                for slot in points
            ],
            ensure_ascii=False,
        )
        template = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>速度演变</title>
<style>
html,body{margin:0;height:100%;overflow:hidden;background:__BG__}
body{font:13px/1.4 -apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;
  color:__INK__;display:flex;flex-direction:column}
#mapWrap{position:relative;flex:1;min-height:0}
#deck{position:absolute;inset:0}
#chart{height:120px;flex:none;border-top:1px solid __PANEL_BORDER__;padding:6px 14px 3px;
  box-sizing:border-box;display:flex;flex-direction:column;gap:4px}
.row{display:flex;align-items:center;gap:10px}
.title{font-weight:600;font-size:12.5px}
.hint{font-size:11.5px;opacity:.66}
.spacer{flex:1}
button{font:inherit;font-size:12px;padding:3px 10px;border-radius:5px;cursor:pointer;
  border:1px solid __PANEL_BORDER__;background:transparent;color:inherit}
button:hover{background:__GRID__}
/* Bars shrink with the bucket count: 288 five-minute columns only fit if both
   the bar and the gap between bars get out of the way. */
.bars{flex:1;display:flex;align-items:flex-end;justify-content:center;gap:5px;min-height:0;
  padding-bottom:13px}
.bar{flex:1 1 0;max-width:18px;min-width:0;display:flex;flex-direction:column;
  justify-content:flex-end;height:100%;cursor:pointer;position:relative}
.bar i{display:block;width:100%;background:__BAR__;border-radius:2px 2px 0 0;min-height:1px;
  transition:height .18s,background .18s}
.bar.on i{background:__BAR_ON__}
.bar:hover i{filter:brightness(1.08)}
.bar b{position:absolute;bottom:-13px;left:0;right:0;text-align:center;font-weight:400;
  font-size:10px;opacity:.55;white-space:nowrap}
.badge{position:absolute;left:12px;top:12px;background:__PANEL__;color:__PANEL_INK__;
  border:1px solid __PANEL_BORDER__;border-radius:6px;padding:6px 10px;font-size:12px;
  box-shadow:0 1px 3px rgba(15,23,42,.12);pointer-events:none;max-width:70%}
.err{position:absolute;inset:0;display:none;place-content:center;padding:24px;text-align:center;
  background:__BG__;color:#B91C1C;white-space:pre-wrap}
.tip{position:absolute;display:none;background:rgba(17,24,39,.92);color:#F9FAFB;border-radius:6px;
  padding:7px 10px;font-size:12px;line-height:1.5;white-space:pre-wrap;max-width:220px;
  pointer-events:none;z-index:3}
</style></head><body>
<div id="mapWrap">
  <div id="deck"></div>
  <div class="badge" id="badge">__BADGE__</div>
  <div class="tip" id="tip"></div>
  <div class="err" id="err"></div>
</div>
<div id="chart">
  <div class="row">
    <span class="title" id="head">全市平均速度</span>
    <span class="hint" id="sub">点柱子看那个时段；点地图上的路段看它自己的一天</span>
    <span class="spacer"></span>
    <button id="reset" type="button">全部</button>
  </div>
  <div class="bars" id="bars"></div>
</div>
<script>(function(){
var DATA=__DATA__, CITY=__CITY__, BOUNDS=__BOUNDS__, PR=__POINT_RADIUS__, BUCKETS=__BUCKETS__;
var hour=null, focus=null, expanded=null;

// One entry per drawn path; a MultiLineString becomes several entries sharing the
// same object, so the whole network stays a single layer.
var LINES=[], PTS=[];
DATA.forEach(function(d){
  var g=d.g; if(!g) return;
  if(g.type==='LineString'){ LINES.push({d:d, path:g.coordinates}); }
  else if(g.type==='MultiLineString'){ (g.coordinates||[]).forEach(function(c){ LINES.push({d:d, path:c}); }); }
  else if(g.type==='Point'){ PTS.push({d:d, pos:g.coordinates}); }
});

function fail(m){var e=document.getElementById('err');e.style.display='grid';e.textContent=m;}
function sum(a){var s=0;for(var i=0;i<a.length;i++){if(a[i]!==null&&a[i]!==undefined)s+=a[i];}return s;}
function mean(a){
  var s=0,n=0;for(var k in a){var v=a[k];if(v!==null&&v!==undefined){s+=v;n++;}}
  return n?s/n:null;
}

// Absolute thresholds instead of percentiles: at 03:00 the busiest road is busy
// for that hour but nowhere near a rush hour, and a share-based scale painted it
// red anyway. 低 / 中 / 高 are the two numbers below, in vehicles per hour.
var MID=__MID__, HIGH=__HIGH__, STEP=__BUCKET_MINUTES__, MISSING=__MISSING__;
// Bucket index -> clock time, so a 30-minute bucket reads 07:30 not "bucket 15".
function timeLabel(i){var m=i*STEP,hh=Math.floor(m/60)%24,mm=m%60;return (hh<10?'0':'')+hh+':'+(mm<10?'0':'')+mm;}

function valueOf(d){
  // The "all buckets" view is the day's mean speed, not a sum nobody can read.
  if(hour===null) return mean(d.h);
  var v=d.h[hour];
  return (v===undefined||v===null) ? null : v;
}
function maxValue(){
  var m=0;
  for(var i=0;i<DATA.length;i++){ var v=valueOf(DATA[i]); if(v!==null&&v!==undefined&&v>m) m=v; }
  return m||1;
}
function barsData(){
  if(focus){
    var arr=new Array(BUCKETS).fill(null);
    for(var i=0;i<DATA.length;i++) if(DATA[i].k===focus){
      for(var k in DATA[i].h) arr[+k]=DATA[i].h[k];
      return arr;
    }
  }
  return CITY;
}

function bandColor(v){
  // A segment with no reading this bucket is painted by the 「无数据路段」 choice:
  // green keeps the network readable as a whole, grey stays honest about coverage.
  if(v===null||v===undefined) return MISSING==='green' ? [34,160,90] : [160,168,180];
  if(v>=HIGH) return [34,160,90];                   // 畅通：绿
  if(v>=MID)  return [242,176,74];                  // 缓行：黄
  var t=MID>0?Math.max(0,Math.min(1,v/MID)):0;      // 拥堵：越慢越深红
  return [Math.round(176+53*t),Math.round(20+52*t),Math.round(30+47*t)];
}
function hidden(d){ return MISSING==='hide' && valueOf(d)===null; }
function colorOf(p, alpha){
  var c=bandColor(valueOf(p));
  var a=alpha*(focus&&focus!==p.k?0.45:1);
  return [c[0],c[1],c[2],Math.round(a*255)];
}
// --- canvas map -------------------------------------------------------
// Plain canvas 2D: deck.gl re-created its layers here without repainting them (a
// bar click left the network black), and this page must work offline inside the
// app's sandboxed iframe — no CDN, no WebGL.
var cv=null, ctx=null, view=null, drag=null, dragMoved=false, hoverAt=0;

function fitView(){
  var el=document.getElementById('deck');
  var w=el.clientWidth||900, h=el.clientHeight||520;
  var w0=BOUNDS[0][0], s0=BOUNDS[0][1], e0=BOUNDS[1][0], n0=BOUNDS[1][1];
  var pad=34;
  var k=Math.min((w-pad*2)/Math.max(1e-9,e0-w0),(h-pad*2)/Math.max(1e-9,n0-s0));
  view={w:w,h:h,k:k,tx:w/2-((w0+e0)/2)*k,ty:h/2+((s0+n0)/2)*k,dpr:window.devicePixelRatio||1};
}

function resize(){
  var el=document.getElementById('deck');
  var dpr=window.devicePixelRatio||1;
  var w=el.clientWidth||900, h=el.clientHeight||520;
  cv.width=Math.round(w*dpr); cv.height=Math.round(h*dpr);
  if(!view) fitView();
  view.w=w; view.h=h; view.dpr=dpr;
}

function px(lon,lat){ return [lon*view.k+view.tx, view.ty-lat*view.k]; }

function draw(){
  if(!ctx||!view) return;
  ctx.setTransform(view.dpr,0,0,view.dpr,0,0);
  ctx.clearRect(0,0,view.w,view.h);
  ctx.lineCap='round'; ctx.lineJoin='round';
  // Quantise the colour: one stroke() per bucket instead of one per segment.
  var groups={}, i, j, t, p, pt, g, gg;
  for(i=0;i<LINES.length;i++){
    if(hidden(LINES[i].d)) continue;
    var c=colorOf(LINES[i].d,1);
    var key=(c[0]>>3)+'_'+(c[1]>>3)+'_'+(c[2]>>3)+'_'+c[3];
    g=groups[key]||(groups[key]={c:c,paths:[]});
    g.paths.push(LINES[i].path);
  }
  ctx.lineWidth=PR;
  for(var k2 in groups){
    gg=groups[k2];
    ctx.strokeStyle='rgba('+gg.c[0]+','+gg.c[1]+','+gg.c[2]+','+(gg.c[3]/255)+')';
    ctx.beginPath();
    for(j=0;j<gg.paths.length;j++){
      p=gg.paths[j];
      for(t=0;t<p.length;t++){
        pt=px(p[t][0],p[t][1]);
        if(t===0) ctx.moveTo(pt[0],pt[1]); else ctx.lineTo(pt[0],pt[1]);
      }
    }
    ctx.stroke();
  }
  for(i=0;i<PTS.length;i++){
    if(hidden(PTS[i].d)) continue;
    var dd=PTS[i].d, cc=colorOf(dd,1), vv=valueOf(dd);
    var r=(vv===null||vv===undefined)?PR*1.4:PR*1.4+PR*2.2*Math.sqrt(vv/maxValue());
    pt=px(PTS[i].pos[0],PTS[i].pos[1]);
    ctx.beginPath(); ctx.arc(pt[0],pt[1],r,0,6.2832);
    ctx.fillStyle='rgba('+cc[0]+','+cc[1]+','+cc[2]+','+(cc[3]/255)+')'; ctx.fill();
  }
  // Trace the picked object on top so a thin segment stays findable.
  if(focus){
    for(i=0;i<LINES.length;i++){
      if(LINES[i].d.k!==focus) continue;
      p=LINES[i].path;
      ctx.beginPath();
      for(t=0;t<p.length;t++){
        pt=px(p[t][0],p[t][1]);
        if(t===0) ctx.moveTo(pt[0],pt[1]); else ctx.lineTo(pt[0],pt[1]);
      }
      ctx.strokeStyle='rgba(17,24,39,.95)'; ctx.lineWidth=PR*2.6; ctx.stroke();
    }
  }
}

function pick(mx,my){
  var best=null, bestD=400, i, t, p, pt, d;
  for(i=0;i<LINES.length;i++){
    p=LINES[i].path;
    for(t=0;t<p.length;t++){
      pt=px(p[t][0],p[t][1]);
      d=(pt[0]-mx)*(pt[0]-mx)+(pt[1]-my)*(pt[1]-my);
      if(d<bestD){ bestD=d; best=LINES[i].d; }
    }
  }
  for(i=0;i<PTS.length;i++){
    pt=px(PTS[i].pos[0],PTS[i].pos[1]);
    d=(pt[0]-mx)*(pt[0]-mx)+(pt[1]-my)*(pt[1]-my);
    if(d<bestD){ bestD=d; best=PTS[i].d; }
  }
  return best;
}

function showTip(d, mx, my){
  var tip=document.getElementById('tip');
  if(!d){ tip.style.display='none'; return; }
  var lines=[d.l||d.k];
  if(hour!==null) lines.push(timeLabel(hour)+'：'+fmt(d.h[hour]));
  lines.push('全天平均：'+fmt(mean(d.h)));
  tip.textContent=lines.join('\n');
  tip.style.display='block';
  tip.style.left=Math.max(6,Math.min(mx+14, view.w-190))+'px';
  tip.style.top=Math.max(6,my-12)+'px';
}

function onMove(e){
  if(drag){
    var dx=e.offsetX-drag.x, dy=e.offsetY-drag.y;
    if(Math.abs(dx)>2||Math.abs(dy)>2) dragMoved=true;
    view.tx+=dx; view.ty+=dy; drag.x=e.offsetX; drag.y=e.offsetY;
    showTip(null); draw(); return;
  }
  var now=Date.now();
  if(now-hoverAt<70) return;
  hoverAt=now;
  showTip(pick(e.offsetX,e.offsetY), e.offsetX, e.offsetY);
}
function onDown(e){ drag={x:e.offsetX,y:e.offsetY}; dragMoved=false; cv.style.cursor='grabbing'; }
function onUp(){ drag=null; if(cv) cv.style.cursor='crosshair'; }
function onWheel(e){
  e.preventDefault();
  var f=e.deltaY<0?1.15:1/1.15, mx=e.offsetX, my=e.offsetY;
  view.tx=mx-(mx-view.tx)*f; view.ty=my-(my-view.ty)*f; view.k*=f;
  showTip(null); draw();
}

function create(){
  var el=document.getElementById('deck');
  cv=document.createElement('canvas');
  cv.style.cssText='position:absolute;left:0;top:0;width:100%;height:100%;cursor:crosshair';
  el.appendChild(cv);
  ctx=cv.getContext('2d');
  fitView(); resize();
  cv.addEventListener('mousemove',onMove);
  cv.addEventListener('mouseleave',function(){ showTip(null); });
  cv.addEventListener('mousedown',onDown);
  window.addEventListener('mouseup',onUp);
  cv.addEventListener('wheel',onWheel,{passive:false});
  cv.addEventListener('click',function(e){
    if(dragMoved){ dragMoved=false; return; }
    var d=pick(e.offsetX,e.offsetY); if(d) setFocus(d.k);
  });
  window.__points=DATA; window.__view=view;
}
function fmt(v){
  if(v===null||v===undefined) return '—';
  return (Math.round(v*10)/10)+' km/h';
}
function setHour(h){ hour=(hour===h?null:h); render(); }
function setFocus(k){ focus=(focus===k?null:k); render(); }
function labelOf(key){
  for(var i=0;i<DATA.length;i++) if(DATA[i].k===key) return DATA[i].l||key;
  return key;
}
function reset(){ hour=null; focus=null; render(); }

function renderBars(){
  var host=document.getElementById('bars');
  if(!expanded){ expanded=[]; }
  var series=barsData(), top=0;
  for(var i=0;i<series.length;i++) if(series[i]>top) top=series[i];
  top=top||1;
  if(expanded.length!==series.length){ expanded=[]; }
  // Keep roughly a dozen labels whatever the bucket count, and squeeze the gap
  // so 288 five-minute bars still read as a series instead of a grey block.
  var labelStep = Math.max(1, Math.round(series.length/12));
  host.style.gap = series.length>96 ? '1px' : (series.length>48 ? '2px' : '5px');
  for(var h=0;h<series.length;h++){
    var bar=expanded[h];
    if(!bar){
      bar=document.createElement('div'); bar.className='bar';
      bar.innerHTML='<i></i><b></b>';
      (function(idx,node){
        node.addEventListener('click',function(){ setHour(idx); });
      })(h,bar);
      host.appendChild(bar);
      expanded[h]=bar;
    }
    var sv=series[h];
    var pct=(sv===null||sv===undefined)?2:Math.max(1,Math.round(sv/top*100));
    bar.firstChild.style.height=pct+'%';
    bar.firstChild.style.opacity=(sv===null||sv===undefined)?0.35:1;
    bar.style.maxWidth = series.length>96 ? '4px' : (series.length>48 ? '10px' : '18px');
    bar.lastChild.textContent=(h%labelStep===0)?timeLabel(h):'';
    bar.title=timeLabel(h)+' · '+fmt(sv);
    bar.className='bar'+(hour===h?' on':'');
  }
  document.getElementById('deck').style.setProperty('--h',hour===null?'-1':hour);
  document.getElementById('head').textContent = focus
    ? labelOf(focus)+' 的一天'
    : '全市平均速度';
  document.getElementById('sub').textContent = focus
    ? '再点一次柱子回到全市；点地图空白处取消选中'
    : (hour===null?'点柱子看那个时段；点地图上的路段看它自己的一天':timeLabel(hour)+'：地图上是这一时段的平均速度');
}

var BADGE=__BADGE_TEXT__;
function renderBadge(){
  var state = hour===null ? '全天平均' : timeLabel(hour);
  document.getElementById('badge').textContent =
    BADGE + ' · ' + state + ' ｜ 畅通≥' + HIGH + ' 缓行≥' + MID + '（km/h）';
}

function render(){
  renderBars(); renderBadge();
  draw();
}

document.getElementById('reset').addEventListener('click',reset);
window.addEventListener('resize',function(){ if(!cv) return; resize(); fitView(); draw(); });
document.addEventListener('keydown',function(e){ if(e.key==='Escape') reset(); });

try{ create(); render(); }catch(err){ fail('地图初始化失败：'+err.message); }
})();</script>
</body></html>"""
        page = template
        style = self.settings_schema.style
        mid = float(style.mid_min.value if style.mid_min.value is not None else 20.0)
        high = float(style.high_min.value if style.high_min.value is not None else 40.0)
        minutes = str(getattr(self.settings_schema.data, "bucket_minutes").value or "30")
        try:
            step = int(minutes)
        except ValueError:
            step = 30
        for token, value in (
            ("__DATA__", payload.replace("</", "<\\/")),
            ("__CITY__", json.dumps(city)),
            ("__BOUNDS__", json.dumps(bounds)),
            ("__POINT_RADIUS__", str(size)),
            ("__MID__", str(mid)),
            ("__HIGH__", str(high)),
            ("__BUCKET_MINUTES__", str(step)),
            ("__MISSING__", json.dumps(str(getattr(style, "missing_style").value or "green"))),
            ("__BUCKETS__", str(buckets)),
            ("__BADGE_TEXT__", json.dumps(badge, ensure_ascii=False)),
            ("__BADGE__", html.escape(badge)),
            ("__BAR__", colors["bar"]),
            # A selected bar must not read as "high flow": red belongs to the map's
            # top band, so the pick is marked in ink instead.
            ("__BAR_ON__", "#0F172A"),
            ("__GRID__", colors["grid"]),
            ("__BG__", colors["bg"]),
            ("__INK__", colors["ink"]),
            ("__PANEL__", colors["panel"]),
            ("__PANEL_INK__", colors["panel_ink"]),
            ("__PANEL_BORDER__", colors["panel_border"]),
        ):
            page = page.replace(token, value)
        return page

    def _message_page(self, title: str, message: str, colors: dict) -> str:
        template = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>速度演变</title>
<style>html,body{margin:0;height:100%;background:__BG__;color:__INK__;
font:13px/1.5 -apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}
.box{display:grid;place-content:center;height:100%;padding:24px;text-align:center}
.t{font-size:15px;font-weight:600;margin-bottom:6px}</style></head>
<body><div class="box"><div><div class="t">__TITLE__</div><div>__MESSAGE__</div></div></div></body></html>"""
        return (
            template.replace("__TITLE__", html.escape(title))
            .replace("__MESSAGE__", html.escape(message))
            .replace("__BG__", colors["bg"])
            .replace("__INK__", colors["ink"])
        )

    # --- run --------------------------------------------------------------

    def process(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        lf = inputs[0]
        style = self.settings_schema.style
        colors = self._theme_colors(style.theme.value or "light")
        size = float(style.size.value or 3.0)
        mid = float(style.mid_min.value if style.mid_min.value is not None else 20.0)
        high = float(style.high_min.value if style.high_min.value is not None else 40.0)
        # Speed thresholds run the other way round: the "smooth" floor must sit
        # above the "slow" floor, or every segment lands in one colour.
        if high <= mid:
            raise ValueError(f"「畅通下限」({high:g}) 必须大于「缓行下限」({mid:g})。")
        artifact_name = (self.settings_schema.artifact.artifact_name.value or "速度演变").strip()

        df = lf.collect()
        if df.height == 0:
            document = self._message_page("没有数据", "输入没有数据行。", colors)
            badge = "没有数据"
        else:
            try:
                points, city, rows, key_col, buckets = self._collect(df)
            except ValueError as exc:
                document = self._message_page("数据不完整", str(exc), colors)
                badge = "数据不完整"
            else:
                if not points:
                    document = self._message_page(
                        "没有可绘制的点",
                        "时间桶列的值超出范围，或经纬度/几何为空。",
                        colors,
                    )
                    badge = "没有可绘制的点"
                else:
                    filled = sum(1 for value in city if value is not None)
                    badge = f"{len(points)} 个{key_col} · {rows:,} 条时段记录 · {filled} 个时段有数据"
                    document = self._page(points, city, self._bounds(points), colors, size, badge, buckets)

        # The previous artifact may outlive a renamed node; publishing an existing
        # name is refused, so drop it first.
        try:
            flowfile_ctx.delete_artifact(artifact_name)  # noqa: F821
        except Exception:
            pass
        flowfile_ctx.publish_artifact(artifact_name, document, preview=True)  # noqa: F821
        flowfile_ctx.log_info(f"Published speed-evolution map '{artifact_name}' ({len(document)} bytes)")  # noqa: F821
        return lf

    def predict_output_schema(self, *inputs: pl.LazyFrame) -> pl.LazyFrame:
        return inputs[0]
