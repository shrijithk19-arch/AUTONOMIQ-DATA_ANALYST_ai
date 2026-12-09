FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY datasets ./datasets
ENV AUTONOMIQ_STORAGE_DIR=/app/data
RUN mkdir -p /app/data/uploads /app/data/reports
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
