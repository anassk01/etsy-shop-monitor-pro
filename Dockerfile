# Multi-stage Dockerfile for Etsy Shop Monitor
# Uses Python 3.11 for optimal performance and compatibility

# Stage 1: Builder
# This stage installs all dependencies and prepares the application
FROM python:3.11-slim AS builder

# Install system dependencies needed for building Python packages
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements first (for better caching)
COPY requirements.txt .

# Create virtual environment and install dependencies
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Stage 2: Runtime
# This stage creates the final lightweight image
FROM python:3.11-slim

# Install only runtime dependencies
RUN apt-get update && apt-get install -y \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN useradd -m -u 1000 appuser

# Set working directory
WORKDIR /app

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application code
COPY --chown=appuser:appuser . .

# Copy the entrypoint script that will fix permissions and switch user
COPY docker-entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# Create necessary directories and set permissions within the image
# The entrypoint will re-apply permissions on the mounted volume at runtime
RUN mkdir -p /app/logs && \
    chown -R appuser:appuser /app/logs

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

# Set the entrypoint to our permission-fixing script
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]

# Default command (this is passed as arguments to the entrypoint)
CMD ["python", "main.py"]

# Build arguments for version labeling
ARG BUILD_DATE
ARG VCS_REF
ARG VERSION

# Labels for image metadata
LABEL org.label-schema.build-date=$BUILD_DATE \
      org.label-schema.name="etsy-shop-monitor" \
      org.label-schema.description="Monitor and analyze your Etsy shop performance" \
      org.label-schema.url="https://github.com/yourusername/etsy-shop-monitor" \
      org.label-schema.vcs-ref=$VCS_REF \
      org.label-schema.vcs-url="https://github.com/yourusername/etsy-shop-monitor" \
      org.label-schema.vendor="Your Name" \
      org.label-schema.version=$VERSION \
      org.label-schema.schema-version="1.0"

# Usage:
# ------
# Build the image:
#   docker build -t etsy-shop-monitor:latest .
#
# Build with version info:
#   docker build \
#     --build-arg BUILD_DATE=$(date -u +'%Y-%m-%dT%H:%M:%SZ') \
#     --build-arg VCS_REF=$(git rev-parse --short HEAD) \
#     --build-arg VERSION=1.0.0 \
#     -t etsy-shop-monitor:1.0.0 .
#
# Run the container:
#   docker run -p 8000:8000 --env-file .env etsy-shop-monitor:latest
#
# Run with custom command:
#   docker run --env-file .env etsy-shop-monitor:latest python scripts/initial_auth.py