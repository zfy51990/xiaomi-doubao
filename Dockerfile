FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY backend/ ./backend/
COPY config/ ./config/

# 创建音频缓存目录
RUN mkdir -p /app/backend/audio_cache

EXPOSE 8080

ENV CONFIG_PATH=config/config.yaml
ENV PORT=8080

CMD ["python", "backend/server.py"]
