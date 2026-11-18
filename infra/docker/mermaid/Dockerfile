FROM node:22-bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive
ENV PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=true
ENV PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium

RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium \
    fonts-ipaexfont \
    fonts-noto-cjk \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN npm install -g @mermaid-js/mermaid-cli@11 \
    && npm cache clean --force

WORKDIR /workspace
COPY infra/docker/mermaid/puppeteer-config.json /etc/mermaid/puppeteer-config.json

ENTRYPOINT ["mmdc", "-p", "/etc/mermaid/puppeteer-config.json"]
