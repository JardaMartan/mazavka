# Mazavka Webex Bot Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends build-essential && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Copy poetry and project files
COPY pyproject.toml poetry.lock README.md ./

# Copy source code before poetry install
COPY mazavka ./mazavka

# Install dependencies
RUN pip install poetry && poetry config virtualenvs.create false && poetry install --no-interaction --no-ansi

# Create data directory for volume mount
RUN mkdir -p ./data

# Expose port for OAuth server (default 8080)
EXPOSE 8080

CMD ["poetry", "run", "python", "-m", "mazavka"]
