FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    ANONYMIZED_TELEMETRY=False \
    RUNTIME_DIR=/app/runtime

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 用非 root 使用者執行，比較安全
RUN useradd -m appuser && mkdir -p /app/runtime && chown -R appuser /app
USER appuser

EXPOSE 8000
# 啟動時：先建立 RAG 索引（已存在就略過），再開網頁服務
CMD ["sh", "-c", "python scripts/build_index.py && uvicorn app.server:app --host 0.0.0.0 --port 8000"]
