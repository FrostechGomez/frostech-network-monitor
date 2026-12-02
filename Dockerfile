# Frostech Network Monitor: every service in one image (amd64 and arm64).
#
#   docker compose up -d        (see docker-compose.yml and docs/11-docker.md)
#
# The frontend is already built into fnm/web/static, so the image needs no Node.
FROM python:3.13-slim-bookworm AS build
WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY fnm ./fnm
RUN python -m venv /opt/fnm/venv \
 && /opt/fnm/venv/bin/pip install --no-cache-dir --upgrade pip \
 && /opt/fnm/venv/bin/pip install --no-cache-dir .

FROM python:3.13-slim-bookworm
ARG VERSION=dev
LABEL org.opencontainers.image.title="Frostech Network Monitor" \
      org.opencontainers.image.description="Self-hosted LAN device discovery, inventory and alerts" \
      org.opencontainers.image.source="https://github.com/FrostechGomez/frostech-network-monitor" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.version="${VERSION}"
# arp-scan for discovery, iproute2 to find the interface and its network, tzdata for TZ.
RUN apt-get update \
 && apt-get install -y --no-install-recommends arp-scan iproute2 tzdata \
 && rm -rf /var/lib/apt/lists/*
COPY --from=build /opt/fnm/venv /opt/fnm/venv
ENV PATH="/opt/fnm/venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    FNM_DATA_DIR=/data \
    FNM_CONFIG=/config/fnm.toml
VOLUME ["/data"]
EXPOSE 8080
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('FNM_PORT', '8080'), timeout=4)" || exit 1
STOPSIGNAL SIGTERM
ENTRYPOINT ["fnm-container"]
