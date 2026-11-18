# infra/docker/mcp-hub/Dockerfile - FastMCP 統合実行コンテナ
FROM python:3.12-slim

ARG DEBIAN_FRONTEND=noninteractive

# 最小限のシステムユーティリティ (git: パッチ用, sqlite3: 実測集計用, curl: ヘルスチェック用)
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    sqlite3 \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# 非特権ユーザーの作成 (UID 1000 / GID 1000)
RUN groupadd -g 1000 appuser && \
    useradd -u 1000 -g appuser -m -s /bin/bash appuser

WORKDIR /workspace

# Python 依存関係のインストール (キャッシュ最適化)
COPY infra/docker/mcp-hub/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# コード資産のコピー (コンテナ単体でも自律稼働可能にする)
COPY backend /workspace/backend
COPY templates /workspace/templates
COPY projects /workspace/projects

# ワークスペースディレクトリの権限設定
RUN chown -R 1000:1000 /workspace

# 非特権ユーザーへ切り替え
USER 1000:1000

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/workspace

EXPOSE 8000

CMD ["python", "-m", "backend.mcp_hub.server"]
