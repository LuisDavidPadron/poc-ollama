# Ollama Docker POC - API REST

Este proyecto demuestra cómo descargar y usar modelos de Ollama dentro de un contenedor Docker, exponiendo una API REST en el puerto 11434.

## Setup

### Opción 1: Usando Docker Compose (Recomendado)

1. Construir y ejecutar el contenedor:

```bash
docker-compose up --build
```

2. La API estará disponible en `http://localhost:11434`

### Opción 2: Usando Docker directamente

1. Construir la imagen:

```bash
docker build -t ollama-poc .
```

2. Ejecutar el contenedor:

```bash
docker run --rm -v ollama-models:/root/.ollama -p 11434:11434 ollama-poc
```

Para cambiar el modelo por defecto, usa la variable de entorno `MODEL`:

```bash
MODEL=gemma:7b docker-compose up --build
```

## API Endpoints

### GET `/`

Información sobre la API y endpoints disponibles

```bash
curl http://localhost:11434/
```

### GET `/health`

Health check del servicio

```bash
curl http://localhost:11434/health
```

### GET `/models`

Lista los modelos disponibles en Ollama

```bash
curl http://localhost:11434/models
```

### POST `/chat`

Endpoint principal para enviar mensajes de chat

```bash
curl -X POST http://localhost:11434/chat \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gemma:2b",
    "messages": [
      {
        "role": "user",
        "content": "¿Por qué el cielo es azul?"
      }
    ]
  }'
```

### POST `/api/chat`

Endpoint alternativo (mismo comportamiento que `/chat`)

```bash
curl -X POST http://localhost:11434/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {
        "role": "user",
        "content": "Hola, ¿cómo estás?"
      }
    ]
  }'
```

**Nota**: Si no especificas el `model` en la petición, se usará el modelo por defecto configurado en `MODEL`.

## Documentación Interactiva

Una vez que la API esté corriendo, puedes acceder a la documentación interactiva de FastAPI:

- **Swagger UI**: http://localhost:11434/docs
- **ReDoc**: http://localhost:11434/redoc

## Ejemplo de Uso con Python

```python
import requests

response = requests.post(
    "http://localhost:11434/chat",
    json={
        "model": "gemma:2b",
        "messages": [
            {"role": "user", "content": "Explícame qué es Python"}
        ]
    }
)

print(response.json()["message"]["content"])
```

## Cómo Funciona

1. **Dockerfile**: Configura un entorno Python, instala Ollama y descarga el modelo durante el inicio del contenedor
2. **Volumen persistente**: Los modelos se almacenan en un volumen de Docker (`ollama-models`) para que persistan entre reinicios del contenedor
3. **Descarga automática**: El modelo se descarga automáticamente cuando el contenedor inicia
4. **API REST**: FastAPI expone endpoints REST en el puerto 11434 que se conectan a Ollama

## Notas

- Los modelos se descargan dentro del contenedor y se almacenan en `/root/.ollama`
- El volumen de Docker asegura que los modelos persistan incluso si eliminas el contenedor
- El servicio Ollama corre en segundo plano dentro del contenedor
- La API está disponible en el puerto 11434 tanto dentro como fuera del contenedor
