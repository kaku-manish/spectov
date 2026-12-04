# MemoryMesh FastAPI Backend Container (build context: repository root)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/.cache/huggingface \
    SENTENCE_TRANSFORMERS_HOME=/app/.cache/huggingface \
    HOST=0.0.0.0 \
    PORT=8000 \
    CHROMA_PATH=/app/backend/storage/chroma

WORKDIR /app

# Create unprivileged runtime user
RUN groupadd --gid 10001 memorymesh \
    && useradd --uid 10001 --gid memorymesh --create-home --shell /bin/bash memorymesh

# Install pinned Python dependencies before copying source for layer caching
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend application, seeded synthetic fixtures, and Phase 7 evaluation artifacts
COPY --chown=memorymesh:memorymesh backend /app/backend
COPY --chown=memorymesh:memorymesh data /app/data
COPY --chown=memorymesh:memorymesh evaluation /app/evaluation

# Prepare writable persistent storage & model cache directories (no .env baked into image)
RUN mkdir -p /app/backend/storage/chroma /app/.cache/huggingface \
    && chown -R memorymesh:memorymesh /app/backend/storage /app/.cache

USER memorymesh

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
