# The API image (M9). Build from the repository root:
#   docker build -f deploy/Dockerfile --platform linux/amd64 -t edgarqa-api:<sha> .
#
# The serving box is x86_64 (ADR-034: m7i-flex.large), so the image is linux/amd64 and is built
# natively on the GitHub runner (no QEMU). If the box ever becomes Graviton, build linux/arm64.
#
# What goes in: the app (no eval code, ADR-075; one data file, ADR-102), the embedding code,
# and the migration. What stays out (the repo's .dockerignore): gold sets,
# results, cassettes, data, tests, docs, the Spark code. The embedding model and the reranker are
# NOT baked in: they are mounted from /opt/edgarqa/data (staged from the lake bucket).
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY --from=ghcr.io/astral-sh/uv:0.10.8 /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --group api --no-install-project

COPY app ./app
COPY pipelines/__init__.py ./pipelines/__init__.py
COPY pipelines/common ./pipelines/common
COPY serving/sql/api ./serving/sql/api
# The one file under eval/ the app reads at run time (catalog.VERIFIED_PATH): a reviewed list of
# metric names, not gold and not code (ADR-102; the app still imports nothing from eval/, ADR-075).
COPY eval/gen/numeric_metrics_verified.txt ./eval/gen/numeric_metrics_verified.txt
# The company list the eval uses (ADR-108). Not under data/: deploy.sh mounts that directory.
COPY data/targets/tracked_ciks.csv ./reference/tracked_ciks.csv
ENV EDGARQA_TRACKED_CIKS_PATH=/app/reference/tracked_ciks.csv

# The intentional bad deploy (docs/runbook.md): built with BAD_DEPLOY=1 the process refuses to
# start, the health check fails and deploy.sh rolls back to the previous release.
ARG BAD_DEPLOY=0
ENV EDGARQA_API_BAD_DEPLOY=${BAD_DEPLOY} \
    PATH="/app/.venv/bin:${PATH}" \
    WEB_CONCURRENCY=1

EXPOSE 80
# Port 80 is bound as root inside the container, which runs with every capability dropped except
# NET_BIND_SERVICE and a read-only root filesystem (deploy.sh).
CMD ["sh", "-c", "exec gunicorn --no-control-socket -k uvicorn.workers.UvicornWorker -w ${WEB_CONCURRENCY} -b 0.0.0.0:80 --timeout 90 --graceful-timeout 20 --access-logfile - 'app.api.main:create_app()'"]
