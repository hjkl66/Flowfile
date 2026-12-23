# 空间计算算子（custom_nodes/spatial）

本目录是「空间计算」算子族的**源码镜像**。它们是 Flowfile 用户自定义节点
（`node_designer` SDK），不是内建节点，因此不需要改动 core/frontend 的节点注册表。

> ⚠️ **本目录没有被挂载进容器**（`GET /custom-node-mounts` 返回 `[]`），
> 容器实际扫描的是 `/app/user_data/user_defined_nodes/`（本机 `./flowfile_data/user_defined_nodes/`）。
> 改这里的文件**不会生效**，必须按下面「安装到当前 Flowfile」复制过去。
> 两边目前保持**逐字节一致**，改动后请同步，否则会重新漂移。

## 当前算子（17 个）

全部 **零数据库依赖**：只吃文件/端口进来的表，只输出表。

| 文件 | 节点名（palette item） | 中文名 | 说明 |
|---|---|---|---|
| `snap_to_layer.py` | `snap_to_layer` | 吸附到图层 | **通用**：点 → 参考图层（第二端口）最近要素，输出吸附坐标、地面距离、沿线比例 |
| `linear_reference.py` | `linear_reference` | 沿线里程 | **通用**：比例 + 段长 + 起点里程 → 里程（纯表计算，不连库） |
| `track_segments.py` | `track_segments` | 轨迹分段 | **通用**：相邻点连成短线段 + 用时/距离/速度，按速度阈值剔除跳点；路段流量必备（点太稀时只数点位会大面积漏计） |
| `tracks_to_line.py` | `tracks_to_line` | 轨迹→线 | **通用**：按轨迹 ID 分组、按时间排序，连成 LINESTRING |
| `line_densify.py` | `densify_to_points` | 线加密取点 | **通用**：每隔 N 米沿线取点，输出每点一行 |
| `time_bucket.py` | `time_bucket` | 时间分箱 | **通用**：时间列 → 固定窗口起点（1/5/10/15/30 分、1/3/6/12 时、1 天），5 分钟流量第一步 |
| `map_preview_deckgl.py` | `map_preview_deckgl` | 地图预览DeckGL | **核心**：WebGL 交互地图，支持分档着色、底图、产物发布 |
| `map_time_link.py` | `map_time_link` | 时空联动地图 | **演示用**：上半地图 + 下半 24 小时柱状，点柱子切小时、点门架看它的一天 |
| `coordinate_system_conversion.py` | `coordinate_system_conversion` | 坐标系转换 | WGS84 / GCJ-02 / BD-09 互转 |
| `create_points.py` | `create_points` | 生成点位 | 经纬度列转几何点 |
| `spatial_join.py` | `spatial_join` | 空间连接 | 点落入哪个面 / 带距离的邻近匹配 |
| `buffer.py` | `buffer` | 缓冲区 | 按距离向外扩张几何 |
| `measure.py` | `measure` | 空间测量 | 真实地面面积与长度 |
| `distance.py` | `distance` | 距离计算 | 两点间地面距离 |
| `map_area.py` | `map_area` | 地图选范围 | 在地图上交互选范围 |
| `speed_evolution.py` | `speed_evolution` | 速度演变 | **核心**：上地图下时间柱联动，按速度着色回放路况 |
| `spatial_read.py` | `spatial_read` | 读取空间数据 | 从文件读取空间数据 |

### 按几何拆，不按业务拆

每个算子只做一件空间上的事，输入输出都是普通的表：

```
读空间数据 ─┐
            ├─► 空间连接（点在面内 / 距离匹配）─► group_by ─► 结果
坐标→点  ───┘

轨迹点 ─► 吸附到图层 ─► 时间分箱 ─► group_by(段 × 窗口) ─► 流量
```

### 已删除：两个连库的业务算子

`spatial_snap`（经纬度→五要素）与 `road_forward_geocode`（五要素→经纬度）已于
2026-12-13 删除。它们把 `sz_rm` 库的 `fn_snap_points` / `fn_road_forward_geocode`
函数名、14 个固定输出字段和 ddms 文本语法写死在代码里，换一个库或换一套字段就不能用了。

它们做的事现在由标准算子分开承担：

| 原来的能力 | 现在怎么做 |
|---|---|
| 吸附到最近路段 | `吸附到图层`（参考图层走第二端口） |
| 带回路段属性 | 同一节点的 `carry_columns`（选哪几列） |
| 沿线里程 | `沿线里程` |
| 五要素文本 | 图层里本来就有（`dim_100ld_dir.name` = 沈海高速1203公里200米段），`carry_columns` 带上即可 |

