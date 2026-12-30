# Base image with Python 3.11
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file
COPY docker/requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY docker/app/ /app/

# Copy configuration files
COPY docker/config/ /app/config/

# Copy the shared package. PYTHONPATH=/app makes it importable.
COPY delivery/ /app/delivery/

# Create necessary directories
RUN mkdir -p /app/uploads /app/artifacts /app/logs

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# Default command (will be overridden by docker-compose)
CMD ["python", "--version"]
