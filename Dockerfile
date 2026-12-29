FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates zstd \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL https://ollama.com/install.sh | sh

WORKDIR /app

ENV BASE_MODEL=llama3.2:3b \
    CHAT_MODEL=poc-sitebot \
    PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Incluye el modelo de embeddings en la imagen para no descargarlo al iniciar.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('intfloat/multilingual-e5-small')"

COPY app.py ingest.py retrieval.py Modelfile site_chunks.json start.sh ./

EXPOSE 11434
CMD ["bash", "./start.sh"]
