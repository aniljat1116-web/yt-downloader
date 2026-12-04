# Stage 1: build the PO-token server (bgutil) with Node
FROM node:22-slim AS pot
ARG BGUTIL_VERSION=1.2.2
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch ${BGUTIL_VERSION} \
      https://github.com/Brainicism/bgutil-ytdlp-pot-provider.git /src \
    && cd /src/server && npm ci && npx tsc

# Stage 2: the app
FROM python:3.12-slim
ARG BGUTIL_VERSION=1.2.2
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
COPY --from=pot /usr/local/bin/node /usr/local/bin/node
COPY --from=pot /src/server /opt/bgutil/server
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt "bgutil-ytdlp-pot-provider==${BGUTIL_VERSION}"
COPY . .
RUN chmod +x start.sh
CMD ["./start.sh"]
