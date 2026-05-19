FROM python:3.12-slim

WORKDIR /app

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
COPY requirements-dev.txt .
COPY requirements-dl.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt

# Set INSTALL_DL_DEPS=true at build time to add torch/transformers/Prophet
ARG INSTALL_DL_DEPS=false
RUN if [ "$INSTALL_DL_DEPS" = "true" ]; then pip install --no-cache-dir -r requirements-dl.txt; fi

COPY . .

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["uvicorn", "services.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
