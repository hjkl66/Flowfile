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

COPY pyproject.toml poetry.lock* ./

# Install dependencies AND strip in the same layer (in builder)
<<<<<<< HEAD
RUN poetry install --only=main,runtime64 --no-root && \
    pip install --no-cache-dir psycopg2-binary==2.9.9 pymysql==1.1.0 oracledb==26.1.0 && \
=======
RUN poetry install --only=main,runtime64 --extras snowflake --no-root && \
    pip install --no-cache-dir psycopg2-binary==2.9.9 pymysql==1.1.0 && \
>>>>>>> origin/main
    rm -rf $POETRY_CACHE_DIR && \
    # Strip debug symbols from compiled libraries
    find /usr/local/lib/python3.12/site-packages -name "*.so" -exec strip --strip-debug {} \; 2>/dev/null || true && \
    # Remove unnecessary files
    find /usr/local/lib/python3.12/site-packages -type d -name "tests" -exec rm -rf {} + 2>/dev/null || true && \
    find /usr/local/lib/python3.12/site-packages -type d -name "test" -exec rm -rf {} + 2>/dev/null || true && \
    find /usr/local/lib/python3.12/site-packages -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true && \
    find /usr/local/lib/python3.12/site-packages -name "*.pyc" -delete 2>/dev/null || true && \
    # Remove pip cache and other unnecessary files
    rm -rf /root/.cache /root/.cargo/registry /root/.cargo/git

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
    for f in /opt/oracle/instantclient_19_27/lib*.so*; do \
        [ -f "$f" ] && [ "$(stat -c%s "$f")" -gt 1000 ] && ln -sf "$f" "/usr/local/lib/$(basename "$f")"; \
    done; \
    ln -sf /usr/local/lib/libclntsh.so.19.1 /usr/local/lib/libclntsh.so; \
    ldconfig; \
    rm -rf /var/lib/apt/lists/*

# Copy already-stripped site-packages from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

COPY shared /app/shared
COPY tools /app/tools
COPY flowfile_core/flowfile_core /app/flowfile_core
COPY flowfile_scheduler/flowfile_scheduler /app/flowfile_scheduler
COPY flowfile/flowfile /app/flowfile
COPY flowfile_frame/flowfile_frame /app/flowfile_frame
COPY flowfile_worker/flowfile_worker /app/flowfile_worker

RUN mkdir -p /app/user_data /app/internal_storage /app/flowfile_core/saved_flows

ENV PYTHONPATH=/app \
    FLOWFILE_MODE=docker \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

EXPOSE 63578

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:63578/docs || exit 1

CMD ["python", "-m", "flowfile_core.main"]
