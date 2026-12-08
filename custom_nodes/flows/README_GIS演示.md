# GIS ETL 演示流程说明

八个可直接运行的流程，覆盖「读取空间数据源 → 空间算子处理 → 输出到数据库」。
全部已在本地实测通过，结果写回 PostGIS 的 `demo` schema。

数据源：`tgis_nx` 库（连接名 **T-GIS 事故示例 (PostGIS)**，容器 `tgis-db:5432`）。

| 表 | 行数 | 几何 |
|---|---|---|
| `demo.accidents` | 100,177 | 点（WGS84，另有 lon/lat 数值列） |
| `nx_lhy_h5.ry_xzqh` | 338（区县 22） | 面（MultiPolygon 4326 + UTM 32648） |
| `nx_lhy_h5.ry_road` | 6,120 | 线（LineString 4326 `geom84` / 32648 `geom`） |
| `nx_lhy_h5.ry_reference` | 18,978 | 点（POI，4326 `geom84`） |

> 统一用 **WGS84（4326）** 的几何列做运算。UTM 列（`geom`）会报投影错误。

---

## 01 空间数据读取与上图 —— 读空间源 + 出图（约 5 秒）

```
database_reader(区县面) ──→ map_preview_deckgl(区县边界)
database_reader(事故点) ──→ create_points ──→ map_preview_deckgl(事故点分布)
```

**讲点**：Flowfile 直接读 PostGIS 的 geometry 列（WKB hex），无需先导出 GeoJSON；
两个并行的分支说明节点之间可以任意组合。

**要看**：运行后点画布上的产物徽标 → 区县边界图、事故点散点图。

---

## 02 点面空间连接：事故落区县 —— 核心 ETL（约 10 秒）

```
database_reader(区县面) ─┐
                         ├→ spatial_join(inside) ─→ group_by ─→ database_writer
database_reader(事故) ──→ create_points ─┘
```

**讲点**：这是 GIS ETL 的主干——点落在哪个面里。
`spatial_join` 是 **2 进 2 出**：上面是 `matched`（落进来的），下面是 `unmatched`。

**结果**（实测）：

| 区县 | 事故数 |
|---|---|
| 兴庆区 | 14,039 |
| 灵武市 | 11,335 |
| 贺兰县 | 9,286 |
| 金凤区 | 8,411 |

合计 99,896 / 100,177 —— **281 条没有匹配上**（落在区县边界外），
正好演示 `unmatched` 输出为什么存在。

📋 写入 `demo.accident_by_county`

---

## 03 缓冲区分析：道路周边事故（约 10 秒）

```
database_reader(兴庆区道路) ──→ buffer(100m) ─┐
                                              ├→ spatial_join(inside) ─→ group_by ─→ writer
database_reader(事故) ──→ create_points ──────┘
```

**讲点**：`buffer` 按**真实地面距离**扩展（100 米在海南和黑龙江都是 100 米），
所以缓冲后的面可以拿来当「范围条件」做空间连接。

**结果**（实测，事故最多的道路）：

| 道路 | 事故数 |
|---|---|
| 清和南街 | 1,014 |
| 解放东路辅路 | 979 |
| 长城东路辅路 | 872 |
| 中山北街辅路 | 858 |

📋 写入 `demo.road_accident_count`

> 说明：一条事故可能落在多条道路的缓冲区内（路口重叠），所以合计会大于事故总数。
> 演示时可以顺势讲「空间连接是一对多的」。
> 为了提高响应速度，这里只取兴庆区（640104）的 772 条道路。
> 想看全量把 `xzqh = '640104'` 去掉即可，代价是几分钟。

---

## 04 邻近分析：POI 周边事故 —— 距离匹配（约 5 秒）

```
database_reader(POI 点) ─┐
                         ├→ spatial_join(use_distance=200m) ─→ group_by ─→ writer
database_reader(事故 8000) ──→ create_points ─┘
```

**讲点**：`spatial_join` 切到「匹配距离内」就不用规则（inside/contains），
改成按距离找邻居——200 米内的 POI。

**结果**（实测）：

| POI 类型 | 邻近事故数 |
|---|---|
| 1 | 6,490 |
| 4 | 228 |
| 2 | 4 |

📋 写入 `demo.poi_nearby_accident`

> 只取 8000 条事故是为演示速度；全量会明显变慢（距离匹配要逐对投影）。

---

## 05 面积度量：区县面积排行（约 5 秒）

```
database_reader(区县面) ──→ measure(面积+中心点) ──→ sort(面积降序) ──→ database_writer
```

**讲点**：`measure` 用**球面**公式算面积，直接得到真实平方公里，
不需要自己投影到 UTM。

**结果**（实测，最大的几个）：

| 区县 | 面积 km² |
|---|---|
| 盐池县 | 6,550.3 |
| 沙坡头区 | 5,366.2 |
| 海原县 | 4,995.2 |

📋 写入 `demo.county_area`

---

## 06 地图框选：范围内事故 —— 交互式范围（约 10 秒）

```
database_reader(事故) ──→ create_points ─┐
                                         ├→ spatial_join(inside) ─→ database_writer
map_area(地图选范围) ─────────────────────┘
```

**讲点**：范围不是写死在 SQL 里的，而是**在地图上框/点出来的**。
`map_area` 输出一张范围面表，接进 `spatial_join` 的第二个输入即可。

**演示操作**：
1. 点 `地图选范围` 节点 → 表单里「数据」段 → 蓝色按钮「在地图上选范围」
2. 弹出地图 → 点选想要的区县（可多选）→ 完成 → 应用
3. 重新运行，范围立刻变化

> 流程已预选 **兴庆区 + 金凤区**，开箱即得 22,450 条事故，
> 演示时再改成别的区县展示「改条件 → 重算」。
> 底图用高德（本机 Carto/OSM 不可达）。

