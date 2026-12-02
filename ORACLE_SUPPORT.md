# Oracle 数据源支持（二开分支说明）

分支：`feature/oracle-source`（基于汉化版改动，工作区未提交）

目标：把 Oracle 作为可用的数据库方言接入「连接 → 数据库」与「读取数据库 / 写入数据库」节点，
为后续 **Oracle 读 → 转换 → 写 PostgreSQL** 的流程做准备。

## 改了什么

| 文件 | 改动 |
| --- | --- |
| `shared/db_dialects/oracle.py` | 新增 `OracleDialect`：端口 1521、`oracle+oracledb` 驱动、服务名转换、`ROWNUM` 行数限制、读走 SQLAlchemy（跳过 connectorx） |
| `shared/db_dialects/__init__.py` | 注册 `oracle` 到内置方言表 |
| `shared/sql_utils.py` | `get_sqlalchemy_uri` 改为调用方言自己的转换，使 Oracle 能把库名改写成 `service_name` |
| `flowfile_frontend/src/renderer/app/api/dbDialects.ts` | 后端不可达时的兜底方言列表加入 Oracle |
| `flowfile_core/Dockerfile`、`flowfile_worker/Dockerfile` | 镜像里 `pip install oracledb==26.1.0`（不动 `poetry.lock`，避免锁文件漂移） |
| `shared/tests/db_dialects/test_oracle.py` | Oracle 专项测试（服务名改写、限制语句等） |

前端下拉框本身是后端驱动的（`GET /db_dialects`），所以 UI 无需改动，选到 Oracle 会自动把端口填成 1521。

## 怎么用

1. 连接 → 数据库 → 「添加连接」
2. 数据库类型选 **Oracle**
3. 填写：
   - Host：Oracle 主机
   - Port：1521（默认）
   - **Database：填服务名**（Service Name），例如 `ORCLPDB1`、`XEPDB1`、`XE`
   - Username / Password：Oracle 账号
4. 保存后，在设计器里用「读取数据库」节点，选这个连接，选表或写 SQL 读取。

连接对话框底部还有 **测试连接** 按钮（`POST /db_connections/test`）：不保存也能先验证参数；
编辑已有连接时密码留空会复用已存的密码，失败会直接把数据库返回的原因显示出来
（例如 `ORA-01017: invalid username/password; logon denied`）。

生成的连接串形态：

```
oracle://user:pass@host:1521/ORCLPDB1
   ↓ 内部转换为
oracle+oracledb://user:pass@host:1521/?service_name=ORCLPDB1
```

> 如果你要用 **SID** 而不是服务名：在「连接 URL」里直接写带参数的完整串
> （例如 `oracle://u:p@host:1521/SID` 会被当成服务名，带 `?` 的串则原样透传），
> 或告诉我，我再加一个「服务名 / SID」切换项。

## Oracle → PostgreSQL 流程

1. 「读取数据库」节点 → 连接选 Oracle，选表名或写 `SELECT ... FROM ...`
2. 中间加需要的转换节点
3. 「写入数据库」节点 → 连接选 PostgreSQL，填目标表与写入模式（追加 / 覆盖 / 不存在则报错）
4. 运行流程

注意事项：
- Oracle 的标识符默认大写（`EMP`、`DEPT`），写 SQL 时不用加引号即可；加了双引号就必须大小写完全一致。
- Oracle 的 `DATE` 含时分秒；读到 Polars 后是 `Datetime`，写入 PG 时目标列建议用 `timestamp`。
- 数值精度：`NUMBER(p,0)` 读为整数，`NUMBER(p,s)` 读为小数；超大精度建议在写入 PG 前显式转换。
- `CLOB` / `BLOB` 已关闭 LOB 句柄（`fetch_lobs=False`），分别读为文本 / 二进制。

## 已实测（真实 Oracle 11g）

用 https://10.168.150.61:1521/ORCL 实测通过：

