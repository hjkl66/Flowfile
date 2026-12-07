# Build stage
FROM node:20-slim AS builder

WORKDIR /build

RUN sed -i 's|deb.debian.org|mirrors.aliyun.com|g' /etc/apt/sources.list.d/debian.sources /etc/apt/sources.list 2>/dev/null || true; \
    apt-get update && apt-get install -y --no-install-recommends \
    git \
    && rm -rf /var/lib/apt/lists/*

COPY flowfile_frontend/package*.json ./
# 用官方 registry：镜像站缺少部分版本（如 @kanaries/graphic-walker@0.6.0），
# 且 npm ci 会把 lockfile 里的 resolved 域名替换成配置的 registry。
RUN npm config set registry https://registry.npmjs.org \
    && npm ci --no-audit --no-fund

COPY flowfile_frontend/ .
RUN npm run build:web

# Runtime stage
FROM nginx:alpine

COPY --from=builder /build/build/renderer /usr/share/nginx/html
COPY --from=builder /build/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /build/frame-ancestors.conf /etc/nginx/frame-ancestors.conf
COPY --from=builder /build/docker-entrypoint.d/40-frame-ancestors.sh /docker-entrypoint.d/40-frame-ancestors.sh
RUN chmod +x /docker-entrypoint.d/40-frame-ancestors.sh

EXPOSE 8090

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:8090/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