📋 写入 `demo.accident_in_area`

---

## 07 坐标系转换：WGS84 → GCJ-02（约 4 秒）

```
database_reader(事故点) ─┬→ create_points ──→ map_preview_deckgl(转换前 WGS84)
                         └→ coordinate_system_conversion ──→ create_points
                                                             ├→ map_preview_deckgl(转换后 GCJ-02)
                                                             └→ database_writer
```

**讲点**：同一批点，只多一个算子，坐标就整体平移约 **400 米**。
高德/腾讯/百度底图是 GCJ-02（火星坐标），WGS84 数据不转换直接压上去，
整层要素会系统性偏移——这是国内 GIS 项目最常翻车的地方。

**怎么看差异**：两张图都是高德底图、都画 2867 个点。默认视野是全区，
看不出差别；**滚轮放大到街道级**再左右对照，右边（转换后）的点才落在路口上。

**演示操作**：
1. 双击两张地图产物，并排放大到兴庆区某个路口
2. 讲「不转换 → 偏 400 米 → 落到建筑/水系里」
3. 切到表 `demo.accident_gcj02`，展示转换后的 lon/lat

> `坐标系转换` 算子支持 WGS84 / GCJ-02 / BD-09 任意两两互转，就地覆盖经纬度两列。
> 需要 EPSG 投影坐标（如 UTM 32648、荷兰 RD）转经纬度，用 `生成点位` 的
> 「其他坐标系 / EPSG」开关，那条路径走 DuckDB 空间扩展。

📋 写入 `demo.accident_gcj02`（2867 行）

---

## 08 结果入湖：写入目录表（约 4 秒）

```
database_reader(各区县事故数) ──→ catalog_writer(accident_by_county)
database_reader(道路 TOP15)   ──→ catalog_writer(road_hotspot)
database_reader(区县面积)     ──→ catalog_writer(county_area_rank)
```

**讲点**：同一份结果既落 PostGIS（入仓），也发布成目录表（入湖）。
目录表是 Delta 格式，自带版本与行数统计，**图表、API、SQL 查询都直接读它**，
不需要再连数据库。

写入位置：`通用 › GIS 演示`（`namespace_full_name` 填的就是这个）。

---

## 可视化演示（资源 › 可视化）

流程 08 跑完后，`通用 › GIS 演示` 下多了 3 张数据表，已按它们做好 4 张图和 1 个看板：

| 类型 | 名称 | 数据源 |
|---|---|---|
| 柱状 | 各区县事故数排行 | `accident_by_county` |
| 横向条形 | 事故高发道路 TOP15 | `road_hotspot` |
| 柱状 | 区县面积排行 | `county_area_rank` |
| 环形 | 区县事故占比 | `accident_by_county` |
| 看板 | **事故分析总览** | 上面 4 张图拼成 |

**演示路径**：资源 › 可视化 → 「仪表盘」页签 → 事故分析总览 → 右上角 **Present**（全屏演示模式）。
点「图表」页签可以进任意一张图的编辑器，现场改字段/换图型，讲「自助分析」。

> 图表有三个入口都能建：目录表旁边的「新建图表」、可视化页签的「新建图表」、
> 以及图表编辑器里的 AI 输入框（「各区县事故数做成柱状图」这种自然语言）。
> 演示时留一张现场用 AI 生成，效果好过全部预制。

---

## 运行前检查

```bash
# 1) 服务在跑
cd /home/hjkl/Project/Flowfile && docker compose up -d --wait

# 2) 两个服务网络互通（容器重建后可能需要重做）
docker network connect flowfile-network tgis-db

# 3) 内核 geo-demo 会在第一次用到时自动启动（01/06 需要）
```

## 打开流程

设计器 → 「打开」→ 数据目录 → `flows/gis_demo/` 下的 `01_空间数据读取与上图.yaml` ~ `07_坐标系转换_WGS84转GCJ02.yaml`
（仓库备份在 `custom_nodes/flows/`；同时已登记到目录 `通用 › GIS 演示`，
也可以直接在「目录浏览」里双击打开）。

## 讲一条主线就够

如果时间紧，**只讲 02**：它把「读空间源 → 空间算子 → 聚合 → 写库」四件事讲全了，
01 作开场（可视化）、06 作结尾（交互式范围）最自然。

---

## 地图预览自检结果（已逐个渲染确认）

| 流程 | 预览节点 | 渲染结果 |
|---|---|---|
| 01 | 区县边界 | **22 个面**，宁夏全境区县边界正常显示 |
| 01 | 事故点分布 | **50,000 点**（超过 5 万自动抽稀），红色散点覆盖全区 |
| 06 | 框选地图 | **287 个面** + 已选 2 项（640104 兴庆区 16 面、640106 金凤区 7 面） |
| 07 | 转换前 / 转换后 | **各 2867 个点**，高德底图；两图首点相距 381 m（经）/ 62 m（纬） |

均无 `#err` 报错、canvas 正常创建。

**过程中修掉一个会直接影响演示的 bug**：
`map_preview_deckgl` 读 PostGIS 几何列时，值是以 **hex 文本**（`0101000020E6100000…`）
到达的，而它只对字符串尝试 WKT 解析，于是 22 个面全部被判为「无法解析」，地图空白。
已补上 hex-WKB 分支（与 `map_preview` 的 SVG 版保持一致），修复后 547 字节的空地图
变为 739 KB 的正常地图。

> 提醒：02/03/04/05 走的是「表 → 写库」路径，本身没有地图预览节点。
> 若想每步都有图，在末尾接一个 `地图预览DeckGL` 即可（需要内核 `geo-demo`）。
