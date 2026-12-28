FROM debian:bookworm-slim

ARG APT_MIRROR=deb.debian.org

ENV DEBIAN_FRONTEND=noninteractive \
    PATH="/usr/lib/wine:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    WINEPREFIX=/var/lib/wine \
    WINEARCH=win64 \
    WINEDEBUG=-all \
    DISPLAY= \
    NODE_SKIP_PLATFORM_CHECK=1 \
    PYTHONUNBUFFERED=1

RUN if [ -f /etc/apt/sources.list.d/debian.sources ] && [ "${APT_MIRROR}" != "deb.debian.org" ]; then \
      sed -i "s|deb.debian.org|${APT_MIRROR}|g; s|security.debian.org|${APT_MIRROR}|g" /etc/apt/sources.list.d/debian.sources; \
    fi \
    && apt-get update \
    && apt-get install -y --no-install-recommends wine64 python3 ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /var/lib/wine /app \
    && (wine64 wineboot --init >/tmp/wineboot.log 2>&1 || true) \
    && (wineserver -w || true) \
    && rm -f /tmp/wineboot.log

WORKDIR /app
COPY feeder.py /app/feeder.py

ENTRYPOINT ["python3", "/app/feeder.py"]
