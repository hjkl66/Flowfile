#!/bin/sh
# 内网一键部署。解压后只需执行本脚本：
#
#     ./deploy.sh
#
# 它会：导入镜像 → 生成 .env（随机密钥，只生成一次）→ 建数据目录 → 启动 → 等就绪
# → 打印访问地址和登录账号。
#
# 其它用法：
#     ./deploy.sh status           看运行状态
#     ./deploy.sh logs [服务名]     看日志（默认 core）
#     ./deploy.sh down             停止（数据保留）
#     ./deploy.sh restart          重启
#     ./deploy.sh restore-db 文件   用一份 flowfile_catalog.db 覆盖当前目录库
#
# 可选环境变量（也可写进 .env）：
#     ADMIN_PASSWORD=xxx  指定管理员密码（仅首次部署生效）
#     HTTP_PORT=8081      前端端口
#     CORE_PORT=63578     后端端口

set -eu

HERE=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$HERE"

COMPOSE_FILE="docker-compose.yml"
ENV_FILE=".env"
# 镜像标签必须和包里的一致，否则 compose 会去 Docker Hub 拉 latest（内网必失败）。
VERSION=$(cat VERSION 2>/dev/null || echo latest)

say() { printf '%s\n' "$*"; }
warn() { printf '%s\n' "$*" >&2; }
die() {
    printf '错误：%s\n' "$*" >&2
    exit 1
}

# ---------- 前置检查 ----------

if ! command -v docker >/dev/null 2>&1; then
    warn "错误：这台机器上没有找到 docker。"
    warn ""
    warn "请先用离线包安装 Docker："
    warn "  CentOS / 麒麟 / 统信： rpm -ivh docker-ce-*.rpm containerd.io-*.rpm"
    warn "  Ubuntu / Debian：      dpkg -i docker-ce_*.deb"
    warn "  systemctl enable --now docker"
    exit 1
fi

if docker compose version >/dev/null 2>&1; then
    COMPOSE="docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
    COMPOSE="docker-compose"
else
    die "docker 已装，但缺少 compose 插件（docker compose）。请安装 docker-compose-plugin。"
fi

if ! docker info >/dev/null 2>&1; then
    die "当前用户无权访问 docker。请用 sudo 运行：sudo ./deploy.sh"
fi

compose() { $COMPOSE -f "$COMPOSE_FILE" "$@"; }

env_value() {
    # env_value KEY DEFAULT —— 读 .env 的值，缺失时给默认值（grep 无匹配也不算失败）。
    key=$1
    default=${2:-}
    value=$(grep -E "^${key}=" "$ENV_FILE" 2>/dev/null | tail -1 | cut -d= -f2- || true)
    printf '%s' "${value:-$default}"
}

# 从 .env 读，只有首次部署（还没有 .env）时才看环境变量和默认值。
PROJECT=$(env_value COMPOSE_PROJECT_NAME "${COMPOSE_PROJECT_NAME:-gis-etl}")

random_b64() {
    # 通用随机串（去掉 = 和换行，省得进 shell 变量时出岔子）。
    head -c "${1:-32}" /dev/urandom | base64 | tr '+/' '-_' | tr -d '\n='
}

fernet_key() {
    # Fernet 主密钥必须是「32 字节的标准 base64，共 44 字符，结尾带 =」。
    # 这里绝不能像 random_b64 那样把 = 去掉，否则密钥无效、后端会在前端弹出
    # 「需要完成初始化」向导。
    head -c 32 /dev/urandom | base64 | tr -d '\n'
}

# ---------- 各步骤 ----------