| 步骤 | 结果 |
| --- | --- |
| TCP 10.168.150.61:1521 | 通（~74ms） |
| 创建连接 `oracle_ah_trff`（AH_TRFF_APP） | 成功 |
| 列出 schema | 返回全部 100+ 用户 |
| 列出 `AH_TRFF_APP` 的表 | 24 张（`frm_tms_road`、`frm_tms_road_detail`…） |
| 读取 `select * from AH_TRFF_APP.frm_tms_road where rownum <= 5` | 5 行 × 23 列，中文正常 |
| 第二个连接 `oracle_tms_frm`（nx_roadmanager）→ `TMS_FRM` | 6 张表，正常 |

### 关键发现：服务器是 11g，必须走 thick 模式

`select banner from v$version` → **Oracle Database 11g Enterprise Edition 11.2.0.1.0**。
python-oracledb 的 **thin 模式只支持 12.1 以上**，连 11g 会直接报
`DPY-3010: connections to this database server version are not supported`。

解决办法（已做进代码和镜像）：

1. 安装 **Oracle Instant Client 19.27（basic 版）** 到 `/opt/oracle/instantclient_19_27`
   （19c 客户端向下兼容 11.2.0.4+；basiclite 缺 `libnnz19.so`，必须用 basic）。
2. 装 `libaio`，并把 `/usr/lib/x86_64-linux-gnu/libaio.so.1` 指向 `libaio.so.1t64`。
3. 客户端 `.so` 软链到 `/usr/local/lib` 再 `ldconfig`，这样**不需要 LD_LIBRARY_PATH**。
4. `shared/db_dialects/oracle.py` 首次建立连接时自动探测 `/opt/oracle/instantclient*`
   （或环境变量 `FLOWFILE_ORACLE_CLIENT_LIB_DIR`）并调用 `init_oracle_client()` 切到 thick 模式；
   没装客户端时保持 thin 模式（连 12.1+ 仍然可用）。

当前运行中的 core / worker 容器已经按上面步骤装好（`pip install oracledb`、
Instant Client、libaio 都在容器文件系统里，**容器重建会丢**）；两个 Dockerfile 已同步写好，
下次 `docker compose build` 会固化进镜像。

## 验证到哪一步

已在本机 Docker 栈验证：

- 方言注册成功，`GET /db_dialects` 返回 `{"name":"oracle", "available":true, ...}`
- 方言契约测试 + Oracle 专项测试：48 项通过（在 `python:3.12` 镜像环境内执行）
- SQLAlchemy 生成真实 DSN：`(DESCRIPTION=(ADDRESS=...)(CONNECT_DATA=(SERVICE_NAME=ORCLPDB1)))`
- 真实 Oracle 11g 的连接、schema/表列举、数据读取（见上一节）

**尚未验证**：写入链路（Oracle 作为目标库写回）、`CLOB/BLOB` 大字段、Oracle→PG 的完整流程运行。

## 当前环境的临时性说明

`oracledb` 是 `pip install` 进正在运行的 core / worker 容器的，**容器重建后会丢**；
Dockerfile 已同步改好，下次 `docker compose build` 就会带进镜像。
在有 poetry 的机器上如果要把驱动写进 `pyproject.toml` 正式依赖，记得同时跑 `poetry lock`。

## 建议的下一步

1. 用真实 Oracle 跑通 Oracle→PG，再补一个 `test_utils/oracle` 的 Docker fixture（需要能拉镜像）。
2. 若常连 Oracle 12c 以下，确认 `ROWNUM` 限制已够用（已用 `ROWNUM` 而非 `FETCH FIRST`）。
3. 若需要 SID 模式 / TNS 别名（`tnsnames.ora`），再加对应的连接字段。

## 迁移目标库设计（PostGIS）

每个 Oracle 空间库对应一个 PostgreSQL 库，库名 `ah_trff` / `tms_frm`。

