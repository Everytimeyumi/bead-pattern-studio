FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 BEAD_DATA_ROOT=/mnt/workspace/bead-data BEAD_CACHE_ROOT=/mnt/workspace/bead-data/cache
WORKDIR /app
COPY deployment/requirements.txt /app/deployment/requirements.txt
RUN pip install --no-cache-dir -r deployment/requirements.txt
COPY server.py cloud.py core.py exporter.py portrait.py natural_color.py studio_app.py /app/
COPY web /app/web
COPY palettes /app/palettes
COPY fonts/NotoSansSC-Regular.ttf /app/fonts/NotoSansSC-Regular.ttf
COPY licenses /app/licenses
RUN mkdir -p /mnt/workspace/bead-data
EXPOSE 7860
CMD ["python", "studio_app.py"]