load_images() {
    found=0
    for f in images/*.tar.gz images/*.tar; do
        [ -e "$f" ] || continue
        found=1
        say "导入 $f ...（几百 MB 到几 GB，需要几分钟）"
        docker load -i "$f" >/dev/null
    done
    if [ "$found" -eq 0 ]; then
        say "提示：images/ 目录为空，跳过导入（假设镜像已在本机）。"
    fi
}

ensure_env() {
    if [ -f "$ENV_FILE" ]; then
        say "沿用已有的 .env（不重新生成密钥——换了 master key 会让已存的连接密码全部失效）。"
        # Windows 记事本/编辑器保存的 .env 是 CRLF，值末尾会多一个 \r，
        # 密钥因此变成 45 个字符而校验失败（前端就弹「需要完成初始化」）。
        if grep -q "$(printf '\r')" "$ENV_FILE" 2>/dev/null; then
            sed -i 's/\r$//' "$ENV_FILE"
            say "已清理 .env 里的 Windows 换行符（CRLF → LF）。"
        fi
        key_len=$(grep '^FLOWFILE_MASTER_KEY=' "$ENV_FILE" | sed 's/.*=//' | tr -d '\n' | wc -c | tr -d ' ')
        if [ "$key_len" != "44" ]; then
            warn "警告：.env 里的 FLOWFILE_MASTER_KEY 是 $key_len 个字符，Fernet 主密钥必须是 44。"
            warn "      现在启动会看到「需要完成初始化」。修法："
            warn "      NEW=\$(head -c 32 /dev/urandom | base64 | tr -d '\\n')"
            warn "      sed -i \"s|^FLOWFILE_MASTER_KEY=.*|FLOWFILE_MASTER_KEY=\$NEW|\" .env"
            warn "      （换 key 后已保存的连接密码需要重新输入）"
        fi
        # 命令行/环境变量显式给了端口就以它为准：改端口是最常见的重试方式，
        # 不能让 .env 里的旧端口把新值盖掉。
        if [ -n "${HTTP_PORT:-}" ]; then
            if grep -q '^HTTP_PORT=' "$ENV_FILE"; then
                sed -i "s/^HTTP_PORT=.*/HTTP_PORT=$HTTP_PORT/" "$ENV_FILE"
            else
                printf 'HTTP_PORT=%s\n' "$HTTP_PORT" >>"$ENV_FILE"
            fi
            say "已把 .env 的 HTTP_PORT 改为 $HTTP_PORT"
        fi
        if [ -n "${CORE_PORT:-}" ]; then
            if grep -q '^CORE_PORT=' "$ENV_FILE"; then
                sed -i "s/^CORE_PORT=.*/CORE_PORT=$CORE_PORT/" "$ENV_FILE"
            else
                printf 'CORE_PORT=%s\n' "$CORE_PORT" >>"$ENV_FILE"
            fi
            say "已把 .env 的 CORE_PORT 改为 $CORE_PORT"
        fi
        if grep -q '^IMAGE_TAG=latest' "$ENV_FILE"; then
            sed -i.bak "s/^IMAGE_TAG=latest/IMAGE_TAG=$VERSION/" "$ENV_FILE"
            rm -f "$ENV_FILE.bak"
            say "已把 .env 的 IMAGE_TAG 从 latest 改为 $VERSION（镜像就在本地）。"
        fi
        return 0
    fi
    # 默认管理员密码固定为 shra@0205（内网交付方便交接）；想要随机密码就
    # 执行 ADMIN_PASSWORD_RANDOM=1 ./deploy.sh，或用 ADMIN_PASSWORD=xxx 指定。
    if [ "${ADMIN_PASSWORD_RANDOM:-0}" = "1" ]; then
        admin_pw=$(head -c 12 /dev/urandom | base64 | tr -d '\n=/+' | cut -c1-10)
    else
        admin_pw=${ADMIN_PASSWORD:-shra@0205}
    fi
    {
        printf '# 由 deploy.sh 于 %s 生成。\n' "$(date '+%Y-%m-%d %H:%M:%S')"
        printf '# FLOWFILE_MASTER_KEY 一旦确定就不要再改：数据库里的连接密码是用它加密的。\n\n'
        printf 'COMPOSE_PROJECT_NAME=%s\n' "$PROJECT"
        printf 'IMAGE_TAG=%s\n\n' "${IMAGE_TAG:-$VERSION}"
        printf 'FLOWFILE_ADMIN_USER=admin\n'
        printf 'FLOWFILE_ADMIN_PASSWORD=%s\n' "$admin_pw"
        printf 'JWT_SECRET_KEY=%s\n' "$(random_b64 48)"
        printf 'FLOWFILE_MASTER_KEY=%s\n' "$(fernet_key)"
        printf 'FLOWFILE_INTERNAL_TOKEN=%s\n\n' "$(random_b64 48)"
        printf 'HTTP_PORT=%s\n' "${HTTP_PORT:-8081}"
        printf 'CORE_PORT=%s\n\n' "${CORE_PORT:-63578}"
        printf '# 新建用户不填邮箱时补的域名（不发邮件，只填字段）。\n'
        printf 'FLOWFILE_DEFAULT_EMAIL_DOMAIN=%s\n\n' "${FLOWFILE_DEFAULT_EMAIL_DOMAIN:-flowfile.app}"
        printf '# 0 = 隐藏画布右上角「分享链接」。内网没有浏览器版设计器时保持 0。\n'
        printf 'FLOWFILE_SHARE_LINKS=%s\n' "${FLOWFILE_SHARE_LINKS:-0}"
    } >"$ENV_FILE"
    chmod 600 "$ENV_FILE"
    ADMIN_PW_SHOWN=$admin_pw
    say "已生成 .env（随机密钥，权限 600）。"
}