> 旧的 3 个流程（`14_事故纠偏`、`15_流量_门架纠偏`、`16_流量数据_空间处理`）仍引用
> `spatial_snap`，打开时会显示为缺失节点；它们属于 `sz_rm` 业务演示，迁到
> `吸附到图层` 后即可正常。`22_道路正解析_闭环验证` 引用的 `road_forward_geocode` 同理。

### 参考图层的字段要求

`吸附到图层` 的参考图层从**第二端口**进来（shp / geojson / 任何带几何的表），不读数据库。
要得到什么结果，图层就得带什么字段：

| 想要 | 图层至少要有 |
|---|---|
| 吸附坐标、距离 | 几何 + 要素 ID |
| 沿线里程（配「沿线里程」） | 几何 + ID + 段长（或起止里程） |
| 能区分上下行 | 几何（分方向的双线）或方向字段 |

> ⚠️ 只有一条中心线时，双向道路的上下行会被混在一起，流量会翻倍。

### 真实数据跑通的配方（点位矫正示例数据 · 58 点）

`flowfile_data/workspaces/2/geom/` 下有一份可打开的流程
`百米段流量_通用算子版.yaml`（7 个节点，全部通用算子）：

```
读 Excel(轨迹纠偏-58点)
  → 轨迹→线(序号 排序，轨迹 ID 留空 = 整表一条轨迹)
  → 线加密取点(25 米)
  → 吸附到图层(参考图层=百米段 GeoJSON，半径 120m，可信 60m)
  → 过滤(snap_layer_id 非空) → group_by(段) 统计车次
```

实测：58 点 → 327 采样点 → **76 段 / 8.96 km（全部上行）**，与示例说明「跨度约 8 km」吻合。
**只用原始 58 点直接吸附只有 17 段 / 2.00 km**——加密这一步带来 4.5 倍覆盖。

#### 两条真实数据的坑

**① 参考图层的主键必须唯一。**
`dim_100ld_dir.u_id` 只有 26 个不同值（是「路段」，不是「百米段」），拿它当 key 会让
join 爆炸（327 个点变成 965 段）。用 `objectid`（12,143 行唯一）或 `u_id||'-'||idx`。

**② 双向道路要做「方向多数表决」。**
一辆车只走一个方向，但 GPS 噪声（本例 9m 中位、p99 66m）会让少数点吸到对向车道
（实测 8/84 段）。修法**不需要写代码**，是两个标准节点：

```
吸附结果 ⋈ 段维表(带 cx)
  → group_by(轨迹, cx) 计数 → 取每个轨迹计数最大的 cx → 过滤掉其余
```

表决后 84 段 → 76 段，全部为 `上行`。**不要把这个规则写进算子**，它是数据集相关的
后处理。

### 新链路：轨迹 → 纠偏/附着 → 5 分钟路段流量

`flowfile_data/workspaces/2/geom/轨迹到5分钟路段流量.yaml`（7 个节点，全通用算子），
已注册在流程列表里（名字：**轨迹到5分钟路段流量**）：

```
读 CSV(轨迹事件_示例.csv：事件时间 + 经纬度)
  ─┬─ 读空间数据(100ld_dir.geojson，参考图层走第二端口)
   ▼
吸附到图层(半径 120m，可信 60m，带出 name/cx/len_m/dldm)   ← 纠偏 + 附着一次完成
  → 过滤(snap_layer_id 非空)
  → 时间分箱(5 分钟)
  → group_by(段 × 窗口：count(序号))
  → 导出 outputs/路网分析/路段流量_5分钟.csv
```

实测 58 个抓拍点 → **17 行（段 × 5 分钟）**，全部上行：

```
seg_id  bucket_start         路段名                 方向   len_m  流量_5分钟
4620    2026-12-13T21:20:00  沈海高速1211公里200米段  上行   117.9  4
4540    2026-12-13T21:00:00  沈海高速1203公里100米段  上行   118.1  4
4612    2026-12-13T21:10:00  沈海高速1210公里400米段  上行   117.8  15
```

「纠偏」和「附着」在这里是**同一次操作**：吸附给出纠正后的坐标与命中的段 ID，
`carry_columns` 顺手把路段字段挂到每个点上，下游不必再 join。

要按车次去重而不是按抓拍数，把 `group_by` 里 `序号` 的 `count` 换成对车牌列的
`n_unique` 即可——分组节点自带这个聚合，不需要新算子。

