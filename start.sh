#!/bin/bash
set -euo pipefail

# Ollama escucha en un puerto interno y FastAPI atiende en el 11434.
export OLLAMA_HOST=127.0.0.1:11435
: "${BASE_MODEL:=llama3.2:3b}"
: "${CHAT_MODEL:=poc-sitebot}"

echo "Iniciando Ollama..."
ollama serve &
for i in $(seq 1 60); do
    if ollama list > /dev/null 2>&1; then
        break
    fi
    if [ "$i" -eq 60 ]; then
        echo "Error: Ollama no inició después de 60 segundos"
        exit 1
    fi
    sleep 1
done

echo "Preparando modelo base ${BASE_MODEL}..."
ollama pull "${BASE_MODEL}"

# Se recrea en cada inicio para aplicar cambios del Modelfile.
modelfile=$(mktemp)
sed "s|^FROM .*|FROM ${BASE_MODEL}|" Modelfile > "${modelfile}"
ollama create "${CHAT_MODEL}" -f "${modelfile}"
rm -f "${modelfile}"

python ingest.py

echo "Iniciando FastAPI en el puerto 11434..."
exec python -m uvicorn app:app --host 0.0.0.0 --port 11434
