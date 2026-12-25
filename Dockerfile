# syntax=docker/dockerfile:1
# ============================================================
#  数语 ShuYu · 自然语言数据分析智能体
#  运行镜像：python:3.12-slim + FastAPI + DuckDB
# ============================================================
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    SHUYU_HOST=0.0.0.0 \
    SHUYU_PORT=8848 \
    SHUYU_DATASETS_DIR=/app/datasets

WORKDIR /app

COPY requirements-prod.txt ./
RUN pip install --no-cache-dir -r requirements-prod.txt

COPY app ./app
COPY web ./web
COPY content ./content
COPY data/semantic.json ./data/semantic.json
COPY data/dataset_summary.json ./data/dataset_summary.json
COPY shuyu.duckdb ./shuyu.duckdb
COPY datasets ./datasets-default
COPY scripts/docker-entrypoint.sh ./docker-entrypoint.sh
RUN chmod +x ./docker-entrypoint.sh && mkdir -p datasets logs

EXPOSE 8848

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8848/api/health',timeout=4).status==200 else 1)"

CMD ["./docker-entrypoint.sh"]
