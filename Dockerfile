FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY pyproject.toml README.md ./
COPY src/ src/
COPY tests/ tests/
COPY scripts/ scripts/
COPY dashboard/ dashboard/
COPY .streamlit/config.toml .streamlit/config.toml
RUN pip install --no-deps --no-build-isolation . && useradd --uid 10001 --create-home pipeline
USER 10001
CMD ["harvestiq", "--input", "/inputs", "--output", "/outputs", "--key-file", "/inputs/.harvestiq_key"]
