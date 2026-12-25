# syntax=docker/dockerfile:1
# 安全培训 · 学习控制台 — 容器镜像
# 仅复制运行必需的 Python 源码与前端，不包含任何账号、token、日志或本地 EXE。
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8787 \
    SXJ_HOST=0.0.0.0 \
    SXJ_DATA_DIR=/data

# 非 root 运行；/data 可挂载持久卷保存 .token / logs
RUN useradd --create-home --uid 10001 --shell /bin/false app \
    && mkdir -p /app /data \
    && chown -R app:app /app /data

WORKDIR /app
COPY --chown=app:app sxj_gui.py sxj_brush.py webui.html app.ico ./

USER app
EXPOSE 8787
VOLUME ["/data"]

# 健康检查接口 /healthz 不需要 Basic Auth
HEALTHCHECK --interval=30s --timeout=3s --start-period=8s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8787/healthz', timeout=2).read()"]

ENTRYPOINT ["python", "-u", "sxj_gui.py"]
CMD ["--host", "0.0.0.0", "--port", "8787", "--no-browser"]
