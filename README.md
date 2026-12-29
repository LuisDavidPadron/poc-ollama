# Asistente RAG local con Ollama y ChromaDB

Esta prueba de concepto responde preguntas sobre un servicio usando únicamente sus preguntas frecuentes. Busca los documentos más relacionados con cada pregunta y se los entrega a un modelo de lenguaje que corre en local.

Los datos son ficticios: Ciclopuente es un servicio inventado de arriendo de bicicletas eléctricas y sus enlaces apuntan a `example.com`.

## Cómo funciona

1. `site_chunks.json` contiene las preguntas frecuentes. Cada entrada trata un solo tema y se entiende por sí sola.
2. `retrieval.py` convierte el título, el texto y los sinónimos de cada entrada en vectores con `intfloat/multilingual-e5-small`, y los guarda en ChromaDB.
3. Cuando llega una pregunta, la API recupera las 3 entradas más parecidas.
4. `app.py` envía la pregunta y esas entradas completas a `llama3.2:3b` mediante Ollama.
5. La respuesta incluye las fuentes usadas. Si el tema no está en los documentos, el asistente lo deriva al sitio del servicio.

El índice se reconstruye automáticamente cuando cambia `site_chunks.json`.

## Formato de los documentos

```json
{
  "id": "plan-anual",
  "category": "planes",
  "title": "¿Hay descuento por pagar un año?",
  "text": "Si pagas el plan anual de Ciclopuente por adelantado, obtienes un 15 % de descuento sobre el valor mensual.",
  "aliases": ["promoción anual"],
  "url": "https://example.com/ciclopuente/planes",
  "updated_at": "2026-12-28"
}
```

`aliases` guarda otras formas de nombrar el tema para mejorar la búsqueda. `updated_at` indica cuándo se revisó el dato.

## Ejecutar con Docker

```bash
docker compose up --build
```

El primer inicio descarga el modelo `llama3.2:3b`. Los modelos y el índice quedan en volúmenes de Docker.

La API queda en `http://localhost:11434` y la documentación interactiva en `http://localhost:11434/docs`.

## Usar la API

```bash
curl -X POST http://localhost:11434/chat-with-context \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "Tengo 17 años, ¿puedo contratar?"}]}'
```

Ejemplo de respuesta:

```json
{
  "answer": "No, no puedes contratar en Ciclopuente ya que debes tener 18 años o más.",
  "sources": [
    {
      "id": "registro-requisitos",
      "title": "¿Qué requisitos hay para contratar?",
      "url": "https://example.com/ciclopuente/registro"
    },
    {
      "id": "plan-anual",
      "title": "¿Hay descuento por pagar un año?",
      "url": "https://example.com/ciclopuente/planes"
    },
    {
      "id": "registro-pasos",
      "title": "¿Cómo me registro?",
      "url": "https://example.com/ciclopuente/registro"
    }
  ]
}
```

`/chat` y `/api/chat` usan el mismo flujo. El campo opcional `k` define cuántos documentos se recuperan, entre 1 y 5. El modelo lo fija el servidor con `CHAT_MODEL`.

Con `DEBUG_CONTEXT=true`, activado en `docker-compose.yml`, la respuesta agrega el contexto enviado al modelo. `CORS_ORIGINS` acepta una lista de orígenes separados por comas.

También están disponibles `GET /`, `GET /health` y `GET /models`.

## Evaluación

`eval/questions.json` tiene 30 preguntas sobre el servicio, escritas con palabras distintas a las de los documentos, y 6 preguntas fuera de tema.

```bash
pip install -r requirements-dev.txt
python -m eval.evaluate
```

La configuración anterior indexaba solo el campo `text` con `all-MiniLM-L6-v2`. `eval/baseline_chunks.json` reproduce ese formato sobre los mismos datos ficticios, con respuestas que dependen del título y entradas duplicadas.

| Configuración | Top 1 | Top 3 |
| --- | --- | --- |
| Anterior | 5/30 | 10/30 |
| Actual | 24/30 | 27/30 |

Top 1 cuenta las preguntas cuya entrada correcta salió primera, y Top 3 las que la incluyeron entre las tres primeras.

Para evaluar también las respuestas, levanta la API y ejecuta:

```bash
python -m eval.evaluate --api http://localhost:11434
```

En una ejecución local con `llama3.2:3b` sobre CPU de 4 núcleos:

- 28 de 30 respuestas incluyeron el dato esperado.
- 6 de 6 preguntas fuera de tema fueron derivadas al sitio.
- La latencia mediana por pregunta fue de 4,6 segundos.

### Limitaciones

- El conjunto de evaluación es pequeño y usa los mismos datos ficticios, así que los resultados orientan pero no reemplazan pruebas con usuarios reales.
- La evaluación de respuestas busca palabras clave esperadas. No detecta todos los matices de una respuesta incorrecta.
- Si la búsqueda no recupera la entrada correcta, el modelo puede responder con información de otro documento cercano.
- Cada pregunta se responde de forma independiente, sin memoria de la conversación.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```
