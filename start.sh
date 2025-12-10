#!/bin/bash

# Configure Ollama to use a different internal port
export OLLAMA_HOST=127.0.0.1:11435

# Start Ollama service in background on internal port
echo "Starting Ollama service on port 11435..."
OLLAMA_HOST=127.0.0.1:11435 ollama serve &

# Wait for Ollama to be ready
echo "Waiting for Ollama to start..."
sleep 5

# Check if model exists, if not pull it
: "${MODEL:=gemma:2b}"
echo "Checking for model: ${MODEL}"
OLLAMA_HOST=127.0.0.1:11435 ollama list | grep -q "${MODEL}" || {
    echo "Downloading model: ${MODEL}"
    OLLAMA_HOST=127.0.0.1:11435 ollama pull "${MODEL}"
}

# Start the FastAPI server on port 11434
echo "Starting FastAPI server on port 11434..."
python -m uvicorn app:app --host 0.0.0.0 --port 11434

