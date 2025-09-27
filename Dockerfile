FROM python:3.10-slim

# install build deps for faiss & other libs
RUN apt-get update && apt-get install -y build-essential git libsndfile1 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PORT=8080
EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "server:app", "--workers", "1", "--timeout", "120"]
