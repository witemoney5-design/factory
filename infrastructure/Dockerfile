# FACTORY in a container (alternative to the systemd install; same code, same FACTORY_HOME layout).
# Build from the repository root:
#   docker build -f infrastructure/Dockerfile -t factory .
# Run (state in a named volume; dashboard published on the host's loopback only):
#   docker run -d --name factory -v factory-home:/home/factory/.factory -p 127.0.0.1:8787:8787 factory
#   docker exec factory python3 -m pipelines.ops.dashboard --print-token
# Scheduler and watchdog: run them from the host's cron/systemd timers with `docker exec factory python3 -m ...`,
# or start the container with the engine command instead of the dashboard. Secrets are never baked into the image.
FROM ubuntu:24.04

ARG NODE_MAJOR=22
ENV DEBIAN_FRONTEND=noninteractive \
    FACTORY_HOME=/home/factory/.factory \
    FACTORY_HEAVY_LOCK=/home/factory/.factory/heavy.lock \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/node22/bin:$PATH

RUN apt-get update -q && apt-get install -y -q --no-install-recommends \
      python3 python3-venv git ffmpeg curl ca-certificates xz-utils fonts-dejavu-core \
      libnss3 libdbus-1-3 libatk1.0-0t64 libgbm1 libasound2t64 libxrandr2 libxkbcommon0 libxfixes3 libxcomposite1 \
      libxdamage1 libatk-bridge2.0-0t64 libpango-1.0-0 libcairo2 libcups2t64 \
    && rm -rf /var/lib/apt/lists/*

# Node 22 from nodejs.org, verified against the published SHA-256 list
RUN set -eux; arch="$(dpkg --print-architecture)"; case "$arch" in arm64) n=arm64;; amd64) n=x64;; *) exit 1;; esac; \
    base="https://nodejs.org/dist/latest-v${NODE_MAJOR}.x"; cd /tmp; \
    curl -fsSLO "$base/SHASUMS256.txt"; f="$(grep -oE "node-v${NODE_MAJOR}\.[0-9]+\.[0-9]+-linux-${n}\.tar\.xz" SHASUMS256.txt | head -1)"; \
    curl -fsSLO "$base/$f"; grep " $f\$" SHASUMS256.txt | sha256sum -c -; \
    mkdir -p /opt/node22 && tar -xJf "$f" -C /opt/node22 --strip-components=1 && rm -f "$f" SHASUMS256.txt

RUN useradd --create-home --shell /bin/bash factory
WORKDIR /home/factory/factory
COPY --chown=factory:factory . .
RUN if [ -f prototypes/remotion-lab/package-lock.json ]; then \
      su factory -c "npm --prefix prototypes/remotion-lab ci --no-audit --no-fund"; fi

USER factory
RUN mkdir -p -m 700 /home/factory/.factory /home/factory/.factory/secrets
VOLUME ["/home/factory/.factory"]
EXPOSE 8787
HEALTHCHECK --interval=60s --timeout=5s --retries=3 \
  CMD python3 -c "import urllib.request,sys; sys.exit(urllib.request.urlopen('http://127.0.0.1:8787/healthz', timeout=3).status != 200)"
# Inside the container the dashboard must listen on the container interface; publish it to 127.0.0.1 on the host.
ENV FACTORY_DASHBOARD_HOSTS=localhost,127.0.0.1
CMD ["python3", "-m", "pipelines.ops.dashboard", "--host", "0.0.0.0", "--port", "8787"]