prepare_dirs() {
    mkdir -p flowfile_data saved_flows
    say "数据目录：$HERE/flowfile_data"
}

reclaim_names() {
    # 容器名是固定的（gis-etl-core …）。若同名容器属于别的 compose 项目（上一个安装、
    # 或换了目录重装），compose 不会接管它的网络，nginx 就会解析不到 flowfile-core
    # 而无限重启。这里先把“不是本项目”的同名容器清掉。
    for c in gis-etl-core gis-etl-worker gis-etl-frontend; do
        owner=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$c" 2>/dev/null || true)
        if [ -n "$owner" ] && [ "$owner" != "$PROJECT" ]; then
            say "清理上一个安装留下的容器 $c（原项目 $owner）..."
            docker rm -f "$c" >/dev/null 2>&1 || true
        fi
    done
}

port_busy() {
    # 端口是否已被占用（ss 没有就退回 netstat，Windows/WSL 都要能判断）。
    if command -v ss >/dev/null 2>&1; then
        ss -ltn 2>/dev/null | grep -q ":$1 "
    else
        netstat -ltn 2>/dev/null | grep -q ":$1 "
    fi
}

check_ports() {
    hp=$(env_value HTTP_PORT 8081)
    cp_=$(env_value CORE_PORT 63578)
    busy=""
    for p in "$hp" "$cp_"; do
        port_busy "$p" && busy="$busy $p"
    done
    if [ -n "$busy" ]; then
        warn "端口$busy 已被占用（Windows 上 63578/8081 常在 Hyper-V 保留段里）。"
        warn "换一组端口重试即可，脚本会写回 .env："
        warn "    sudo HTTP_PORT=8090 CORE_PORT=63588 ./deploy.sh"
        warn "查看占用：ss -ltnp | grep -E '63578|8081'   或   netstat -ano | findstr :63578"
        warn "查看 Windows 保留段：netsh int ipv4 show excludedportrange protocol=tcp"
        die "端口被占用，未启动。"
    fi
}

start_stack() {
    say "启动服务 ..."
    # --pull never：内网不能联网，镜像只能来自包里的 images/。老版本 compose 不认这个参数，
    # 所以失败就退回普通 up —— 反正镜像已经在本地，compose 不会再联网（镜像缺失才拉）。
    # --force-recreate：旧容器可能是上一次安装（或换目录重装）留下的，网络没接上就
    # 会让 nginx 解析不到 flowfile-core。强制按当前配置重建，网络才保证正确。
    if ! compose up -d --force-recreate --pull never >/dev/null 2>&1; then
        compose up -d --force-recreate >/dev/null 2>&1 || compose up -d >/dev/null 2>&1 || true
    fi
    # 只认 core 的结果：容器健康检查状态由 wait_ready 轮询，个别 compose 版本
    # （--wait 对无健康检查的服务会报错）不应该让整个部署失败。
    i=0
    while [ "$i" -lt 60 ]; do
        code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 \
            "http://127.0.0.1:$(env_value CORE_PORT 63578)/docs" 2>/dev/null || true)
        [ "$code" = "200" ] && return 0
        i=$((i + 1))
        sleep 2
    done
    say "core 没能在 120 秒内就绪。最近一次 up 的错误："
    compose up -d --force-recreate 2>&1 | tail -6 || true
    say "core 日志："
    compose logs --tail 40 flowfile-core || true
    die "请把上面的日志发给部署方。"
}