**6 张基表**（表结构与源库一一对应，另加 `_load_ts` 与生成列）：

| 表 | 几何列 |
|---|---|
| `frm_tms_road_info` | — |
| `frm_tms_road_coord_info` | `geom_line`（由 `zbjh` WKT 生成） |
| `frm_tms_roadsegment_info` | — |
| `frm_tms_roadsegment_coord_info` | `geom_line`、`geom_area`（`dbxhcq`） |
| `frm_tms_road_intersection_info` | `geom_point`（`jd`/`wd`）、`geom_area` |
| `frm_tms_road_other_info` | `geom_point`、`geom_area` |

**4 个业务视图**（父表属性 + 子表几何聚合，可直接给前端渲染）：

| 视图 | 内容 | `id` | 几何列（SRID 4326） | 关联 |
|---|---|---|---|---|
| `v_road` 道路视图 | 道路属性 + 中心线 | 序号 | `geom` MULTILINESTRING | `road_info` ⟕ `road_coord_info` on `(glbm, dldm)`，`ST_Multi(ST_LineMerge(ST_Collect(... ORDER BY xh)))` |
| `v_road_segment` 路段视图 | 路段属性 + 中心线 + 路面 | 序号 | `geom` MULTILINESTRING、`geom_area` MULTIPOLYGON | `roadsegment_info` ⟕ `roadsegment_coord_info` on `ldxh` |
| `v_road_intersection` 路口视图 | 路口属性 + 点 + 面 | 序号 | `geom` POINT、`geom_area` MULTIPOLYGON | 单表 |
| `v_road_facility` 道路设施视图 | 设施属性 + 点 + 面 | 序号 | `geom` POINT、`geom_area` MULTIPOLYGON | 单表 |

视图不暴露原始 WKT 文本列（`zbjh` / `dbxhcq`），只给几何。

**只出有效记录**：4 个视图都只返回 `jllx = '1'` 的记录（`jllx = '0'` 是源库里的作废/删除标记），
父表和坐标子表都按此过滤。基表里两类记录都原样保留，需要全量时直接查基表。

**给 GIS 客户端的关键约定**：每个视图第一列是 `id bigint`（`row_number()`，1..N 连续唯一），
几何列都显式 `::geometry(<type>,4326)` 定型，因此 `geometry_columns` 里 SRID 是 4326、类型是
MULTILINESTRING / POINT / MULTIPOLYGON（聚合出来的几何如果不定型，SRID 会报 0，
NextGIS 这类客户端会直接拒收）。`id` 只在数据不变期间稳定，重载后可能位移；
业务主键用 `v_road`=`(glbm, dldm)`、`v_road_segment`=`ldxh`、`v_road_intersection`=`lkxh`、
`v_road_facility`=`(glbm, fdldm)`（`fdldm` 单独不唯一）。

**刷新机制**：流程按 `读取 Oracle → 写 public.stg_<表>（replace）→ SELECT public.fn_reload_<表>()`
串起来；`fn_reload_*` 在单个事务里 `TRUNCATE + INSERT`，因此视图和依赖对象全程不失效。
（不要用 `if_exists="replace"` 直写正式表：那是 DROP TABLE + CREATE，依赖视图会被连带删除。）

实测（`jllx = '1'` 之后的行数）：`ah_trff` 4 929 / 5 982 / 5 190 / 2 895，
`tms_frm` 3 967 / 4 932 / 5 369 / 3 593（基表全量分别是 5 122 / 6 198 / 5 398 / 2 907
和 4 347 / 5 203 / 5 566 / 3 646）。视图全表 count 1–2 ms，
小窗口 bbox 查询约 190 ms（视图内的 `ST_LineMerge` 聚合在查询时计算，
数据量再上一个量级时可换成物化视图并在 `fn_reload_*` 末尾 `REFRESH MATERIALIZED VIEW`）。
