# Build stage
FROM python:3.12.15-slim AS builder

WORKDIR /build

RUN sed -i 's|deb.debian.org|mirrors.aliyun.com|g' /etc/apt/sources.list.d/debian.sources /etc/apt/sources.list 2>/dev/null || true; \
    apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    curl \
    build-essential \
    binutils \
    && curl https://sh.rustup.rs -sSf | sh -s -- -y \
    && curl -sSL https://install.python-poetry.org | python3 - \
    && rm -rf /var/lib/apt/lists/*

ENV PATH="/root/.cargo/bin:/root/.local/bin:${PATH}"
ENV POETRY_NO_INTERACTION=1 \
    POETRY_VIRTUALENVS_CREATE=false \
    POETRY_CACHE_DIR=/tmp/poetry_cache

# Optimize Rust builds - strip symbols and enable LTO
ENV CARGO_PROFILE_RELEASE_STRIP=symbols \
    CARGO_PROFILE_RELEASE_LTO=thin \
    RUSTFLAGS="-C strip=symbols"

COPY pyproject.toml poetry.lock* requirements.docker.txt ./

# 用 requirements 清单 + 国内 PyPI 镜像安装：poetry 直连 PyPI 会因大包超时中断，
# 且部分失败时仍返回 0，导致镜像缺包（曾缺 polars/pydantic/pyarrow）。
# 装完立即自检，缺包就让构建失败，绝不产出"能构建但跑不起来"的镜像。
RUN pip install --no-cache-dir --retries 10 --timeout 120 \
        --index-url https://pypi.tuna.tsinghua.edu.cn/simple \
        -r requirements.docker.txt && \
    pip install --no-cache-dir --retries 10 --timeout 120 \
        --index-url https://pypi.tuna.tsinghua.edu.cn/simple \
        psycopg2-binary==2.9.9 pymysql==1.1.0 oracledb==26.1.0 && \
    # The geospatial custom nodes read map files with GDAL (pyogrio) and reshape them with shapely.
    # They used to need DuckDB's spatial extension, which downloads at run time - impossible here.
    pip install --no-cache-dir --retries 10 --timeout 120 \
        --index-url https://pypi.tuna.tsinghua.edu.cn/simple \
        pyogrio shapely pyproj && \
    rm -rf $POETRY_CACHE_DIR /root/.cache /root/.cargo/registry /root/.cargo/git && \
    python -c "import polars, pydantic, pyarrow, fastapi, deltalake, pyogrio, shapely, pyproj, geopolars; print('deps ok:', polars.__version__)"

# Dameng DM8: dmPython (native driver) + dmSQLAlchemy (its SQLAlchemy 2.x dialect).
# Kept in its own layer so the requirements layer above stays cached.
RUN pip install --no-cache-dir --retries 10 --timeout 120 \
        --index-url https://pypi.tuna.tsinghua.edu.cn/simple \
        dmpython==2.6.1 dmsqlalchemy==2.0.17 && \
    python -c "import dmPython, dmSQLAlchemy; print('dameng drivers ok')"

# 清理调试符号与测试文件，缩小镜像（与上游一致的收尾步骤）。
RUN find /usr/local/lib/python3.12/site-packages -name "*.so" -exec strip --strip-debug {} \; 2>/dev/null || true; \
    find /usr/local/lib/python3.12/site-packages -type d -name "tests" -exec rm -rf {} + 2>/dev/null || true; \
    find /usr/local/lib/python3.12/site-packages -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true; \
    rm -rf /root/.cache

# Runtime stage
FROM python:3.12.15-slim

WORKDIR /app

RUN sed -i 's|deb.debian.org|mirrors.aliyun.com|g' /etc/apt/sources.list.d/debian.sources /etc/apt/sources.list 2>/dev/null || true; \
    apt-get update && apt-get install -y --no-install-recommends \
    curl \
    git \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean \
    && git config --system user.email "flowfile@localhost" \
    && git config --system user.name "Flowfile"

# Oracle Instant Client 19.27 = thick mode, which is the only way to reach servers older than 12.1
# (python-oracledb thin mode stops at DPY-3010 on 11g). Registered in /usr/local/lib so no
# LD_LIBRARY_PATH is needed; FLOWFILE_ORACLE_CLIENT_LIB_DIR overrides the auto-detected dir.
RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends libaio1t64 || apt-get install -y --no-install-recommends libaio1; \
    for cand in /lib/x86_64-linux-gnu/libaio.so.1t64 /usr/lib/x86_64-linux-gnu/libaio.so.1t64; do \
        [ -e "$cand" ] && ln -sf "$cand" /usr/lib/x86_64-linux-gnu/libaio.so.1; \
    done; \
    mkdir -p /opt/oracle; \
    curl -fsSL -o /tmp/ic.zip https://download.oracle.com/otn_software/linux/instantclient/1927000/instantclient-basic-linux.x64-19.27.0.0.0dbru.zip; \
    python -c "import zipfile; zipfile.ZipFile('/tmp/ic.zip').extractall('/opt/oracle')"; \
    rm -f /tmp/ic.zip; \
    # zipfile.extractall 不还原软链，会把 libclntsh.so 这类条目解成「内容为链接目标的小文件」，\
    # init_oracle_client 读到它直接报 DPI-1047（file too short），于是静默落回 thin 模式、11g 报 DPY-3010。
    for f in /opt/oracle/instantclient_19_27/*; do \
        [ -f "$f" ] && [ ! -L "$f" ] && [ "$(stat -c%s "$f")" -lt 1000 ] && \
            tgt=$(cat "$f") && [ -e "/opt/oracle/instantclient_19_27/$tgt" ] && rm -f "$f" && \
            ln -s "$tgt" "$f"; \
    done; \
    for f in /opt/oracle/instantclient_19_27/lib*.so*; do \
        [ -f "$f" ] && [ "$(stat -c%s "$f")" -gt 1000 ] && ln -sf "$f" "/usr/local/lib/$(basename "$f")"; \
    done; \
    ln -sf /usr/local/lib/libclntsh.so.19.1 /usr/local/lib/libclntsh.so; \
    ldconfig; \
    rm -rf /var/lib/apt/lists/*

# 整体复制 /usr/local：pip 装到哪个路径都带走，不再依赖单个目录假设
COPY --from=builder /usr/local /usr/local


COPY shared /app/shared
COPY tools /app/tools
COPY flowfile_core/flowfile_core /app/flowfile_core
COPY flowfile_scheduler/flowfile_scheduler /app/flowfile_scheduler
COPY flowfile/flowfile /app/flowfile
COPY flowfile_frame/flowfile_frame /app/flowfile_frame
COPY flowfile_worker/flowfile_worker /app/flowfile_worker

RUN mkdir -p /app/user_data /app/internal_storage /app/flowfile_core/saved_flows

# dmPython looks its bundled OpenSSL copies up on the loader path (the wheel's dmssl/).
ENV PYTHONPATH=/app \
    LD_LIBRARY_PATH=/usr/local/lib/python3.12/site-packages/dmssl \
    FLOWFILE_MODE=docker \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

EXPOSE 63578

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:63578/docs || exit 1

CMD ["python", "-m", "flowfile_core.main"]
