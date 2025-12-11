#!/bin/bash

# Configure Ollama to use a different internal port
export OLLAMA_HOST=127.0.0.1:11435

# Start Ollama service in background on internal port
echo "Starting Ollama service on port 11435..."
OLLAMA_HOST=127.0.0.1:11435 ollama serve &

# Wait for Ollama to be ready (check health endpoint)
echo "Waiting for Ollama to start..."
for i in {1..60}; do
    # Try both methods: health endpoint and ollama list
    if curl -s http://127.0.0.1:11435/api/tags > /dev/null 2>&1 || OLLAMA_HOST=127.0.0.1:11435 ollama list > /dev/null 2>&1; then
        echo "Ollama is ready!"
        break
    fi
    if [ $i -eq 60 ]; then
        echo "Error: Ollama failed to start after 60 attempts"
        exit 1
    fi
    sleep 1
done

# Additional wait to ensure Ollama is fully ready
sleep 2

# Check if base model exists, if not pull it
: "${MODEL:=gemma:2b}"
echo "Checking for base model: ${MODEL}"
if ! OLLAMA_HOST=127.0.0.1:11435 ollama list | grep -q "${MODEL}"; then
    echo "Downloading base model: ${MODEL} (this may take a while)..."
    OLLAMA_HOST=127.0.0.1:11435 ollama pull "${MODEL}"
    if [ $? -ne 0 ]; then
        echo "Error: Failed to download base model ${MODEL}"
        exit 1
    fi
else
    echo "Base model ${MODEL} already exists"
fi

# Verify base model is accessible
echo "Verifying base model is accessible..."
OLLAMA_HOST=127.0.0.1:11435 ollama show "${MODEL}" > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "Error: Base model ${MODEL} is not accessible"
    exit 1
fi

# Index documents
echo "Indexing documents..."
python ingest.py

# Verify Modelfile exists
CUSTOM_MODEL="poc-sitebot"
# Try both absolute and relative paths
MODELFILE_PATH="/app/Modelfile"
if [ ! -f "${MODELFILE_PATH}" ]; then
    MODELFILE_PATH="./Modelfile"
    if [ ! -f "${MODELFILE_PATH}" ]; then
        echo "Error: Modelfile not found"
        echo "Current directory: $(pwd)"
        echo "Files in current directory:"
        ls -la
        exit 1
    fi
fi

echo "Modelfile found at ${MODELFILE_PATH}"
echo "Modelfile contents:"
cat "${MODELFILE_PATH}"
echo ""

# Create custom model if it doesn't exist
echo "Checking for custom model: ${CUSTOM_MODEL}"
if ! OLLAMA_HOST=127.0.0.1:11435 ollama list | grep -q "${CUSTOM_MODEL}"; then
    echo "Creating custom model: ${CUSTOM_MODEL} from ${MODELFILE_PATH}"
    echo "Working directory: $(pwd)"
    
    # Change to the directory containing the Modelfile
    MODELFILE_DIR=$(dirname "${MODELFILE_PATH}")
    MODELFILE_NAME=$(basename "${MODELFILE_PATH}")
    cd "${MODELFILE_DIR}" || exit 1
    echo "Changed to directory: $(pwd)"
    
    # Capture both stdout and stderr
    CREATE_OUTPUT=$(OLLAMA_HOST=127.0.0.1:11435 ollama create "${CUSTOM_MODEL}" -f "${MODELFILE_NAME}" 2>&1)
    CREATE_EXIT_CODE=$?
    
    # Return to original directory
    cd - > /dev/null || true
    
    echo "Command output:"
    echo "${CREATE_OUTPUT}"
    
    if [ $CREATE_EXIT_CODE -eq 0 ]; then
        echo "Model ${CUSTOM_MODEL} created successfully"
    else
        echo "Error: Failed to create model ${CUSTOM_MODEL} (exit code: ${CREATE_EXIT_CODE})"
        echo "Full error output:"
        echo "${CREATE_OUTPUT}"
        echo ""
        echo "Trying to show available models:"
        OLLAMA_HOST=127.0.0.1:11435 ollama list
        echo ""
        echo "Trying to show base model info:"
        OLLAMA_HOST=127.0.0.1:11435 ollama show gemma:2b
        exit 1
    fi
else
    echo "Custom model ${CUSTOM_MODEL} already exists"
fi

# Verify the model exists
echo "Verifying model..."
OLLAMA_HOST=127.0.0.1:11435 ollama list

# Start the FastAPI server on port 11434
echo "Starting FastAPI server on port 11434..."
python -m uvicorn app:app --host 0.0.0.0 --port 11434

