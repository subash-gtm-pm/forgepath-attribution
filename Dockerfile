FROM python:3.12-slim

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends make \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY forgepath ./forgepath
COPY dbt ./dbt
COPY dashboard ./dashboard
COPY tests ./tests
COPY Makefile .sqlfluff ./

RUN pip install --no-cache-dir -e ".[dev]"

ENV PYTHONPATH=/app \
    DBT_PROFILES_DIR=/app/dbt \
    DUCKDB_PATH=/app/data/warehouse.duckdb \
    RAW_DIR=/app/data/raw \
    DERIVED_DIR=/app/data/derived \
    CREDITS_PATH=/app/data/derived/channel_credits.parquet \
    PATH="/usr/local/bin:${PATH}"

EXPOSE 8741

# Offline once the image is built: generates synthetic data, builds the
# warehouse, runs tests, prints measured results.
CMD ["make", "demo"]
