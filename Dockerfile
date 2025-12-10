FROM python:3.11-slim

# Install Ollama
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Download and install Ollama
RUN curl -fsSL https://ollama.com/install.sh | sh

# Set working directory
WORKDIR /app

# Default model (override with `docker run -e MODEL=...`)
ENV MODEL=gemma:2b

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY index.py .
COPY app.py .
COPY start.sh .

# Make startup script executable
RUN chmod +x start.sh

# Start Ollama service and download model, then run the script
CMD ["./start.sh"]

