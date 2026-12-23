#!/bin/sh
# 打一个「解压就能部署」的内网离线包（交付方执行，不在内网执行）。
#
#     ./deploy/build-offline-bundle.sh                  # 构建镜像 + 打包
#     ./deploy/build-offline-bundle.sh --no-build       # 用现有镜像直接打包
#     ./deploy/build-offline-bundle.sh --with-data      # 连演示数据一起打进去
#     SHARD_MB=500 ./deploy/build-offline-bundle.sh     # 分片大小（默认 500 MB）
#
# 产物：
#     dist/gis-etl-offline-<版本>.tar.gz            （SHARD_MB=0 时）
#     dist/gis-etl-offline-<版本>.tar.gz.part-aa …  （分片时，配同目录 rebuild.sh 合并）
#
# 分片是为了绕开 U 盘 FAT32 的 4 GB 单文件上限；分片本身不压缩，
# 合并后仍是一个完整的 tar 包。

set -eu

REPO=$(cd -- "$(dirname -- "$0")/.." && pwd)
cd "$REPO"

WITH_DATA=0
DO_BUILD=1
for arg in "$@"; do
    case "$arg" in
        --with-data) WITH_DATA=1 ;;
        --no-build) DO_BUILD=0 ;;
        *) printf '不认识的参数：%s\n' "$arg" >&2; exit 1 ;;
    esac
done

VERSION=${VERSION:-$(grep -m1 -E '^version *=' pyproject.toml | sed 's/.*"\(.*\)".*/\1/')}
KERNEL_DEFAULT=$(grep -m1 '_KERNEL_IMAGE_BASE_DEFAULT' flowfile_core/flowfile_core/kernel/images.py | sed 's/.*= *"\(.*\)"/\1/')
SHARD_MB=${SHARD_MB:-500}

BUNDLE="gis-etl-offline-${VERSION}"
STAGE="dist/${BUNDLE}"

say() { printf '%s\n' "$*"; }
die() {
    printf '错误：%s\n' "$*" >&2
    exit 1
}

say "版本：$VERSION"
say "内核镜像源：$KERNEL_DEFAULT"

# ---------- 1. 构建（可选）----------
if [ "$DO_BUILD" -eq 1 ]; then
    say ""
    say "== 构建镜像（首次约 10-20 分钟）=="
    docker compose build flowfile-core flowfile-worker flowfile-frontend
else
    say "跳过构建，使用现有镜像。"
fi

# ---------- 2. 改名成 gis-etl-* ----------
say ""
say "== 改名 =="
docker tag flowfile-flowfile-core:latest "gis-etl-core:${VERSION}"
docker tag flowfile-flowfile-worker:latest "gis-etl-worker:${VERSION}"
docker tag flowfile-flowfile-frontend:latest "gis-etl-frontend:${VERSION}"

if docker image inspect "$KERNEL_DEFAULT" >/dev/null 2>&1; then
    docker tag "$KERNEL_DEFAULT" "gis-etl-kernel:${VERSION}"
else
    say "本机没有 $KERNEL_DEFAULT，先拉取 ..."
    docker pull "$KERNEL_DEFAULT"
    docker tag "$KERNEL_DEFAULT" "gis-etl-kernel:${VERSION}"
fi

# ---------- 3. 导出镜像 ----------
rm -rf "$STAGE"
mkdir -p "$STAGE/images"

say ""
say "== 导出镜像到 $STAGE/images =="
for image in gis-etl-core gis-etl-worker gis-etl-frontend gis-etl-kernel; do
    say "  $image:$VERSION ..."
    docker save "$image:$VERSION" | gzip -1 >"$STAGE/images/${image}-${VERSION}.tar.gz"
done

# ---------- 4. 组装 ----------
cp deploy/offline/docker-compose.yml "$STAGE/"
cp deploy/offline/deploy.sh "$STAGE/"
cp deploy/offline/README.md "$STAGE/"
cp -R deploy/offline/seed "$STAGE/seed"
chmod +x "$STAGE/deploy.sh"
printf '%s\n' "$VERSION" >"$STAGE/VERSION"

if [ "$WITH_DATA" -eq 1 ]; then
    say "== 附带演示数据 =="
    tar -czf "$STAGE/flowfile-data.tar.gz" flowfile_data saved_flows 2>/dev/null ||
        tar -czf "$STAGE/flowfile-data.tar.gz" flowfile_data
fi

# ---------- 5. 打包（可选分片）----------
rm -f "dist/${BUNDLE}.tar.gz" dist/"${BUNDLE}".tar.gz.part-*
if [ "${SHARD_MB}" -gt 0 ]; then
    say ""
    say "== 打包并切成 ${SHARD_MB} MB 分片 =="
    # 镜像已是 .tar.gz，这里不再压缩：省一半时间和磁盘
    tar -C dist -cf - "$BUNDLE" | split -b "${SHARD_MB}m" - "dist/${BUNDLE}.tar.gz.part-"
    cat >"dist/rebuild.sh" <<EOF
#!/bin/sh
# 合并分片并解压：把本文件和所有 part 放在同一目录，执行 sh rebuild.sh
set -eu
cd "\$(dirname -- "\$0")"
# 分片是「未压缩的 tar」切出来的（镜像各自已 gzip），所以这里只合并、不 -z。
cat ${BUNDLE}.tar.gz.part-* > ${BUNDLE}.tar
tar -xf ${BUNDLE}.tar
rm -f ${BUNDLE}.tar
echo "已解压到 ./${BUNDLE}，进去执行 sudo ./deploy.sh"
EOF
    chmod +x dist/rebuild.sh
    say ""
    say "完成：dist/${BUNDLE}.tar.gz.part-*（$(du -ch dist/"${BUNDLE}".tar.gz.part-* | tail -1 | cut -f1)）"
    say "接收方：把 rebuild.sh 和所有 part 一起拷过去，执行 sh rebuild.sh"
else
    say ""
    say "== 打包 =="
    tar -C dist -czf "dist/${BUNDLE}.tar.gz" "$BUNDLE"
    say ""
    say "完成：dist/${BUNDLE}.tar.gz（$(du -h "dist/${BUNDLE}.tar.gz" | cut -f1)）"
fi

rm -rf "$STAGE"
say "（临时目录 $STAGE 已清理）"
