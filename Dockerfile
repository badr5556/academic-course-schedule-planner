# Base lightweight Python image
FROM python:3.11-slim

# Set working directory inside the container
WORKDIR /app

# Copy and install Python dependencies first (faster Docker caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the project files
COPY . .

# Set Python and Flask environment variables
ENV PYTHONPATH=/app
ENV FLASK_APP=src.app:app
ENV PYTHONUNBUFFERED=1

# Open port 5000 for the web app
EXPOSE 5000

# Initialize the database ONLY if it doesn't exist (avoids wiping saved data on restart), then run Flask
CMD ["sh", "-c", "python -c \"import os; from src.app import create_app; from src.database.db import DatabaseConnection; from src.database.seed import init_db; a = create_app(); p = a.config['DB_PATH']; DatabaseConnection.configure(p); init_db() if not os.path.exists(p) else print('Using existing DB:', p)\" && flask run --host=0.0.0.0 --port=5000"]