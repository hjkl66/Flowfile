# 内网离线部署（3 步）

整个系统已经做成 4 个镜像，**不需要联网、不需要装 Python/Node、不需要编译**。

## 零、收到的如果是 4 个分片（`.part-aa` … `.part-ad`）

先**合并分片再解压**，顺序不能乱，下面这条命令会自动按文件名顺序合并：

```bash
# ① 把 rebuild.sh 和所有 part 放进同一个目录，然后：
sh rebuild.sh
```

看到 `已解压到 ./gis-etl-offline-0.27.2` 就成功了。它等价于手动执行：

```bash
cat gis-etl-offline-0.27.2.tar.gz.part-* > gis-etl-offline-0.27.2.tar
tar -xf gis-etl-offline-0.27.2.tar
rm -f gis-etl-offline-0.27.2.tar
```

> 只解**一次**。不要对单个 `part-*` 分别解压（每个分片只是整个包的一段，单独解会报错）。
> 分片文件名虽然带 `.tar.gz`，但镜像内部已经压缩过，所以外层是未压缩 tar，`tar` 不要加 `-z`。

**Windows 中转**：如果先拷到 Windows 再传到服务器，用 `copy /b` 合并（PowerShell）：
`cmd /c copy /b part-aa+part-ab+part-ac+part-ad all.tar`，然后 `scp all.tar` 到服务器再 `tar -xf all.tar`。

## 一、准备

这台机器需要先装好 Docker（用随附的离线 RPM/DEB 包安装，或由运维提前装好）：

```bash
docker -v              # 有输出就说明装好了
docker compose version # 需要 v2（输出 Docker Compose version v2.x）
```

建议配置：**8 核 / 16 GB 内存 / 100 GB 磁盘**（空间计算和地图节点跑在内核容器里，比较吃内存）。

## 二、部署

把收到的 `gis-etl-offline-<版本>.tar.gz` 拷到服务器，然后：

```bash
tar -xzf gis-etl-offline-<版本>.tar.gz
cd gis-etl-offline-<版本>
sudo ./deploy.sh
```

就这三行。脚本会自动完成：导入镜像 → 生成随机密钥 → 建数据目录 → 启动 → 等就绪 → 打印访问地址和登录密码。

结束时会看到：

```
==================================================
 部署完成
==================================================
 访问地址 ： http://192.168.1.20:8081
 登录账号 ： admin
 登录密码 ： xxxxxxxxxx
 首次登录会要求改成你自己的密码。
==================================================
```

**这个密码只显示一次**，同时写进了同目录的 `.env`。

## 二点五、常见问题

**打开页面看到「需要完成初始化 / 配置主密钥」**：说明 `.env` 里的
`FLOWFILE_MASTER_KEY` 不是合法的 Fernet 密钥（必须是 **32 字节 base64、共 44
字符、结尾带 `=`**）。检查：

```bash
grep '^FLOWFILE_MASTER_KEY=' .env | sed 's/.*=//' | tr -d '\n' | wc -c   # 应为 44
```

不是 44 就换一个（换之前注意：改这个 key 后，已保存的连接密码需要重新输入）：

```bash
NEW=$(head -c 32 /dev/urandom | base64 | tr -d '\n')
sed -i "s|^FLOWFILE_MASTER_KEY=.*|FLOWFILE_MASTER_KEY=$NEW|" .env
docker compose up -d --force-recreate
```

## 三、日常运维

```bash
./deploy.sh status              # 看三个容器是否在跑
./deploy.sh logs                # 跟随后端日志（Ctrl+C 退出）
./deploy.sh logs flowfile-worker   # 看计算节点日志
./deploy.sh restart             # 重启（数据不动）
./deploy.sh down                # 停止（数据不动）
docker compose up -d            # 再次启动
```

## 数据放在哪

| 内容 | 位置 |
|---|---|
| 流程、上传文件、输出结果、自定义节点 | `./flowfile_data/`（直接 cp 备份即可） |
| 目录库、用户、连接、调度（SQLite） | Docker 卷 `gis-etl-internal-storage` |

备份整个系统：

```bash
tar -czf backup-$(date +%F).tar.gz flowfile_data
docker run --rm --entrypoint sh -v gis-etl-internal-storage:/d \
  "$(grep ^CORE_IMAGE= .env | cut -d= -f2 || echo gis-etl-core)" \
  -c 'tar -czf - -C /d .' > internal-storage.tar.gz
```

## 换机器 / 迁移已有数据

把 `./flowfile_data` 和 `internal-storage.tar.gz` 一起搬到新机器，然后：

```bash
# 先部署一次（会创建卷）
sudo ./deploy.sh
# 再用旧库覆盖
./deploy.sh restore-db /path/to/flowfile_catalog.db
```

> ⚠️ **`.env` 里的 `FLOWFILE_MASTER_KEY` 必须保持一致。**
> 数据库里保存的数据库连接密码是用它加密的。换了 key，登录还能进，但每个连接的
> 「测试」都会报解密失败。迁移时请把旧 `.env` 一起带过去（或只复制
> `FLOWFILE_MASTER_KEY` 这一行）。

## 升级到新版本

```bash
tar -xzf gis-etl-offline-<新版本>.tar.gz
cd gis-etl-offline-<新版本>
cp ../gis-etl-offline-<旧版本>/.env .        # 沿用旧密钥和数据
sudo ./deploy.sh
```

`.env` 里 `IMAGE_TAG` 会决定用哪个版本的镜像；同目录的 `flowfile_data` 建议先软链或复制旧目录。

## 常见问题

**「当前用户无权访问 docker」**
用 `sudo ./deploy.sh`，或把用户加入 docker 组：`sudo usermod -aG docker $USER` 后重新登录。

**8081 端口被占用**
编辑 `.env`，把 `HTTP_PORT=8081` 改成别的端口，再 `./deploy.sh restart`。

**浏览器打不开**
1. `./deploy.sh status` 看三个容器是否 `running`；
2. `curl http://127.0.0.1:63578/docs` 应返回 200 —— 不返回就看 `./deploy.sh logs`；
3. 服务器防火墙放行 `8081`（前端）即可；`63578`（后端）只在服务器本机需要。

**节点报「无法创建内核容器 / 找不到镜像」**
内核镜像 `gis-etl-kernel` 没导入成功。检查 `docker images | grep gis-etl` 应该有 4 个，
缺了就重新 `docker load -i images/gis-etl-kernel-*.tar.gz`，然后 `./deploy.sh restart`。

**右上角没有「分享链接」按钮**
内网默认关闭（`.env` 里 `FLOWFILE_SHARE_LINKS=0`）。分享链接需要一个纯浏览器版的
Flowfile（`flowfile_wasm`）才能打开，内网没部署它时这个按钮点开也是一条打不开的链接，
所以默认隐藏。以后自建了浏览器版，再设 `FLOWFILE_SHARE_LINKS=1` 和
`FLOWFILE_SHARE_LINK_BASE=http://<地址>`。

**想让某个门户页面嵌入本系统**
在 `.env` 里设 `FLOWFILE_FRAME_ANCESTORS=https://门户地址`。
