FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS base

ENV UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1
ENV UV_PROJECT_ENVIRONMENT=/app/.venv
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH=/app

WORKDIR /app

# 非ルートユーザーの作成 (UID 1000)
RUN groupadd -g 1000 appgroup && \
    useradd -u 1000 -g appgroup -s /bin/sh -m appuser

# リポジトリルート基準の依存解決
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

# コアエンジン・API・テンプレート・エージェント定義の配置
COPY backend /app/backend
COPY templates /app/templates
COPY .agents /app/.agents

RUN mkdir -p /app/projects && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

FROM base AS production
CMD ["fastapi", "run", "backend/api/main.py", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
