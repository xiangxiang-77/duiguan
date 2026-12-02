# 用于公网部署（如 Render）。不要把 .env 复制进镜像。
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY data ./data
COPY static ./static
COPY .env.example ./.env.example

ENV HOST=0.0.0.0
ENV PORT=8787
EXPOSE 8787

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8787}"]