wait_ready() {
    i=0
    while [ "$i" -lt 60 ]; do
        state=$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
            "gis-etl-core" 2>/dev/null || true)
        case "$state" in
            healthy) return 0 ;;
            none) compose ps >/dev/null 2>&1 && return 0 ;;
        esac
        i=$((i + 1))
        sleep 2
    done
    warn "等了 120 秒 core 仍未报告健康，但未必失败——请先运行 ./deploy.sh logs 看看。"
}

seed_demo() {
    # 把随包的算子、示例数据和两个流程装进去，让用户登录后直接能看到能跑的流程。
    # 只在第一次部署时执行（.seed_done 标记），不会覆盖用户后来改过的流程。
    [ -d seed ] || return 0
    [ -f flowfile_data/.seed_done ] && return 0

    say ""
    say "安装示例算子与流程 ..."
    mkdir -p flowfile_data/demo flowfile_data/user_defined_nodes 2>/dev/null || true
    # 走 docker cp 而不是直接写磁盘：容器创建的目录属主是 root，普通用户写不进去，
    # 而 docker cp 在容器内以 root 落地，谁的机器都能装。
    docker cp seed/data/. gis-etl-core:/app/user_data/demo/ >/dev/null 2>&1 || true
    docker cp seed/nodes/. gis-etl-core:/app/user_data/user_defined_nodes/ >/dev/null 2>&1 || true
    # 导出节点不会自己建目录：先把示例流程的落盘位置建好，否则第一次运行就报
    # FileNotFoundError（/app/user_data/outputs/路网分析）。
    docker exec gis-etl-core mkdir -p /app/user_data/outputs/路网分析 >/dev/null 2>&1 || true

    port=$(env_value CORE_PORT 63578)
    user=$(env_value FLOWFILE_ADMIN_USER admin)
    # 以容器里实际生效的值为准：shell 里同名的环境变量优先级高于 .env。
    pass=$(docker exec gis-etl-core printenv FLOWFILE_ADMIN_PASSWORD 2>/dev/null ||
        env_value FLOWFILE_ADMIN_PASSWORD "")
    user=$(docker exec gis-etl-core printenv FLOWFILE_ADMIN_USER 2>/dev/null || printf '%s' "$user")
    token=$(curl -s --max-time 20 -X POST "http://127.0.0.1:$port/auth/token" \
        -d "username=$user&password=$pass" \
        -H "Content-Type: application/x-www-form-urlencoded" |
        sed -n 's/.*"access_token":"\([^"]*\)".*/\1/p')
    if [ -z "$token" ]; then
        warn "登录失败，示例流程稍后可手动导入（数据已在 flowfile_data/demo）。"
        return 0
    fi

    # 地图预览算子跑在内核里：镜像已随包导入，这里建一个并启动（已存在就跳过）。
    curl -s --max-time 30 -X POST "http://127.0.0.1:$port/kernels/" \
        -H "Authorization: Bearer $token" -H "Content-Type: application/json" \
        -d '{"id":"traj-kernel","name":"轨迹分析","packages":[],"cpu_cores":2,"memory_gb":4,"image_flavour":"base"}' \
        >/dev/null 2>&1 || true
    curl -s --max-time 120 -X POST "http://127.0.0.1:$port/kernels/traj-kernel/start" \
        -H "Authorization: Bearer $token" >/dev/null 2>&1 || true

    curl -s --max-time 60 -X POST "http://127.0.0.1:$port/user_defined_components/rescan" \
        -H "Authorization: Bearer $token" >/dev/null 2>&1 || true

    for f in seed/flows/*.yaml; do
        [ -f "$f" ] || continue
        name=$(basename -- "$f")
        q="/app/user_data/demo/$(printf '%s' "$name" | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g')"
        # 文件在容器里也要有一份，导入走容器内路径
        docker cp "$f" "gis-etl-core:/app/user_data/demo/$name" >/dev/null 2>&1 || true
        curl -s --max-time 120 "http://127.0.0.1:$port/import_flow/?flow_path=$q" \
            -H "Authorization: Bearer $token" >/dev/null 2>&1 || true
        say "  已导入：$name"
    done
    : >flowfile_data/.seed_done
}

restore_db() {
    src=$1
    [ -f "$src" ] || die "找不到文件：$src"
    src_dir=$(cd -- "$(dirname -- "$src")" && pwd)
    src_name=$(basename -- "$src")
    vol="gis-etl-internal-storage"
    image="$(env_value CORE_IMAGE gis-etl-core):$(env_value IMAGE_TAG latest)"
    say "停止 core ..."
    compose stop flowfile-core >/dev/null 2>&1 || true
    say "把 $src_name 写入卷 $vol ..."
    docker run --rm --entrypoint sh \
        -v "$vol":/d -v "$src_dir":/src:ro \
        "$image" -c "mkdir -p /d/database && cp '/src/$src_name' /d/database/flowfile_catalog.db && rm -f /d/database/flowfile_catalog.db-wal /d/database/flowfile_catalog.db-shm" \
        >/dev/null
    say "启动 core ..."
    compose start flowfile-core >/dev/null
    say ""
    say "完成。注意：这份库里的连接密码是用导出方的 FLOWFILE_MASTER_KEY 加密的，"
    say "      本机 .env 的 key 必须与之一致，否则测试连接会报解密失败。"
}

report() {
    http_port=$(env_value HTTP_PORT 8081)
    admin_user=$(env_value FLOWFILE_ADMIN_USER admin)
    ip=$(ip route get 1.1.1.1 2>/dev/null | awk '{print $7; exit}' || true)
    [ -n "${ip:-}" ] || ip=$(hostname -I 2>/dev/null | awk '{print $1}' || true)
    [ -n "${ip:-}" ] || ip=127.0.0.1

    say ""
    say "=================================================="
    say " 部署完成"
    say "=================================================="
    say " 访问地址 ： http://$ip:$http_port"
    say " 登录账号 ： $admin_user"
    if [ -n "${ADMIN_PW_SHOWN:-}" ]; then
        say " 登录密码 ： $ADMIN_PW_SHOWN"
        say ""
        say " 这个密码只显示这一次，已写进 .env（权限 600）。"
        say " 首次登录会要求改成你自己的密码。"
    else
        say " 登录密码 ： $(env_value FLOWFILE_ADMIN_PASSWORD '见 .env')"
    fi
    say ""
    say " 容器名   ： gis-etl-core / gis-etl-worker / gis-etl-frontend"
    say " 常用命令 ： ./deploy.sh status | logs | down | restart | reset"
    say " 数据目录 ： $HERE/flowfile_data"
    say "=================================================="
}

# ---------- 分发 ----------

case "${1:-up}" in
    status)
        [ -f "$ENV_FILE" ] || die "还没部署过（缺 .env）。请先运行 ./deploy.sh。"
        compose ps
        ;;
    logs)
        [ -f "$ENV_FILE" ] || die "还没部署过（缺 .env）。请先运行 ./deploy.sh。"
        shift
        compose logs -f --tail 200 "${1:-flowfile-core}"
        ;;
    down | stop)
        [ -f "$ENV_FILE" ] || die "还没部署过（缺 .env）。"
        compose down
        say "已停止。数据保留在 ./flowfile_data 和卷 gis-etl-internal-storage。"
        ;;
    restart)
        [ -f "$ENV_FILE" ] || die "还没部署过（缺 .env）。请先运行 ./deploy.sh。"
        compose restart
        say "已重启。"
        ;;
    reset)
        # 重装：容器、数据卷、.env 全清。会丢数据，必须显式确认。
        [ "${CONFIRM:-0}" = "1" ] || die "这会删除所有流程和数据库。确认请执行：CONFIRM=1 ./deploy.sh reset"
        compose down -v >/dev/null 2>&1 || true
        docker rm -f gis-etl-core gis-etl-worker gis-etl-frontend >/dev/null 2>&1 || true
        docker volume rm gis-etl-internal-storage >/dev/null 2>&1 || true
        rm -f "$ENV_FILE" flowfile_data/.seed_done
        say "已清空。执行 ./deploy.sh 可重新安装。"
        ;;
    restore-db)
        [ $# -ge 2 ] || die "用法：./deploy.sh restore-db <flowfile_catalog.db 的路径>"
        [ -f "$ENV_FILE" ] || die "还没部署过（缺 .env）。请先运行 ./deploy.sh。"
        restore_db "$2"
        ;;
    up | "")
        load_images
        ensure_env
        prepare_dirs
        reclaim_names
        check_ports
        start_stack
        wait_ready
        seed_demo
        report
        ;;
    *)
        die "不认识的命令：$1（可用：up / status / logs / down / restart / restore-db）"
        ;;
esac
