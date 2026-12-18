FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONPATH=/app
ENV FLASK_APP=src.app:app
ENV PYTHONUNBUFFERED=1

EXPOSE 5000

CMD ["sh", "-c", "python -c \"from src.database.seed import init_db; init_db()\" && flask run --host=0.0.0.0 --port=5000"]