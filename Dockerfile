FROM denoland/deno:bin AS deno
FROM python:3.12-slim
COPY --from=deno /deno /usr/local/bin/deno
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir flask gunicorn "yt-dlp[default]" && useradd --create-home clip
WORKDIR /srv
COPY app.py cloud.py index.html ./
USER clip
CMD ["sh","-c","exec gunicorn -w 1 --threads 4 --timeout 300 --bind 0.0.0.0:${PORT:-10000} cloud:web"]