### 从数据库导出参考图层

百米段图层可以直接从 `sz_rm` 库导出成 GeoJSON（12,143 段，4 MB）：

```sql
COPY (
  SELECT json_build_object('type','FeatureCollection','features', json_agg(json_build_object(
    'type','Feature','geometry', ST_AsGeoJSON(geom)::json,
    'properties', json_build_object(
      'seg_id', objectid, 'u_id', u_id, 'idx', idx, 'dldm', dldm,
      'cx', cx, 'name', name, 'len_m', round(ST_Length(geom_m)::numeric, 1))
  )))
  FROM sz_rm.dim_100ld_dir WHERE geom IS NOT NULL
) TO '/tmp/100ld_dir.geojson';
```

导出的 GeoJSON 用「读空间数据」节点接进流程即可，**核心不再需要连数据库**。

它们都声明 `node_category = "Spatial"`，前端把该分组作为与「聚合」平级的顶层分组显示
（`BUILTIN_GROUPS` 里的 `spatial` 项，纯展示层，不影响执行与保存格式）。

### 内网 / 断网部署（地图节点）

三个地图节点（`map_area`、`map_time_link`、`map_preview_deckgl`）用到的 deck.gl 与
MapLibre **不从公网 CDN 取**：产物 HTML 只引用 core 的 `/vendor/`（
`flowfile_core/flowfile_core/routes/vendor.py`，随 wheel 一起打包），
本地取不到才回落到 CDN 镜像。

- 页面是沙箱 `srcdoc`（opaque origin，`location.origin` 是 `"null"`），所以本地目录由
  `document.baseURI` 推出 —— 那是父页面的 URL，带 basePath 也对。
- 桌面端（Tauri）的 `baseURI` 是 `tauri.localhost`，取不到 core，会试
  `http://127.0.0.1:63578/vendor/`；core 不在默认端口时退回 CDN。
- **底图瓦片仍然联网**。内网请在节点的「自定义瓦片」里填自己的瓦片模板，例如
  `https://tiles.internal/{z}/{x}/{y}.png`；不填就沿用高德 / CARTO / OSM。

## 已归档（6 个）

2026-12-09 精简：3 个空壳（经纬度→五要素、五要素→经纬度、感知域补全）+
3 个重叠/闲置（SVG 地图、数据附着、点位纠偏）已移到
**`custom_nodes/archive/spatial/`**，代码与图标都保留，恢复方法见该目录的 `README.md`。

归档原则：**功能完整但没人用的可以留，看起来能用其实什么都不做的必须下架** ——
空壳节点在演示里点开、跑成功、结果全空，比没有更伤。

## 安装到当前 Flowfile

节点文件必须出现在 Flowfile 的用户自定义节点目录里才会被扫描到：

* 本地 / 桌面：`~/.flowfile/user_defined_nodes/`
* Docker：容器内 `/app/user_data/user_defined_nodes/`（本机即 `./flowfile_data/user_defined_nodes/`）

```bash
# 本地（桌面 / poetry 运行）
python custom_nodes/install.py

# Docker：目录属主是 root，宿主机写不进去，必须走 docker cp
docker cp custom_nodes/spatial/. flowfile-flowfile-core-1:/app/user_data/user_defined_nodes/ && \
docker exec flowfile-flowfile-core-1 sh -c 'curl -s -X POST -H "Authorization: Bearer $TOKEN" \
  http://127.0.0.1:63578/user_defined_components/rescan'
```

复制完成后在 **设置 → 扩展 → 自定义节点** 点一次 *重新扫描*（或调用
`POST /user_defined_components/rescan`），调色板即出现分组。

## 开发约定

* 只允许 `from flowfile import node_designer as nd` 这一条 flowfile 导入
  （沙箱的 meta-path finder 会拦截 `import flowfile_core`）。
* `process(*inputs)` 里读到的是懒帧；设置值通过 `self.settings_schema.<section>.<field>.value`。
* 需要数据库凭据的节点用 `nd.SecretSelector`（示例见 `spatial_snap.py`），
  不要硬编码；解密结果 `decrypt_secret()` 返回 `SecretStr`，要 `.get_secret_value()`。
* 每个节点提供 `example_inputs` / `example_settings`，才能在 Node Designer 的 Test
  页签里做 dry-run。
* 未实现的逻辑**不要**提交：`TODO` + 原样透传会造出「能跑但不出结果」的空壳。

