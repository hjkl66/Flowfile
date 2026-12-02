# Flowfile 本地部署说明（换工作区交接用）

## 目录
- 源码：`/home/hjkl/Project/Flowfile`（v0.24.0，commit 56e2361）
- 归档（已删除的 Hop 资产）：`/home/hjkl/Project/_archive/ra_etl_hop_branding`
  - 内含 3 个 Hop 管道 `.hpl`、`oracle_source.json` / `pg_target.json`、二开脚本

## 凭据与配置
- 管理员账号：`admin` / **`Flowfile@2026!`**
  - 首次登录被强制改密，此密码是改完之后的实际密码
  - `.env` 里的 `FLOWFILE_ADMIN_PASSWORD=Flowfile@2026` 只在**建库时**用一次；
    用户已存在时重启不会覆盖（见 `flowfile_core/database/init_db.py`）
- `FLOWFILE_MASTER_KEY`、`JWT_SECRET_KEY`、`FLOWFILE_INTERNAL_TOKEN` 均已随机生成
- `FEATURE_FLAG_AI=false`、`FLOWFILE_TELEMETRY=0`

## 当前运行状态（2026-11-04）
- 三个镜像已构建：`flowfile-flowfile-core` 2.26GB、`flowfile-flowfile-worker` 2.12GB、`flowfile-flowfile-frontend`
- 容器：`flowfile-flowfile-core-1`(63578)、`flowfile-flowfile-worker-1`、`flowfile-flowfile-frontend-1`(8080)
- 已验证：`http://localhost:8080` 登录成功，进入主界面

## 本机改动（相对上游）
- 新增 `docker-compose.override.yml`：构建阶段 `network: host` + `HTTP(S)_PROXY=http://127.0.0.1:7890`，
  并对 `.aliyun.com` / `.npmmirror.com` 设 `NO_PROXY`
- 三个 Dockerfile 里 apt 换 `mirrors.aliyun.com`；前端 `npm config set registry https://registry.npmmirror.com`
- 原因：直连 `deb.debian.org` 只有 750 B/s 且 404；走代理只有 249 kB/s 且 502。换国内源后约 1 MB/s

## 常用命令
```bash
cd /home/hjkl/Project/Flowfile
docker compose build          # 构建 core / worker / frontend
docker compose up -d          # 启动，UI 在 http://localhost:8080
docker compose logs -f flowfile-core
docker compose down
```

## 端口占用现状
- 8080 Flowfile 前端（空闲，可用）
- 8098 gismap-app、8099 gismap-nginx、3000 martin、5433 postgres（数据治理系统，勿动）
- 63578 Flowfile core

## 数据环境
- PostgreSQL：容器 `gismap-db-1`，宿主机 `5433`，账号 `ragisdb/ragisdb`
- 数据库 `ragisdb`、`sz_roadmanager_test3`（后者含 `public.roadmanager_test3` 30 万行、`public.etc_grid_node_real_flow` 458 万行）

## 已知限制
- Flowfile **不支持 Oracle**（只支持 PG / MySQL / SQL Server / SQLite / DuckDB）。原 Oracle→PG 任务需先把 Oracle 数据落到 Flowfile 能读的地方。
- Python 需 3.10–3.13；宿主机是 3.14，所以只能走 Docker。
