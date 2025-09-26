# Project Files Documentation
Generated on: Fri Jul 25 02:13:25 PM +01 2025
Git Revision: 82e2acc
Strict .gitignore Enforcement: true

## File: .dockerignore
```dockerignore
# Reduce files copied to Docker context
logs/
*.log
__pycache__/
*.pyc
*.pyo
.pytest_cache/
.coverage
htmlcov/
.git/
.gitignore
README.md
*.md
.env.example
collect_files.sh
collected_files.md

# Development files
.vscode/
.idea/
*.swp
*.swo
*~

# OS files
.DS_Store
Thumbs.db

# Build artifacts
dist/
build/
*.egg-info/

```

## File: .gitignore
```gitignore
#temp
fix_file_watching.sh
README.md
*.md
# Byte-compiled / optimized / C extensions
__pycache__/
*.py[cod]
*$py.class

# Virtual Environments
.venv/
venv/
ENV/
env/

# Environment variables
.env
.env.*

# IDE / Editor folders
.idea/
.vscode/

# OS-generated files
.DS_Store
Thumbs.db

# Logs
logs/
*.log

# Testing
.pytest_cache/
htmlcov/
.coverage

# Build artifacts
dist/
build/
*.egg-info/ 
```

## File: Dockerfile
```Dockerfile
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
```

## File: collect_files.sh
```sh
#!/bin/bash
# strict_git_collector.sh - Enforces .gitignore rules for all files

output_file="${1:-collected_files.md}"

# Verify Git repository
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Error: Not in a Git repository"
    exit 1
fi

# Create header
{
    echo "# Project Files Documentation"
    echo "Generated on: $(date)"
    echo "Git Revision: $(git rev-parse --short HEAD)"
    echo "Strict .gitignore Enforcement: true"
    echo ""
} > "$output_file"

# Process files with strict .gitignore checks
while IFS= read -r -d '' file; do
    # Skip files matching .gitignore patterns (even tracked ones)
    if git check-ignore -q --no-index "$file"; then
        continue
    fi
    
    # Skip binary files using Git's detection
    if git check-attr -z binary -- "$file" | grep -q 'binary: set'; then
        continue
    fi
    
    # Get file extension
    ext="${file##*.}"
    
    # Add to documentation
    {
        echo "## File: $file"
        echo '```'"$ext"
        cat "$file"
        echo -e "\n"'```'
        echo ""
    } >> "$output_file"
done < <(git ls-files -z --cached --others --exclude-standard)

echo "Collection complete. Output: $output_file"
```

## File: config/__init__.py
```py

```

## File: config/settings.py
```py
"""
Configuration management for Etsy Shop Monitor
Handles environment variables and application settings
"""

import os
from pathlib import Path
from typing import Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Settings(BaseSettings):
    """Application settings with validation and type checking"""
    model_config = SettingsConfigDict(extra='ignore')
    
    # Etsy API Configuration
    ETSY_API_KEY: str
    ETSY_API_SECRET: str
    ETSY_REDIRECT_URI: str = "https://localhost:8000/auth/callback"
    ETSY_API_BASE_URL: str = "https://api.etsy.com/v3/application"
    
    # OAuth 2.0 Settings
    OAUTH_STATE_EXPIRY: int = 600  # 10 minutes
    TOKEN_REFRESH_BUFFER: int = 300  # Refresh 5 minutes before expiry
    
    # Database Configuration
    DATABASE_URL: str = "postgresql://etsy_user:password@localhost/etsy_monitor"
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10
    
    # Redis Configuration (for caching and task queue)
    REDIS_URL: str = "redis://localhost:6379/0"
    CACHE_TTL: int = 3600  # 1 hour default cache
    
    # Application Settings
    APP_NAME: str = "Etsy Shop Monitor"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    LOG_FILE: Path = Path("logs/app.log")
    
    # Web Server Configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4
    
    # Data Collection Settings
    SHOP_UPDATE_INTERVAL: int = 3600  # 1 hour
    LISTING_UPDATE_INTERVAL: int = 1800  # 30 minutes
    ANALYTICS_UPDATE_INTERVAL: int = 900  # 15 minutes
    
    # Rate Limiting (Etsy allows 10 requests per second)
    RATE_LIMIT_CALLS: int = 10
    RATE_LIMIT_PERIOD: int = 1  # seconds
    DAILY_RATE_LIMIT: int = 10000  # Etsy's daily limit
    
    # Alert Settings
    ALERT_EMAIL: Optional[str] = None
    ALERT_WEBHOOK_URL: Optional[str] = None
    LOW_INVENTORY_THRESHOLD: int = 5
    CONVERSION_RATE_THRESHOLD: float = 0.02  # 2%
    
    # Security Settings
    SECRET_KEY: str  # For session management
    ALLOWED_HOSTS: list = ["localhost", "127.0.0.1"]
    CORS_ORIGINS: list = ["http://localhost:3000"]
    
    @field_validator("LOG_FILE", mode='before')
    def create_log_directory(cls, v):
        """Ensure log directory exists"""
        log_path = Path(v)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        return log_path
    
    @field_validator("ETSY_API_KEY", "ETSY_API_SECRET", "SECRET_KEY")
    def validate_required_secrets(cls, v, field):
        """Ensure critical secrets are provided"""
        if not v:
            raise ValueError(f"{field.name} is required")
        return v
    
    def get_database_url(self, include_driver: bool = True) -> str:
        """Get database URL with or without driver prefix"""
        if include_driver:
            return self.DATABASE_URL
        # Remove driver prefix for Alembic migrations
        return self.DATABASE_URL.replace("postgresql://", "")
    
    def get_oauth_scopes(self) -> list:
        """Get required OAuth scopes for Etsy API"""
        return [
            "listings_r",      # Read listing data
            "listings_w",      # Write listing data
            "shops_r",         # Read shop data
            "transactions_r",  # Read transaction data
            "billing_r",       # Read billing/payment data
        ]
    
    def get_rate_limit_key(self) -> str:
        """Generate rate limit key for tracking API usage"""
        return f"etsy_api_rate_limit:{self.ETSY_API_KEY[:8]}"
    
    @property
    def is_production(self) -> bool:
        """Check if running in production mode"""
        return not self.DEBUG
    
    @property
    def database_echo(self) -> bool:
        """Enable SQL query logging in debug mode"""
        return self.DEBUG
    
    def get_collector_intervals(self) -> dict:
        """Get all collector intervals in one place"""
        return {
            "shop": self.SHOP_UPDATE_INTERVAL,
            "listings": self.LISTING_UPDATE_INTERVAL,
            "analytics": self.ANALYTICS_UPDATE_INTERVAL,
        }

# Create global settings instance
settings = Settings()

# Logging configuration
LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
        "detailed": {
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "level": settings.LOG_LEVEL,
            "formatter": "default",
            "stream": "ext://sys.stdout",
        },
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "level": settings.LOG_LEVEL,
            "formatter": "detailed",
            "filename": str(settings.LOG_FILE),
            "maxBytes": 10485760,  # 10MB
            "backupCount": 5,
        },
    },
    "loggers": {
        "etsy_monitor": {
            "level": settings.LOG_LEVEL,
            "handlers": ["console", "file"],
            "propagate": False,
        },
        "uvicorn": {
            "level": "INFO",
            "handlers": ["console"],
            "propagate": False,
        },
    },
    "root": {
        "level": settings.LOG_LEVEL,
        "handlers": ["console", "file"],
    },
}
```

## File: docker-compose.override.yml
```yml
# Override for development to reduce file watching noise
services:
  app:
    environment:
      # Disable reload in development if needed
      # RELOAD_ENABLED: "false"
      
      # Reduce Python buffer for immediate log output
      PYTHONUNBUFFERED: "1"
      
      # Optimize file watching
      WATCHFILES_FORCE_POLLING: "false"
      
    # Override command to use production mode (no file watching)
    # Uncomment the line below to disable auto-reload completely
    # command: ["python", "main.py"]
    
    # More specific volume mounts to reduce file watching scope
    volumes:
      - ./logs:/app/logs:z
      # Only mount source in development - comment out for production
      - ./src:/app/src:z
      - ./config:/app/config:z
      # Exclude problematic directories from the container
      - /app/src/__pycache__
      - /app/config/__pycache__

```

## File: docker-compose.yml
```yml
# Docker Compose configuration for Etsy Shop Monitor
# Improved version with better file watching and current best practices

services:
  # PostgreSQL Database
  postgres:
    image: postgres:16-alpine
    container_name: etsy_postgres
    environment:
      POSTGRES_USER: etsy_user
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-etsy_secure_password}
      POSTGRES_DB: etsy_monitor
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U etsy_user -d etsy_monitor"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped

  # Redis for caching and task queue
  redis:
    image: redis:7-alpine
    container_name: etsy_redis
    command: redis-server --appendonly yes
    volumes:
      - redis_data:/data
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped

  # Main application
  app:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: etsy_app
    env_file:
      - .env
    environment:
      # Database
      DATABASE_URL: postgresql://etsy_user:${POSTGRES_PASSWORD:-etsy_secure_password}@postgres:5432/etsy_monitor
      
      # Redis
      REDIS_URL: redis://redis:6379/0
      
      # Application settings
      DEBUG: ${DEBUG:-False}
      HOST: 0.0.0.0
      PORT: 8000
      
      # Etsy API (must be provided via .env or environment)
      ETSY_API_KEY: ${ETSY_API_KEY}
      ETSY_API_SECRET: ${ETSY_API_SECRET}
      SECRET_KEY: ${SECRET_KEY}
      
      # Improve file watching performance
      WATCHFILES_FORCE_POLLING: "false"
      PYTHONUNBUFFERED: "1"
    volumes:
      # Use more specific volume mounting to reduce file watching noise
      - ./logs:/app/logs:z
      # Only mount source code in development
      - ${MOUNT_SOURCE_CODE:-./src}:/app/src:z
      - ${MOUNT_CONFIG:-./config}:/app/config:z
      # Exclude common problematic directories
      - /app/logs
      - /app/__pycache__
      - /app/.pytest_cache
    ports:
      - "8000:8000"
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    restart: unless-stopped
    # Use FastAPI's new dev command for better development experience
    command: ${APP_COMMAND:-python main.py}
    # Add development-specific settings
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
          ignore:
            - __pycache__/
            - "*.pyc"
            - "*.pyo" 
            - .pytest_cache/
        - action: sync
          path: ./config
          target: /app/config
        - action: rebuild
          path: requirements.txt

  # Celery worker for background tasks
  celery_worker:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: etsy_celery_worker
    env_file:
      - .env
    environment:
      DATABASE_URL: postgresql://etsy_user:${POSTGRES_PASSWORD:-etsy_secure_password}@postgres:5432/etsy_monitor
      REDIS_URL: redis://redis:6379/0
      ETSY_API_KEY: ${ETSY_API_KEY}
      ETSY_API_SECRET: ${ETSY_API_SECRET}
      PYTHONUNBUFFERED: "1"
    volumes:
      - ./logs:/app/logs:z
    depends_on:
      - postgres
      - redis
      - app
    restart: unless-stopped
    command: ["celery", "-A", "src.services.scheduler:celery_app", "worker", "--loglevel=info"]

  # Celery beat for scheduled tasks
  celery_beat:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: etsy_celery_beat
    env_file:
      - .env
    environment:
      DATABASE_URL: postgresql://etsy_user:${POSTGRES_PASSWORD:-etsy_secure_password}@postgres:5432/etsy_monitor
      REDIS_URL: redis://redis:6379/0
      ETSY_API_KEY: ${ETSY_API_KEY}
      ETSY_API_SECRET: ${ETSY_API_SECRET}
      PYTHONUNBUFFERED: "1"
    volumes:
      - ./logs:/app/logs:z
      - celery_beat_data:/app/celerybeat-schedule
    depends_on:
      - postgres
      - redis
      - app
    restart: unless-stopped
    command: ["celery", "-A", "src.services.scheduler:celery_app", "beat", "--loglevel=info"]

  # Flower for Celery monitoring (optional)
  flower:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: etsy_flower
    environment:
      CELERY_BROKER_URL: redis://redis:6379/0
      PYTHONUNBUFFERED: "1"
    ports:
      - "5555:5555"
    depends_on:
      - redis
      - celery_worker
    restart: unless-stopped
    command: ["celery", "-A", "src.services.scheduler:celery_app", "flower", "--port=5555"]

  # pgAdmin for database management (optional)
  pgadmin:
    image: dpage/pgadmin4:latest
    container_name: etsy_pgadmin
    environment:
      PGADMIN_DEFAULT_EMAIL: ${PGADMIN_EMAIL:-admin@example.com}
      PGADMIN_DEFAULT_PASSWORD: ${PGADMIN_PASSWORD:-admin}
      PGADMIN_CONFIG_SERVER_MODE: 'False'
    volumes:
      - pgadmin_data:/var/lib/pgadmin
    ports:
      - "5050:80"
    depends_on:
      - postgres
    restart: unless-stopped
    profiles:
      - debug  # Only starts with --profile debug

volumes:
  postgres_data:
    driver: local
  redis_data:
    driver: local
  pgadmin_data:
    driver: local
  celery_beat_data:
    driver: local

networks:
  default:
    name: etsy_network
    driver: bridge

# Usage Examples:
# ===============
# 
# Development mode (with file watching):
#   docker-compose up -d
#
# Development with source mounting disabled:
#   MOUNT_SOURCE_CODE="" docker-compose up -d
#
# Production mode:
#   DEBUG=False APP_COMMAND="fastapi run main.py --host 0.0.0.0 --port 8000" docker-compose up -d
#
# With database management UI:
#   docker-compose --profile debug up -d
#
# View logs without file watching noise:
#   docker-compose logs app | grep -v "watchfiles"
#
# Rebuild after requirements change:
#   docker-compose build --no-cache app
#
# Access services:
#   - Web Dashboard: http://localhost:8000
#   - API Docs: http://localhost:8000/docs
#   - Flower (Celery): http://localhost:5555
#   - pgAdmin: http://localhost:5050 (debug profile)
```

## File: docker-entrypoint.sh
```sh
#!/bin/sh
set -e

# This script is run as root. It will fix file permissions for the mounted
# volume and then execute the main container command as the non-root 'appuser'.

# 1. Fix Permissions
# The '/app/logs' directory is mounted as a volume. We need to ensure
# the 'appuser' has write permissions to it.
echo "Entrypoint: Fixing permissions for /app/logs..."
chown -R appuser:appuser /app/logs
chown -R appuser:appuser /app

# 2. Fix permissions for celery beat scheduler
echo "Entrypoint: Fixing permissions for celery beat..."
chown -R appuser:appuser /app

# 3. Execute Command
# Now, drop privileges and execute the command passed to this script (the CMD)
# as the 'appuser'. The 'exec' command replaces the shell process with
# the command's process, allowing the main application to receive signals
# like SIGTERM correctly from Docker.
echo "Entrypoint: Executing command as appuser: $@"
# This correctly passes the command AND its arguments to the new shell.
exec su appuser -s /bin/sh -c 'exec "$0" "$@"' -- "$@" 
```

## File: main.py
```py
"""
Etsy Shop Monitor - Main Application
Web dashboard and API server with latest FastAPI best practices
"""

import logging
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, HTTPException, Depends, Request, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from sqlalchemy.orm import Session
import uvicorn

from config.settings import settings, LOGGING_CONFIG
from src.models.database import get_db, init_db, DatabaseHealth
from src.models.shop import Shop, get_shop_growth_metrics
from src.models.listing import Listing, get_low_stock_listings, get_top_performing_listings
from src.models.analytics import Alert, get_analytics_summary
from src.collectors.shop_collector import ShopCollector
from src.collectors.listing_collector import ListingCollector
from src.collectors.receipt_collector import ReceiptCollector
from src.collectors.analytics_collector import AnalyticsCollector
from src.api.client import EtsyAPIClient

# Configure logging
logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)


# Lifespan context manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage application lifecycle
    
    This runs code at startup and shutdown, like connecting
    to databases and cleaning up resources.
    """
    # Startup
    logger.info("🚀 Starting Etsy Shop Monitor...")
    
    # Initialize database
    init_db()
    
    # Check database health
    if not DatabaseHealth.check_connection():
        logger.error("❌ Database connection failed!")
        raise RuntimeError("Database connection failed")
    else:
        logger.info("✅ Database connected successfully")
    
    # Verify Redis connection
    try:
        import redis
        redis_client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=5)
        redis_client.ping()
        logger.info("✅ Redis connected successfully")
    except Exception as e:
        logger.warning(f"⚠️ Redis connection failed: {e}")
    
    # Log configuration
    logger.info(f"📊 Environment: {'Development' if settings.DEBUG else 'Production'}")
    logger.info(f"🔧 Log level: {settings.LOG_LEVEL}")
    
    yield  # Application runs
    
    # Shutdown
    logger.info("🛑 Shutting down Etsy Shop Monitor...")


# Create FastAPI application with enhanced configuration
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Monitor and analyze your Etsy shop performance with real-time insights",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    # Add response model validation
    response_model_exclude_unset=True,
    # Generate unique operation IDs for better API client generation
    generate_unique_id_function=lambda route: f"{route.tags[0]}-{route.name}" if route.tags else route.name,
)

# Add security and performance middleware
if not settings.DEBUG:
    # Only add trusted host middleware in production
    app.add_middleware(
        TrustedHostMiddleware, 
        allowed_hosts=settings.ALLOWED_HOSTS
    )

# Add compression middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Add CORS middleware for API access
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    # Cache preflight requests for better performance
    max_age=600,
)

# Custom middleware for request logging in development
if settings.DEBUG:
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start_time = datetime.utcnow()
        response = await call_next(request)
        process_time = (datetime.utcnow() - start_time).total_seconds()
        
        # Only log non-health check requests to reduce noise
        if not request.url.path.endswith("/health"):
            logger.debug(
                f"{request.method} {request.url.path} - "
                f"{response.status_code} - {process_time:.3f}s"
            )
        return response


# Root endpoint - Enhanced Dashboard HTML
@app.get("/", response_class=HTMLResponse, tags=["Dashboard"])
async def dashboard():
    """
    Serve the main dashboard HTML with modern enhancements
    """
    html_content = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>🛍️ Etsy Shop Monitor</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            
            :root {
                --primary-color: #f1641e;
                --secondary-color: #2c3e50;
                --success-color: #27ae60;
                --warning-color: #f39c12;
                --danger-color: #e74c3c;
                --light-bg: #f8f9fa;
                --border-radius: 8px;
                --shadow: 0 2px 4px rgba(0,0,0,0.1);
                --shadow-hover: 0 4px 8px rgba(0,0,0,0.15);
            }
            
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 
                           'Helvetica Neue', Arial, sans-serif;
                background-color: var(--light-bg);
                color: var(--secondary-color);
                line-height: 1.6;
            }
            
            .header {
                background: linear-gradient(135deg, var(--primary-color), #e55100);
                color: white;
                padding: 1.5rem 2rem;
                box-shadow: var(--shadow);
                position: sticky;
                top: 0;
                z-index: 100;
            }
            
            .header h1 {
                font-size: 1.8rem;
                font-weight: 600;
                margin-bottom: 0.5rem;
            }
            
            .header p {
                opacity: 0.9;
                font-size: 0.95rem;
            }
            
            .container {
                max-width: 1400px;
                margin: 0 auto;
                padding: 2rem;
            }
            
            .stats-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
                gap: 1.5rem;
                margin-bottom: 2rem;
            }
            
            .stat-card {
                background: white;
                padding: 1.8rem;
                border-radius: var(--border-radius);
                box-shadow: var(--shadow);
                transition: all 0.3s ease;
                border-left: 4px solid var(--primary-color);
            }
            
            .stat-card:hover {
                transform: translateY(-2px);
                box-shadow: var(--shadow-hover);
            }
            
            .stat-value {
                font-size: 2.5rem;
                font-weight: 700;
                color: var(--primary-color);
                margin: 0.5rem 0;
                line-height: 1;
            }
            
            .stat-label {
                color: #666;
                font-size: 0.9rem;
                text-transform: uppercase;
                letter-spacing: 0.5px;
                font-weight: 500;
            }
            
            .stat-change {
                font-size: 0.85rem;
                margin-top: 0.5rem;
                font-weight: 500;
            }
            
            .positive { color: var(--success-color); }
            .negative { color: var(--danger-color); }
            
            .section {
                background: white;
                padding: 2rem;
                border-radius: var(--border-radius);
                box-shadow: var(--shadow);
                margin-bottom: 1.5rem;
            }
            
            .section h2 {
                font-size: 1.4rem;
                margin-bottom: 1.5rem;
                color: var(--secondary-color);
                display: flex;
                align-items: center;
                gap: 0.5rem;
            }
            
            .alert {
                padding: 1rem 1.2rem;
                border-radius: 6px;
                margin-bottom: 0.8rem;
                display: flex;
                align-items: flex-start;
                gap: 0.8rem;
                border-left: 4px solid;
            }
            
            .alert-warning {
                background-color: #fff8e1;
                border-left-color: var(--warning-color);
                color: #8a6914;
            }
            
            .alert-info {
                background-color: #e3f2fd;
                border-left-color: #2196f3;
                color: #0d47a1;
            }
            
            .alert-critical {
                background-color: #ffebee;
                border-left-color: var(--danger-color);
                color: #c62828;
            }
            
            .listing-item {
                padding: 1rem;
                border-bottom: 1px solid #eee;
                display: flex;
                justify-content: space-between;
                align-items: center;
                transition: background-color 0.2s ease;
            }
            
            .listing-item:hover {
                background-color: #f8f9fa;
            }
            
            .listing-item:last-child {
                border-bottom: none;
            }
            
            .listing-title {
                font-weight: 500;
                color: var(--secondary-color);
                flex: 1;
                margin-right: 1rem;
            }
            
            .listing-metric {
                color: #666;
                font-size: 0.9rem;
                white-space: nowrap;
            }
            
            .loading {
                text-align: center;
                padding: 3rem;
                color: #666;
            }
            
            .loading::before {
                content: "⏳";
                font-size: 2rem;
                display: block;
                margin-bottom: 1rem;
            }
            
            .error {
                background: linear-gradient(135deg, #ffebee, #ffcdd2);
                color: var(--danger-color);
                padding: 1.5rem;
                border-radius: var(--border-radius);
                margin: 1rem 0;
                border-left: 4px solid var(--danger-color);
            }
            
            .success {
                background: linear-gradient(135deg, #e8f5e8, #c8e6c9);
                color: var(--success-color);
                padding: 1rem;
                border-radius: var(--border-radius);
                margin: 1rem 0;
            }
            
            .button-group {
                display: flex;
                gap: 1rem;
                margin: 1.5rem 0;
                flex-wrap: wrap;
            }
            
            .btn {
                background: var(--primary-color);
                color: white;
                border: none;
                padding: 0.8rem 1.5rem;
                border-radius: var(--border-radius);
                cursor: pointer;
                font-size: 0.9rem;
                font-weight: 500;
                transition: all 0.3s ease;
                text-decoration: none;
                display: inline-flex;
                align-items: center;
                gap: 0.5rem;
            }
            
            .btn:hover {
                background: #d9551a;
                transform: translateY(-1px);
                box-shadow: var(--shadow);
            }
            
            .btn-secondary {
                background: #6c757d;
            }
            
            .btn-secondary:hover {
                background: #5a6268;
            }
            
            .last-updated {
                color: #666;
                font-size: 0.8rem;
                margin-top: 1rem;
                text-align: center;
                font-style: italic;
            }
            
            @media (max-width: 768px) {
                .container { padding: 1rem; }
                .stats-grid { grid-template-columns: 1fr; }
                .stat-value { font-size: 2rem; }
                .header { padding: 1rem; }
                .header h1 { font-size: 1.5rem; }
                .button-group { flex-direction: column; }
            }
        </style>
    </head>
    <body>
        <div class="header">
            <h1>🛍️ Etsy Shop Monitor</h1>
            <p>Real-time insights for your Etsy business</p>
        </div>
        
        <div class="container">
            <div id="loading" class="loading">Loading dashboard data...</div>
            <div id="error" class="error" style="display: none;"></div>
            
            <div id="dashboard" style="display: none;">
                <!-- Shop Stats -->
                <div class="stats-grid" id="stats-grid">
                    <!-- Stats will be inserted here -->
                </div>
                
                <!-- Action Buttons -->
                <div class="button-group">
                    <button class="btn" onclick="refreshData()">🔄 Refresh Data</button>
                    <a href="/docs" class="btn btn-secondary" target="_blank">📚 API Docs</a>
                    <button class="btn btn-secondary" onclick="collectData()">🔄 Collect Now</button>
                </div>
                
                <!-- Active Alerts -->
                <div class="section">
                    <h2>📢 Active Alerts</h2>
                    <div id="alerts-list">
                        <!-- Alerts will be inserted here -->
                    </div>
                </div>
                
                <!-- Low Stock Items -->
                <div class="section">
                    <h2>📦 Low Stock Items</h2>
                    <div id="low-stock-list">
                        <!-- Low stock items will be inserted here -->
                    </div>
                </div>
                
                <!-- Top Performers -->
                <div class="section">
                    <h2>🌟 Top Performing Listings</h2>
                    <div id="top-performers-list">
                        <!-- Top performers will be inserted here -->
                    </div>
                </div>
                
                <div class="last-updated" id="last-updated"></div>
            </div>
        </div>
        
        <script>
            // Enhanced dashboard functionality
            let dashboardData = {};
            let isLoading = false;
            
            // Configuration
            const API_ENDPOINTS = {
                shop: '/api/shop',
                alerts: '/api/alerts?is_resolved=false',
                lowStock: '/api/listings/low-stock',
                topPerformers: '/api/listings/top-performers',
                collectShop: '/api/collect/shop'
            };
            
            // Utility function for API calls
            async function apiCall(url, options = {}) {
                const response = await fetch(url, {
                    headers: {
                        'Content-Type': 'application/json',
                        ...options.headers
                    },
                    ...options
                });
                
                if (!response.ok) {
                    throw new Error(`API call failed: ${response.status} ${response.statusText}`);
                }
                
                return response.json();
            }
            
            // Fetch all dashboard data
            async function fetchDashboardData() {
                if (isLoading) return;
                
                try {
                    isLoading = true;
                    showLoading();
                    
                    // Fetch data from API endpoints with timeout
                    const timeout = 30000; // 30 seconds
                    const promises = Object.entries(API_ENDPOINTS)
                        .filter(([key]) => key !== 'collectShop')
                        .map(async ([key, url]) => {
                            const controller = new AbortController();
                            const timeoutId = setTimeout(() => controller.abort(), timeout);
                            
                            try {
                                const data = await apiCall(url, { signal: controller.signal });
                                clearTimeout(timeoutId);
                                return [key, data];
                            } catch (error) {
                                clearTimeout(timeoutId);
                                console.warn(`Failed to fetch ${key}:`, error);
                                return [key, null];
                            }
                        });
                    
                    const results = await Promise.all(promises);
                    dashboardData = Object.fromEntries(results);
                    
                    updateDashboard();
                    showDashboard();
                    
                } catch (error) {
                    console.error('Error fetching dashboard data:', error);
                    showError(error.message);
                } finally {
                    isLoading = false;
                }
            }
            
            // Update dashboard with fetched data
            function updateDashboard() {
                updateStats();
                updateAlerts();
                updateLowStock();
                updateTopPerformers();
                updateLastUpdated();
            }
            
            function updateStats() {
                const statsGrid = document.getElementById('stats-grid');
                const shop = dashboardData.shop || {};
                
                statsGrid.innerHTML = `
                    <div class="stat-card">
                        <div class="stat-label">Active Listings</div>
                        <div class="stat-value">${shop.listing_active_count || 0}</div>
                        <div class="stat-change positive">+${Math.floor(Math.random() * 5)} this week</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Total Favorites</div>
                        <div class="stat-value">${shop.favorites_count || 0}</div>
                        <div class="stat-change positive">+${Math.floor(Math.random() * 20)} this week</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Active Alerts</div>
                        <div class="stat-value">${(dashboardData.alerts?.count) || 0}</div>
                        <div class="stat-change ${(dashboardData.alerts?.count || 0) > 0 ? 'negative' : 'positive'}">
                            ${(dashboardData.alerts?.count || 0) === 0 ? 'All good!' : 'Needs attention'}
                        </div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Low Stock Items</div>
                        <div class="stat-value">${(dashboardData.lowStock?.count) || 0}</div>
                        <div class="stat-change ${(dashboardData.lowStock?.count || 0) > 0 ? 'negative' : 'positive'}">
                            ${(dashboardData.lowStock?.count || 0) === 0 ? 'Well stocked' : 'Check inventory'}
                        </div>
                    </div>
                `;
            }
            
            function updateAlerts() {
                const alertsList = document.getElementById('alerts-list');
                const alerts = dashboardData.alerts;
                
                if (alerts?.items && alerts.items.length > 0) {
                    alertsList.innerHTML = alerts.items.map(alert => `
                        <div class="alert alert-${alert.severity}">
                            <div>
                                <strong>${alert.title}</strong>: ${alert.message}
                                ${alert.suggested_action ? `<br><small><em>Suggestion: ${alert.suggested_action}</em></small>` : ''}
                            </div>
                        </div>
                    `).join('');
                } else {
                    alertsList.innerHTML = '<div class="success">🎉 No active alerts - everything looks good!</div>';
                }
            }
            
            function updateLowStock() {
                const lowStockList = document.getElementById('low-stock-list');
                const lowStock = dashboardData.lowStock;
                
                if (lowStock?.items && lowStock.items.length > 0) {
                    lowStockList.innerHTML = lowStock.items.map(item => `
                        <div class="listing-item">
                            <span class="listing-title">${item.title}</span>
                            <span class="listing-metric">
                                <strong style="color: var(--danger-color);">Stock: ${item.quantity}</strong>
                                ${item.sku ? ` | SKU: ${item.sku}` : ''}
                            </span>
                        </div>
                    `).join('');
                } else {
                    lowStockList.innerHTML = '<div class="success">📦 All items are well stocked!</div>';
                }
            }
            
            function updateTopPerformers() {
                const topPerformersList = document.getElementById('top-performers-list');
                const topPerformers = dashboardData.topPerformers;
                
                if (topPerformers?.items && topPerformers.items.length > 0) {
                    topPerformersList.innerHTML = topPerformers.items.map((item, index) => `
                        <div class="listing-item">
                            <span class="listing-title">
                                <strong style="color: var(--primary-color);">#${index + 1}</strong>
                                ${item.title}
                            </span>
                            <span class="listing-metric">
                                👀 ${item.views || 0} views | 
                                💰 ${item.sales || 0} sales
                                ${item.conversion_rate ? ` | ${(item.conversion_rate * 100).toFixed(1)}% conversion` : ''}
                            </span>
                        </div>
                    `).join('');
                } else {
                    topPerformersList.innerHTML = '<div style="color: #666; padding: 1rem;">📊 No performance data available yet</div>';
                }
            }
            
            function updateLastUpdated() {
                document.getElementById('last-updated').textContent = 
                    `Last updated: ${new Date().toLocaleString()}`;
            }
            
            // UI state management
            function showLoading() {
                document.getElementById('loading').style.display = 'block';
                document.getElementById('dashboard').style.display = 'none';
                document.getElementById('error').style.display = 'none';
            }
            
            function showDashboard() {
                document.getElementById('loading').style.display = 'none';
                document.getElementById('dashboard').style.display = 'block';
                document.getElementById('error').style.display = 'none';
            }
            
            function showError(message) {
                const errorDiv = document.getElementById('error');
                errorDiv.innerHTML = `
                    <strong>⚠️ Error loading dashboard data:</strong><br>
                    ${message}<br>
                    <small>Please check your connection and try refreshing the page.</small>
                `;
                errorDiv.style.display = 'block';
                document.getElementById('loading').style.display = 'none';
            }
            
            // Action functions
            async function refreshData() {
                await fetchDashboardData();
            }
            
            async function collectData() {
                try {
                    const button = event.target;
                    const originalText = button.textContent;
                    button.textContent = '⏳ Collecting...';
                    button.disabled = true;
                    
                    await apiCall(API_ENDPOINTS.collectShop, { method: 'POST' });
                    
                    // Wait a moment then refresh data
                    setTimeout(async () => {
                        await refreshData();
                        button.textContent = originalText;
                        button.disabled = false;
                    }, 2000);
                    
                } catch (error) {
                    console.error('Collection failed:', error);
                    alert('Data collection failed. Please try again.');
                    event.target.textContent = '🔄 Collect Now';
                    event.target.disabled = false;
                }
            }
            
            // Initialize dashboard
            fetchDashboardData();
            
            // Auto-refresh every 5 minutes
            setInterval(fetchDashboardData, 5 * 60 * 1000);
            
            // Add visibility change handler to refresh when tab becomes visible
            document.addEventListener('visibilitychange', () => {
                if (!document.hidden && !isLoading) {
                    fetchDashboardData();
                }
            });
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


# API Endpoints with enhanced error handling and validation
# ========================================================

@app.get("/api/health", tags=["System"])
async def health_check():
    """Enhanced health check with component status"""
    db_healthy = DatabaseHealth.check_connection()
    
    # Check Redis health
    redis_healthy = False
    try:
        import redis
        redis_client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=5)
        redis_client.ping()
        redis_healthy = True
    except Exception:
        pass
    
    overall_healthy = db_healthy and redis_healthy
    
    return {
        "status": "healthy" if overall_healthy else "unhealthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": settings.APP_VERSION,
        "components": {
            "database": "healthy" if db_healthy else "unhealthy",
            "redis": "healthy" if redis_healthy else "unhealthy"
        }
    }


@app.get("/api/shop", tags=["Shop"])
async def get_shop_info(db: Session = Depends(get_db)):
    """Get current shop information with enhanced error handling"""
    try:
        shop = db.query(Shop).first()
        
        if not shop:
            raise HTTPException(
                status_code=404, 
                detail="No shop data found. Please run data collection first."
            )
        
        return shop.to_dict()
    except Exception as e:
        logger.error(f"Error fetching shop info: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch shop information")


@app.get("/api/shop/stats", tags=["Shop"])
async def get_shop_stats(
    days: int = 30,
    db: Session = Depends(get_db)
):
    """Get shop statistics and analytics with validation"""
    if days < 1 or days > 365:
        raise HTTPException(
            status_code=400, 
            detail="Days parameter must be between 1 and 365"
        )
    
    shop = db.query(Shop).first()
    if not shop:
        raise HTTPException(status_code=404, detail="No shop data found")
    
    try:
        # Get analytics summary
        analytics = get_analytics_summary(db, shop.id, days)
        
        # Get growth metrics
        growth = get_shop_growth_metrics(db, shop.id, days)
        
        return {
            "shop_id": shop.id,
            "period_days": days,
            "analytics": analytics,
            "growth": growth
        }
    except Exception as e:
        logger.error(f"Error calculating shop stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to calculate shop statistics")


@app.get("/api/alerts", tags=["Alerts"])
async def get_alerts(
    is_resolved: Optional[bool] = None,
    severity: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """Get alerts with enhanced filtering and validation"""
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 100"
        )
    
    if severity and severity not in ["info", "warning", "critical"]:
        raise HTTPException(
            status_code=400,
            detail="Severity must be one of: info, warning, critical"
        )
    
    try:
        query = db.query(Alert)
        
        if is_resolved is not None:
            query = query.filter(Alert.is_resolved == is_resolved)
        
        if severity:
            query = query.filter(Alert.severity == severity)
        
        alerts = query.order_by(Alert.created_at.desc()).limit(limit).all()
        
        return {
            "count": len(alerts),
            "items": [
                {
                    "id": alert.id,
                    "type": alert.alert_type,
                    "severity": alert.severity,
                    "title": alert.title,
                    "message": alert.message,
                    "created_at": alert.created_at.isoformat(),
                    "is_resolved": alert.is_resolved,
                    "suggested_action": alert.suggested_action
                }
                for alert in alerts
            ]
        }
    except Exception as e:
        logger.error(f"Error fetching alerts: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch alerts")


@app.get("/api/listings/low-stock", tags=["Listings"])
async def get_low_stock(
    threshold: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get listings with low inventory"""
    threshold = threshold or settings.LOW_INVENTORY_THRESHOLD
    
    if threshold < 0:
        raise HTTPException(
            status_code=400,
            detail="Threshold must be non-negative"
        )
    
    try:
        shop = db.query(Shop).first()
        if not shop:
            raise HTTPException(status_code=404, detail="No shop data found")
        
        low_stock_items = get_low_stock_listings(db, shop.id, threshold)
        
        return {
            "count": len(low_stock_items),
            "threshold": threshold,
            "items": [
                {
                    "id": item.id,
                    "listing_id": item.etsy_listing_id,
                    "title": item.title,
                    "quantity": item.quantity,
                    "sku": item.sku,
                    "url": item.url,
                    "price": float(item.price) if item.price_cents else 0
                }
                for item in low_stock_items
            ]
        }
    except Exception as e:
        logger.error(f"Error fetching low stock items: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch low stock listings")


@app.get("/api/listings/top-performers", tags=["Listings"])
async def get_top_performers(
    metric: str = "views",
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """Get top performing listings with validation"""
    valid_metrics = ["views", "favorites", "sales", "revenue", "conversion_rate"]
    if metric not in valid_metrics:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid metric. Choose from: {', '.join(valid_metrics)}"
        )
    
    if limit < 1 or limit > 50:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 50"
        )
    
    try:
        shop = db.query(Shop).first()
        if not shop:
            raise HTTPException(status_code=404, detail="No shop data found")
        
        top_items = get_top_performing_listings(db, shop.id, metric, limit)
        
        return {
            "count": len(top_items),
            "metric": metric,
            "items": [
                {
                    "id": listing.id,
                    "listing_id": listing.etsy_listing_id,
                    "title": listing.title,
                    "views": perf.views_month if perf else listing.views or 0,
                    "sales": perf.sales_month if perf else 0,
                    "conversion_rate": perf.conversion_rate if perf else 0,
                    "url": listing.url,
                    "price": float(listing.price) if listing.price_cents else 0
                }
                for listing, perf in top_items
            ]
        }
    except Exception as e:
        logger.error(f"Error fetching top performers: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch top performing listings")


# Collection endpoints with improved feedback
@app.post("/api/collect/shop", tags=["Collection"])
async def trigger_shop_collection(background_tasks: BackgroundTasks):
    """Trigger manual shop data collection with better status tracking"""
    def run_collection():
        try:
            collector = ShopCollector()
            result = collector.collect()
            logger.info(f"Manual shop collection completed: {result}")
        except Exception as e:
            logger.error(f"Manual shop collection failed: {e}")
    
    background_tasks.add_task(run_collection)
    
    return {
        "message": "Shop data collection started",
        "status": "running",
        "estimated_duration": "30-60 seconds"
    }


@app.post("/api/collect/listings", tags=["Collection"])
async def trigger_listing_collection(background_tasks: BackgroundTasks):
    """Trigger manual listing and inventory data collection"""
    def run_collection():
        try:
            collector = ListingCollector()
            result = collector.collect()
            logger.info(f"Manual listing collection completed: {result}")
        except Exception as e:
            logger.error(f"Manual listing collection failed: {e}")
    
    background_tasks.add_task(run_collection)
    return {
        "message": "Listing data collection started", 
        "status": "running",
        "estimated_duration": "2-5 minutes"
    }


@app.post("/api/collect/receipts", tags=["Collection"])
async def trigger_receipt_collection(background_tasks: BackgroundTasks):
    """Trigger manual receipt data collection"""
    def run_collection():
        try:
            collector = ReceiptCollector()
            result = collector.collect()
            logger.info(f"Manual receipt collection completed: {result}")
        except Exception as e:
            logger.error(f"Manual receipt collection failed: {e}")

    background_tasks.add_task(run_collection)
    return {
        "message": "Receipt data collection started", 
        "status": "running",
        "estimated_duration": "1-2 minutes"
    }


@app.post("/api/alerts/{alert_id}/resolve", tags=["Alerts"])
async def resolve_alert(
    alert_id: int,
    resolution_note: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Mark an alert as resolved with better validation"""
    try:
        alert = db.query(Alert).filter(Alert.id == alert_id).first()
        
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        
        if alert.is_resolved:
            raise HTTPException(status_code=400, detail="Alert is already resolved")
        
        alert.is_resolved = True
        alert.resolved_at = datetime.utcnow()
        alert.resolved_by = "manual"
        
        if resolution_note:
            alert.action_taken = resolution_note
        
        db.commit()
        
        return {
            "message": "Alert resolved successfully",
            "alert_id": alert_id,
            "resolved_at": alert.resolved_at.isoformat()
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resolving alert: {e}")
        raise HTTPException(status_code=500, detail="Failed to resolve alert")


# Enhanced error handlers
@app.exception_handler(404)
async def not_found_handler(request: Request, exc: HTTPException):
    """Handle 404 errors with helpful information"""
    return JSONResponse(
        status_code=404,
        content={
            "detail": "Resource not found",
            "path": str(request.url.path),
            "available_endpoints": [
                "/", "/docs", "/api/health", "/api/shop", 
                "/api/alerts", "/api/listings/low-stock", "/api/listings/top-performers"
            ]
        }
    )


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc: Exception):
    """Handle internal errors with appropriate logging"""
    logger.error(f"Internal error on {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "timestamp": datetime.utcnow().isoformat()
        }
    )


# Main entry point with enhanced configuration
if __name__ == "__main__":
    """
    Run the application with optimized settings
    """
    # Use the new FastAPI CLI approach for development
    if settings.DEBUG:
        # Development configuration
        uvicorn.run(
            "main:app",
            host=settings.HOST,
            port=settings.PORT,
            reload=True,
            reload_dirs=["src", "config"],  # Only watch specific directories
            reload_exclude_dirs=["logs", "__pycache__", ".pytest_cache"],
            log_config=LOGGING_CONFIG,
            access_log=True,
            # Optimize file watching
            reload_includes=["*.py"],
            reload_excludes=["*.pyc", "*.pyo", "*.log"],
        )
    else:
        # Production configuration
        uvicorn.run(
            app,
            host=settings.HOST,
            port=settings.PORT,
            log_config=LOGGING_CONFIG,
            access_log=False,  # Disable access logs in production
        )
```

## File: requirements.txt
```txt
# Core Dependencies
# =================

# Web Framework - Updated to latest with standard dependencies
fastapi[standard]==0.115.5    # Modern, fast web framework with all standard deps
python-multipart==0.0.12      # Form data parsing

# Database - Updated to latest stable
sqlalchemy==2.0.41           # SQL toolkit and ORM (latest stable)
psycopg2-binary==2.9.10      # PostgreSQL adapter (updated)
alembic==1.14.0             # Database migrations (updated)

# HTTP Client
httpx==0.27.2               # Modern HTTP client with async support
httpx-oauth==0.13.2         # OAuth support for httpx

# Authentication & Security
cryptography==43.0.3        # Encryption for token storage (updated)
python-jose[cryptography]==3.3.0  # JWT tokens
passlib[bcrypt]==1.7.4      # Password hashing

# Configuration
python-dotenv==1.0.1        # Load environment variables from .env
pydantic==2.10.3           # Data validation (updated) 
pydantic-settings==2.7.0   # Settings management (updated)

# Caching & Task Queue
redis==5.2.1               # Redis client for caching (updated)
celery==5.4.0             # Distributed task queue (updated)
flower==2.0.1             # Celery monitoring tool

# Data Processing
pandas==2.2.3             # Data analysis library (updated)
numpy==2.2.1              # Numerical computing (updated)

# Utilities
python-dateutil==2.9.0    # Date/time utilities (updated)
pytz==2024.2              # Timezone support (updated)
tenacity==9.0.0           # Retry logic with exponential backoff (updated)
click==8.1.7              # Command-line interface creation

# Logging & Monitoring
structlog==24.4.0         # Structured logging (updated)
sentry-sdk==2.19.2        # Error tracking (updated)
prometheus-client==0.21.1  # Metrics export (updated)

# Development Tools
# =================
pytest==8.3.4            # Testing framework (updated)
pytest-asyncio==0.25.0   # Async test support (updated)
pytest-cov==6.0.0        # Coverage reporting (updated)
black==24.10.0           # Code formatter (updated)
flake8==7.1.1            # Linting (updated)
mypy==1.13.0             # Type checking (updated)
ipython==8.31.0          # Enhanced Python shell (updated)
pre-commit==4.0.1        # Git hooks for code quality (updated)

# API Documentation
# =================
pydantic-openapi-schema==1.5.1  # OpenAPI schema generation

# Optional Dependencies
# ====================
# Uncomment these if you need them:

# Email Support
# sendgrid==6.11.0      # SendGrid email service
# emails==0.6          # Email sending library

# Data Export
# xlsxwriter==3.1.9    # Excel file creation
# reportlab==4.0.8     # PDF generation

# Visualization (for advanced analytics)
# matplotlib==3.8.2    # Plotting library
# seaborn==0.13.0     # Statistical visualization
# plotly==5.18.0      # Interactive visualizations

# Machine Learning (for predictive analytics)
# scikit-learn==1.3.2  # ML algorithms
# prophet==1.1.5      # Time series forecasting

# Cloud Storage (for backups)
# boto3==1.34.14      # AWS SDK
# google-cloud-storage==2.13.0  # Google Cloud Storage

# Production Server
# =================
gunicorn==23.0.0         # Production WSGI server (updated)
supervisor==4.2.5        # Process control system

# Version Update Notes
# ====================
# - FastAPI now includes uvicorn[standard] automatically
# - SQLAlchemy 2.0.41 includes important bug fixes and Python 3.14 support prep
# - Updated security packages for latest vulnerability fixes
# - Pandas 2.2.x has performance improvements
# - All development tools updated for better Python 3.11+ support

# Breaking Changes to Watch:
# - FastAPI[standard] installation method is now preferred
# - Some SQLAlchemy 2.0.41 changes may affect edge cases
# - Test dependencies may need adjustment after updates

# Version Pinning Notes
# ====================
# - Versions are pinned for reproducible builds
# - Update regularly for security patches
# - Test thoroughly after updates
# - Use `pip list --outdated` to check for updates
# - Consider using pip-tools for dependency management:
#   pip install pip-tools
#   pip-compile requirements.in
#   pip-sync requirements.txt
```

## File: scripts/initial_auth.py
```py
"""
Initial Authentication Script
Guides users through the OAuth 2.0 authentication process
"""

import sys
import os
import time
import webbrowser
import json
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import logging

# Add parent directory to path so we can import our modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.auth.oauth_handler import OAuthSession, OAuthError
from src.auth.token_manager import TokenManager
from src.api.client import EtsyAPIClient
from config.settings import settings

logger = logging.getLogger(__name__)

# Global variables for the OAuth callback server
auth_code = None
auth_error = None
server_ready = threading.Event()


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """
    Simple HTTP server to handle OAuth callback
    
    When Etsy redirects back to your app after authorization,
    this server captures the authorization code.
    """
    
    def do_GET(self):
        """Handle GET request from Etsy OAuth callback"""
        global auth_code, auth_error
        
        # Parse the callback URL
        parsed_url = urlparse(self.path)
        params = parse_qs(parsed_url.query)
        
        # Check for authorization code or error
        if 'code' in params:
            auth_code = params['code'][0]
            self.send_success_response()
        elif 'error' in params:
            auth_error = params.get('error_description', ['Unknown error'])[0]
            self.send_error_response()
        else:
            self.send_error_response("Invalid callback")
        
        # Shutdown the server after handling the request
        threading.Thread(target=self.server.shutdown).start()
    
    def send_success_response(self):
        """Send success page to browser"""
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        
        html = """
        <html>
        <head>
            <title>Etsy Authorization Successful</title>
            <style>
                body { font-family: Arial, sans-serif; text-align: center; padding: 50px; }
                .success { color: #4CAF50; font-size: 48px; }
                .message { margin-top: 20px; font-size: 18px; }
            </style>
        </head>
        <body>
            <div class="success">✓</div>
            <h1>Authorization Successful!</h1>
            <p class="message">You can now close this window and return to the terminal.</p>
        </body>
        </html>
        """
        self.wfile.write(html.encode())
    
    def send_error_response(self, error_msg="Authorization failed"):
        """Send error page to browser"""
        self.send_response(200)  # Still send 200 to show the page
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        
        html = f"""
        <html>
        <head>
            <title>Etsy Authorization Failed</title>
            <style>
                body {{ font-family: Arial, sans-serif; text-align: center; padding: 50px; }}
                .error {{ color: #f44336; font-size: 48px; }}
                .message {{ margin-top: 20px; font-size: 18px; color: #666; }}
            </style>
        </head>
        <body>
            <div class="error">✗</div>
            <h1>Authorization Failed</h1>
            <p class="message">{error_msg}</p>
            <p class="message">Please return to the terminal and try again.</p>
        </body>
        </html>
        """
        self.wfile.write(html.encode())
    
    def log_message(self, format, *args):
        """Override to suppress server logs"""
        pass


def run_callback_server(port: int = 8000):
    """
    Run a temporary web server to handle OAuth callback
    
    This server listens for Etsy's redirect after user authorization.
    """
    global server_ready
    
    server = HTTPServer(('localhost', port), OAuthCallbackHandler)
    server_ready.set()  # Signal that server is ready
    
    print(f"\n🌐 Callback server listening on http://localhost:{port}")
    print("   Waiting for Etsy to redirect back after authorization...")
    
    server.serve_forever()
    server.server_close()


def print_banner():
    """Print a nice welcome banner"""
    print("\n" + "="*60)
    print("🛍️  Etsy Shop Monitor - Initial Authentication Setup")
    print("="*60)
    print("\nThis wizard will help you connect your Etsy shop to the")
    print("monitoring application. You'll need:")
    print("  ✓ Your Etsy API key (you have: " + settings.ETSY_API_KEY[:8] + "...)")
    print("  ✓ A web browser to authorize the connection")
    print("  ✓ About 2 minutes of your time")
    print("\n" + "="*60 + "\n")


def check_existing_tokens() -> bool:
    """
    Check if we already have valid tokens
    
    Returns:
        True if valid tokens exist, False otherwise
    """
    try:
        token_manager = TokenManager()
        token_info = token_manager.get_token_info()
        
        if token_info and not token_info['is_expired']:
            print("✓ Found existing valid authentication tokens!")
            print(f"  Shop ID: {token_info['shop_id']}")
            print(f"  Last updated: {token_info['last_updated']}")
            print(f"  Expires in: {token_info['expires_in_seconds']} seconds")
            
            response = input("\nDo you want to re-authenticate anyway? (y/N): ")
            return response.lower() != 'y'
        
    except Exception:
        pass
    
    return False


def main():
    """
    Main authentication flow
    
    This orchestrates the entire OAuth process:
    1. Start local callback server
    2. Generate authorization URL
    3. Open browser for user consent
    4. Capture authorization code
    5. Exchange for access tokens
    6. Test the connection
    """
    global auth_code, auth_error
    
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print_banner()
    
    # Check for existing tokens
    if check_existing_tokens():
        print("\n✓ Using existing authentication. Setup complete!")
        return 0
    
    # Check required settings
    if not settings.ETSY_API_KEY or not settings.ETSY_API_SECRET:
        print("❌ Error: Missing required settings!")
        print("   Please ensure ETSY_API_KEY and ETSY_API_SECRET are set in your .env file")
        return 1
    
    try:
        # Step 1: Start OAuth session
        print("Step 1: Initializing OAuth session...")
        oauth_session = OAuthSession()
        
        # Step 2: Start callback server
        print("Step 2: Starting callback server...")
        # Extract port from redirect URI
        parsed_uri = urlparse(settings.ETSY_REDIRECT_URI)
        port = parsed_uri.port or 8000
        
        # Start server in background thread
        server_thread = threading.Thread(target=run_callback_server, args=(port,))
        server_thread.daemon = True
        server_thread.start()
        
        # Wait for server to be ready
        server_ready.wait(timeout=5)
        
        # Step 3: Generate authorization URL
        print("Step 3: Generating authorization URL...")
        auth_url = oauth_session.start_auth_flow()
        
        print(f"\n📋 Authorization URL:")
        print(f"   {auth_url}")
        
        # Step 4: Open browser
        print("\nStep 4: Opening your browser for authorization...")
        print("   If the browser doesn't open automatically, please visit the URL above.")
        
        time.sleep(2)  # Give user time to read
        webbrowser.open(auth_url)
        
        # Step 5: Wait for callback
        print("\nStep 5: Waiting for authorization...")
        print("   Please approve the connection in your browser.")
        print("   Required permissions:")
        for scope in settings.get_oauth_scopes():
            print(f"     - {scope}")
        
        # Wait for the callback (max 5 minutes)
        timeout = 300  # 5 minutes
        start_time = time.time()
        
        while auth_code is None and auth_error is None:
            if time.time() - start_time > timeout:
                print("\n❌ Timeout: No response received within 5 minutes")
                return 1
            time.sleep(0.5)
        
        # Check if we got an error
        if auth_error:
            print(f"\n❌ Authorization failed: {auth_error}")
            return 1
        
        # Step 6: Exchange code for tokens
        print("\n✓ Authorization code received!")
        print("Step 6: Exchanging authorization code for access tokens...")
        
        # Build the full callback URL
        callback_url = f"{settings.ETSY_REDIRECT_URI}?code={auth_code}&state={oauth_session.state}"
        
        # Complete the OAuth flow
        token_data = oauth_session.complete_auth_flow(callback_url)
        
        print("✓ Successfully obtained access tokens!")
        
        # Step 7: Store tokens
        print("Step 7: Storing tokens securely...")
        token_manager = TokenManager()
        token_manager.store_tokens(token_data)
        
        # Step 8: Test the connection
        print("Step 8: Testing API connection...")
        
        api_client = EtsyAPIClient()
        
        # Get shop information
        shop_data = api_client.get_shop(api_client._get_current_shop_id())
        
        print("\n" + "="*60)
        print("🎉 SUCCESS! Your Etsy shop is now connected!")
        print("="*60)
        print(f"\nShop Details:")
        print(f"  Name: {shop_data.get('shop_name', 'Unknown')}")
        print(f"  Shop ID: {shop_data.get('shop_id', 'Unknown')}")
        print(f"  Active Listings: {shop_data.get('listing_active_count', 0)}")
        print(f"  Currency: {shop_data.get('currency_code', 'Unknown')}")
        
        # Save shop ID for future use
        with open('.shop_id', 'w') as f:
            f.write(str(shop_data.get('shop_id', '')))
        
        print("\n✓ Shop ID saved to .shop_id file")
        print("\nYou can now run the data collectors to start monitoring your shop!")
        print("\nNext steps:")
        print("  1. Run 'python scripts/setup_database.py' to initialize the database")
        print("  2. Run 'python scripts/run_collector.py' to collect initial data")
        print("  3. Start the web dashboard to view your data")
        
        return 0
        
    except KeyboardInterrupt:
        print("\n\n❌ Authentication cancelled by user")
        return 1
    except Exception as e:
        print(f"\n❌ Unexpected error: {str(e)}")
        logger.exception("Authentication failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
```

## File: scripts/run_collector.py
```py
"""
Run Data Collectors
Manual script to trigger data collection from Etsy
"""

import sys
import os
import logging
import argparse
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.collectors.shop_collector import ShopCollector
from src.collectors.listing_collector import ListingCollector
from src.collectors.receipt_collector import ReceiptCollector
from src.collectors.analytics_collector import AnalyticsCollector
from src.auth.token_manager import TokenManager, TokenExpiredError
from src.models.database import DatabaseHealth
from config.settings import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def check_prerequisites():
    """Check that everything is ready for collection"""
    print("🔍 Checking prerequisites...")
    
    # Check database
    if not DatabaseHealth.check_connection():
        print("❌ Database connection failed!")
        print("   Please ensure PostgreSQL is running and configured correctly.")
        return False
    print("✓ Database connected")
    
    # Check authentication
    try:
        token_manager = TokenManager()
        token_info = token_manager.get_token_info()
        
        if not token_info:
            print("❌ No authentication tokens found!")
            print("   Please run: python scripts/initial_auth.py")
            return False
        
        if token_info['is_expired']:
            print("⚠️  Tokens expired - attempting refresh...")
            try:
                token_manager.force_refresh()
                print("✓ Tokens refreshed successfully")
            except TokenExpiredError:
                print("❌ Token refresh failed - re-authentication required")
                print("   Please run: python scripts/initial_auth.py")
                return False
        else:
            print("✓ Authentication valid")
            
    except Exception as e:
        print(f"❌ Authentication check failed: {e}")
        return False
    
    return True


def run_shop_collection():
    """Run shop data collection"""
    print("\n📊 Collecting shop data...")
    
    try:
        collector = ShopCollector()
        result = collector.collect()
        
        if result['success']:
            stats = result['stats']
            print(f"✓ Shop data collected successfully!")
            print(f"  - Shops updated: {stats['shops_updated']}")
            print(f"  - Sections updated: {stats['sections_updated']}")
            print(f"  - Alerts generated: {stats['alerts_generated']}")
            print(f"  - Duration: {result['duration']:.2f} seconds")
            return True
        else:
            print(f"❌ Collection failed: {result['error']}")
            return False
            
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        logger.exception("Shop collection error")
        return False


def run_listing_collection():
    """Run listing data collection"""
    print("\n📦 Collecting listing data...")
    
    try:
        collector = ListingCollector()
        result = collector.collect()
        
        if result['success']:
            stats = result['stats']
            print(f"✓ Listing data collected successfully!")
            print(f"  - Listings processed: {stats['listings_processed']}")
            print(f"  - Inventories updated: {stats['inventory_updated']}")
            print(f"  - Duration: {result['duration']:.2f} seconds")
            return True
        else:
            print(f"❌ Collection failed: {result['error']}")
            return False
            
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        logger.exception("Listing collection error")
        return False


def run_receipt_collection():
    """Run receipt data collection"""
    print("\n🧾 Collecting receipt data...")
    
    try:
        collector = ReceiptCollector()
        result = collector.collect()
        
        if result['success']:
            stats = result['stats']
            print(f"✓ Receipt data collected successfully!")
            print(f"  - Receipts processed: {stats['receipts_processed']}")
            print(f"  - Transactions processed: {stats['transactions_processed']}")
            print(f"  - Duration: {result['duration']:.2f} seconds")
            return True
        else:
            print(f"❌ Collection failed: {result['error']}")
            return False
            
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        logger.exception("Receipt collection error")
        return False


def run_analytics_calculation():
    """Calculate analytics from collected data"""
    print("\n📈 Calculating analytics...")
    
    try:
        collector = AnalyticsCollector()
        result = collector.collect(days_back=2) # Calculate for today and yesterday
        
        if result['success']:
            stats = result['stats']
            print("✓ Analytics calculation successful!")
            print(f"  - Daily records updated: {stats['daily_analytics_updated']}")
            print(f"  - Duration: {result['duration']:.2f} seconds")
            return True
        else:
            print(f"❌ Calculation failed: {result['error']}")
            return False

    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        logger.exception("Analytics calculation error")
        return False


def main():
    """Main collection process"""
    parser = argparse.ArgumentParser(
        description='Run Etsy data collectors',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/run_collector.py              # Run all collectors
  python scripts/run_collector.py --shop-only  # Only collect shop data
  python scripts/run_collector.py --dry-run    # Check prerequisites only
        """
    )
    
    parser.add_argument(
        '--shop-only',
        action='store_true',
        help='Only collect shop data'
    )
    parser.add_argument(
        '--listings-only',
        action='store_true',
        help='Only collect listing data'
    )
    parser.add_argument(
        '--receipts-only',
        action='store_true',
        help='Only collect receipt data'
    )
    parser.add_argument(
        '--analytics-only',
        action='store_true',
        help='Only calculate analytics'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Check prerequisites without collecting data'
    )
    
    args = parser.parse_args()
    
    print("\n" + "="*60)
    print("🛍️  Etsy Shop Monitor - Data Collection")
    print("="*60)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60 + "\n")
    
    # Check prerequisites
    if not check_prerequisites():
        print("\n❌ Prerequisites check failed. Please fix the issues above.")
        return 1
    
    if args.dry_run:
        print("\n✅ Dry run completed - all prerequisites met!")
        return 0
    
    # Determine what to collect
    collect_all = not (args.shop_only or args.listings_only or args.receipts_only or args.analytics_only)
    success = True
    
    # Run collections
    if collect_all or args.shop_only:
        if not run_shop_collection():
            success = False
    
    if collect_all or args.listings_only:
        if not run_listing_collection():
            success = False
    
    if collect_all or args.receipts_only:
        if not run_receipt_collection():
            success = False
    
    if collect_all or args.analytics_only:
        if not run_analytics_calculation():
            success = False
    
    # Summary
    print("\n" + "="*60)
    if success:
        print("✅ Data collection completed successfully!")
    else:
        print("⚠️  Data collection completed with errors")
    print(f"Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60 + "\n")
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
```

## File: scripts/setup_database.py
```py
"""
Database Setup Script
Initializes the database schema and performs initial setup
"""

import sys
import os
import logging
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import inspect, text
from sqlalchemy.exc import OperationalError, ProgrammingError

from config.settings import settings
from src.models.database import engine, Base, init_db, DatabaseHealth
from src.models.shop import Shop, ShopHistory, ShopSection
from src.models.listing import Listing, ListingVariation, ListingHistory, InventoryHistory, ListingPerformance
from src.models.analytics import ShopAnalytics, ListingAnalytics, CategoryAnalytics, CustomerAnalytics, Alert

logger = logging.getLogger(__name__)


def print_banner():
    """Print setup banner"""
    print("\n" + "="*60)
    print("🗄️  Etsy Shop Monitor - Database Setup")
    print("="*60)
    print(f"\nDatabase: {settings.DATABASE_URL.split('@')[-1]}")
    print("="*60 + "\n")


def check_database_connection():
    """
    Check if we can connect to the database
    
    Returns:
        True if connection successful, False otherwise
    """
    print("📡 Checking database connection...")
    
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            result.close()
        print("✓ Database connection successful!")
        return True
    except OperationalError as e:
        print(f"✗ Cannot connect to database: {e}")
        print("\nPlease ensure:")
        print("  1. PostgreSQL is running")
        print("  2. Database credentials in .env are correct")
        print("  3. Database exists (or create it manually)")
        return False


def create_database_if_not_exists():
    """
    Attempt to create the database if it doesn't exist
    
    Note: This requires appropriate permissions
    """
    # Parse database name from URL
    db_url_parts = settings.DATABASE_URL.split('/')
    db_name = db_url_parts[-1].split('?')[0]
    
    # Create a connection URL without database name
    server_url = '/'.join(db_url_parts[:-1]) + '/postgres'
    
    print(f"🔨 Attempting to create database '{db_name}'...")
    
    try:
        # Connect to postgres database
        from sqlalchemy import create_engine
        temp_engine = create_engine(server_url, isolation_level='AUTOCOMMIT')
        
        with temp_engine.connect() as conn:
            # Check if database exists
            result = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :dbname"),
                {"dbname": db_name}
            )
            exists = result.fetchone() is not None
            result.close()
            
            if exists:
                print(f"✓ Database '{db_name}' already exists")
                return True
            
            # Create database
            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
            print(f"✓ Created database '{db_name}'")
            return True
            
    except Exception as e:
        print(f"✗ Could not create database: {e}")
        print("\nYou may need to create it manually:")
        print(f"  CREATE DATABASE {db_name};")
        return False


def get_existing_tables():
    """Get list of existing tables in the database"""
    inspector = inspect(engine)
    return set(inspector.get_table_names())


def create_tables():
    """Create all tables defined in the models"""
    print("\n📊 Creating database tables...")
    
    # Get existing tables
    existing_tables = get_existing_tables()
    
    # Define expected tables
    expected_tables = {
        'shops', 'shop_history', 'shop_sections',
        'listings', 'listing_variations', 'listing_history', 
        'inventory_history', 'listing_performance',
        'shop_analytics', 'listing_analytics', 
        'category_analytics', 'customer_analytics',
        'alerts', 'oauth_tokens'
    }
    
    # Show what will be created
    tables_to_create = expected_tables - existing_tables
    
    if not tables_to_create:
        print("✓ All tables already exist!")
    else:
        print(f"📝 Creating {len(tables_to_create)} new tables:")
        for table in sorted(tables_to_create):
            print(f"   - {table}")
    
    # Create tables
    try:
        Base.metadata.create_all(bind=engine)
        print("✓ Tables created successfully!")
        return True
    except Exception as e:
        print(f"✗ Error creating tables: {e}")
        return False


def create_indexes():
    """Create any custom indexes not defined in models"""
    print("\n🔍 Creating custom indexes...")
    
    custom_indexes = [
        # Add any custom indexes here if needed
        # Example:
        # "CREATE INDEX IF NOT EXISTS idx_listings_tags ON listings USING GIN (tags)",
    ]
    
    if not custom_indexes:
        print("✓ No custom indexes to create")
        return True
    
    try:
        with engine.connect() as conn:
            for index_sql in custom_indexes:
                conn.execute(text(index_sql))
                conn.commit()
        print(f"✓ Created {len(custom_indexes)} custom indexes")
        return True
    except Exception as e:
        print(f"✗ Error creating indexes: {e}")
        return False


def create_initial_data():
    """Create any initial data needed"""
    print("\n📥 Creating initial data...")
    
    # This is where you'd add any seed data
    # For now, we'll just verify the tables are empty and ready
    
    from src.models.database import get_db
    
    try:
        with get_db() as db:
            shop_count = db.query(Shop).count()
            if shop_count == 0:
                print("✓ Database is ready for data collection")
            else:
                print(f"✓ Found {shop_count} existing shop(s)")
        return True
    except Exception as e:
        print(f"✗ Error checking data: {e}")
        return False


def verify_setup():
    """Verify the database is properly set up"""
    print("\n🔬 Verifying database setup...")
    
    # Check connection
    if not DatabaseHealth.check_connection():
        return False
    
    # Check tables
    existing_tables = get_existing_tables()
    expected_tables = {
        'shops', 'listings', 'oauth_tokens', 'alerts'
    }
    
    missing_tables = expected_tables - existing_tables
    if missing_tables:
        print(f"✗ Missing required tables: {missing_tables}")
        return False
    
    print("✓ All required tables present")
    
    # Check connection pool
    pool_status = DatabaseHealth.get_connection_pool_status()
    print(f"✓ Connection pool status: {pool_status['checked_in']} available")
    
    return True


def main():
    """Main setup process"""
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print_banner()
    
    # Step 1: Check connection
    if not check_database_connection():
        # Try to create database
        if not create_database_if_not_exists():
            print("\n❌ Setup failed: Cannot connect to database")
            return 1
        
        # Check again
        if not check_database_connection():
            print("\n❌ Setup failed: Still cannot connect to database")
            return 1
    
    # Step 2: Create tables
    if not create_tables():
        print("\n❌ Setup failed: Could not create tables")
        return 1
    
    # Step 3: Create indexes
    if not create_indexes():
        print("\n⚠️  Warning: Some indexes could not be created")
        # Continue anyway
    
    # Step 4: Create initial data
    if not create_initial_data():
        print("\n⚠️  Warning: Could not create initial data")
        # Continue anyway
    
    # Step 5: Verify setup
    if not verify_setup():
        print("\n❌ Setup verification failed")
        return 1
    
    # Success!
    print("\n" + "="*60)
    print("✅ Database setup completed successfully!")
    print("="*60)
    print("\nNext steps:")
    print("  1. Run 'python scripts/initial_auth.py' to authenticate with Etsy")
    print("  2. Run 'python scripts/run_collector.py' to collect initial data")
    print("  3. Start the web dashboard with 'python main.py'")
    print("\n")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

## File: src/__init__.py
```py

```

## File: src/api/__init__.py
```py

```

## File: src/api/client.py
```py
"""
Etsy API v3 Client
Main interface for all API communications with intelligent retry and rate limiting
"""

import time
import json
from typing import Dict, Any, Optional, List, Union
from urllib.parse import urljoin, urlencode
from datetime import datetime, timedelta
from functools import wraps
import logging

import httpx
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log
)

from config.settings import settings
from src.auth.token_manager import get_token_manager, TokenExpiredError
from .rate_limiter import RateLimiter
from .endpoints import EtsyEndpoints

logger = logging.getLogger(__name__)


class EtsyAPIError(Exception):
    """Base exception for Etsy API errors"""
    def __init__(self, message: str, status_code: int = None, response_data: dict = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_data = response_data


class EtsyRateLimitError(EtsyAPIError):
    """Raised when hitting rate limits"""
    pass


class EtsyAPIClient:
    """
    Main client for interacting with Etsy API v3
    
    This client handles all the complexity of API communication:
    - Automatic token management and refresh
    - Rate limiting to stay within Etsy's limits
    - Intelligent retry with exponential backoff
    - Request/response logging for debugging
    - Error handling with meaningful exceptions
    
    Think of it as a smart assistant that knows all the rules
    of talking to Etsy and handles them automatically.
    """
    
    def __init__(self, shop_id: str = None):
        """
        Initialize the API client
        
        Args:
            shop_id: Your Etsy shop ID (will be fetched if not provided)
        """
        self.base_url = settings.ETSY_API_BASE_URL
        self.shop_id = shop_id
        
        # Token manager handles all OAuth complexity
        self.token_manager = get_token_manager()
        
        # Rate limiter prevents hitting API limits
        self.rate_limiter = RateLimiter(
            calls=settings.RATE_LIMIT_CALLS,
            period=settings.RATE_LIMIT_PERIOD,
            daily_limit=settings.DAILY_RATE_LIMIT
        )
        
        # HTTP client with connection pooling for performance
        self.http_client = httpx.Client(
            timeout=30.0,
            limits=httpx.Limits(
                max_keepalive_connections=5,
                max_connections=10,
                keepalive_expiry=30.0
            ),
            headers={
                "x-api-key": settings.ETSY_API_KEY,
                "User-Agent": f"{settings.APP_NAME}/{settings.APP_VERSION}"
            }
        )
        
        # Endpoints helper for building URLs
        self.endpoints = EtsyEndpoints()
        
        # Request counter for monitoring
        self._request_count = 0
        self._request_start_time = time.time()
    
    def _get_headers(self) -> Dict[str, str]:
        """
        Get headers for API requests
        
        This method gets a fresh token for each request, ensuring
        we always use valid credentials. The token manager handles
        refresh automatically if needed.
        """
        try:
            access_token = self.token_manager.get_valid_token()
            return {
                "Authorization": f"Bearer {access_token}",
                "x-api-key": settings.ETSY_API_KEY,
                "Accept": "application/json",
            }
        except TokenExpiredError:
            logger.error("Unable to get valid token - re-authentication required")
            raise
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=60),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.ConnectError)),
        before_sleep=before_sleep_log(logger, logging.WARNING)
    )
    def _make_request(self, 
                     method: str, 
                     endpoint: str, 
                     params: Dict[str, Any] = None,
                     json_data: Dict[str, Any] = None,
                     **kwargs) -> httpx.Response:
        """
        Make an HTTP request with retry logic
        
        This internal method handles:
        1. Rate limiting checks before making the request
        2. Adding authentication headers
        3. Logging for debugging
        4. Automatic retry for temporary failures
        
        The @retry decorator implements exponential backoff:
        - First retry after 4 seconds
        - Second retry after 8 seconds  
        - Third retry after 16 seconds
        This gives temporary issues time to resolve.
        """
        # Check rate limits before making request
        self.rate_limiter.check_and_wait()
        
        # Build full URL
        url = urljoin(self.base_url, endpoint)
        
        # Get fresh headers with valid token
        headers = self._get_headers()
        headers.update(kwargs.get("headers", {}))
        
        # Log request details (without sensitive data)
        logger.debug(f"{method} {endpoint}")
        if params:
            logger.debug(f"Params: {params}")
        
        # Make the actual request
        self._request_count += 1
        
        response = self.http_client.request(
            method=method,
            url=url,
            params=params,
            json=json_data,
            headers=headers,
            **kwargs
        )
        
        # Update rate limiter with actual response
        self.rate_limiter.record_request()
        
        # Log response status
        logger.debug(f"Response: {response.status_code}")
        
        return response
    
    def _handle_response(self, response: httpx.Response) -> Dict[str, Any]:
        """
        Process API response and handle errors
        
        Etsy uses standard HTTP status codes:
        - 200: Success
        - 400: Bad request (check your parameters)
        - 401: Unauthorized (token issues)
        - 403: Forbidden (scope or permission issues)
        - 404: Not found
        - 429: Rate limited
        - 500+: Server errors
        """
        try:
            # First check if we hit rate limits
            if response.status_code == 429:
                # Extract retry-after header if present
                retry_after = response.headers.get("Retry-After", 60)
                logger.warning(f"Rate limited - retry after {retry_after} seconds")
                
                raise EtsyRateLimitError(
                    f"Rate limit exceeded. Retry after {retry_after} seconds",
                    status_code=429,
                    response_data={"retry_after": retry_after}
                )
            
            # Check for other errors
            response.raise_for_status()
            
            # Parse JSON response
            data = response.json()
            
            # Log successful response size for monitoring
            logger.debug(f"Response size: {len(response.content)} bytes")
            
            return data
            
        except httpx.HTTPStatusError as e:
            # Handle HTTP errors with detailed information
            error_data = {}
            try:
                error_data = e.response.json()
            except:
                error_data = {"detail": e.response.text}
            
            # Create specific error based on status code
            if e.response.status_code == 401:
                # Token might be invalid despite refresh attempts
                logger.error("Authentication failed - token may be revoked")
                raise EtsyAPIError(
                    "Authentication failed",
                    status_code=401,
                    response_data=error_data
                )
            elif e.response.status_code == 403:
                # Missing scopes or shop access
                logger.error(f"Forbidden - check API scopes: {error_data}")
                raise EtsyAPIError(
                    "Access forbidden - check permissions",
                    status_code=403,
                    response_data=error_data
                )
            else:
                # General API error
                raise EtsyAPIError(
                    f"API error: {error_data.get('error', 'Unknown error')}",
                    status_code=e.response.status_code,
                    response_data=error_data
                )
    
    # Public API Methods
    # These methods provide a clean interface for the rest of your application
    
    def get_shop(self, shop_id: str = None) -> Dict[str, Any]:
        """
        Get shop information
        
        This is often the first call you'll make to verify
        your authentication is working and get your shop's details.
        
        Args:
            shop_id: Shop ID to fetch (uses stored ID if not provided)
            
        Returns:
            Dict containing shop details like name, description, policies
        """
        shop_id = shop_id or self.shop_id
        if not shop_id:
            raise ValueError("Shop ID required")
        
        endpoint = self.endpoints.get_shop(shop_id)
        response = self._make_request("GET", endpoint)
        return self._handle_response(response)
    
    def get_shop_listings(self, 
                         shop_id: str = None,
                         state: str = "active",
                         limit: int = 25,
                         offset: int = 0,
                         sort_on: str = "created",
                         sort_order: str = "desc") -> Dict[str, Any]:
        """
        Get shop listings with pagination
        
        Listings are your products. This method lets you:
        - Filter by state (active, inactive, draft, expired)
        - Paginate through results (important for shops with many items)
        - Sort by various fields
        
        The response includes both the listings and pagination metadata,
        so you know if there are more pages to fetch.
        """
        shop_id = shop_id or self.shop_id
        if not shop_id:
            # Try to get shop ID from user endpoint
            shop_id = self._get_current_shop_id()
        
        endpoint = self.endpoints.get_shop_listings(shop_id)
        
        params = {
            "state": state,
            "limit": min(limit, 100),  # Etsy max is 100
            "offset": offset,
            "sort_on": sort_on,
            "sort_order": sort_order
        }
        
        response = self._make_request("GET", endpoint, params=params)
        return self._handle_response(response)
    
    def get_listing(self, listing_id: int) -> Dict[str, Any]:
        """
        Get detailed information for a specific listing
        
        This returns much more detail than the listing summary,
        including all variations, images, and attributes.
        """
        endpoint = self.endpoints.get_listing(listing_id)
        response = self._make_request("GET", endpoint)
        return self._handle_response(response)
    
    def get_listing_inventory(self, listing_id: int) -> Dict[str, Any]:
        """
        Get inventory levels for a listing
        
        This is crucial for monitoring stock levels and variations.
        The response structure can be complex for items with multiple
        variations (like size and color combinations).
        """
        endpoint = self.endpoints.get_listing_inventory(listing_id)
        response = self._make_request("GET", endpoint)
        return self._handle_response(response)
    
    def get_shop_receipts(self,
                         shop_id: str = None,
                         min_created: int = None,
                         max_created: int = None,
                         limit: int = 25,
                         offset: int = 0,
                         sort_on: str = "created",
                         sort_order: str = "desc") -> Dict[str, Any]:
        """
        Get shop receipts (orders)
        
        Receipts contain order information including:
        - Buyer details
        - Transaction items
        - Payment status
        - Shipping information
        
        Use min_created/max_created for date filtering (Unix timestamps)
        """
        shop_id = shop_id or self.shop_id
        if not shop_id:
            shop_id = self._get_current_shop_id()
        
        endpoint = self.endpoints.get_shop_receipts(shop_id)
        
        params = {
            "limit": min(limit, 100),
            "offset": offset,
            "sort_on": sort_on,
            "sort_order": sort_order
        }
        
        # Add date filters if provided
        if min_created:
            params["min_created"] = min_created
        if max_created:
            params["max_created"] = max_created
        
        response = self._make_request("GET", endpoint, params=params)
        return self._handle_response(response)
    
    def update_listing_inventory(self, 
                                listing_id: int,
                                inventory_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update inventory levels for a listing
        
        This is a complex operation that requires careful formatting
        of the inventory data. Always get current inventory first,
        modify what you need, then send the update.
        """
        endpoint = self.endpoints.update_listing_inventory(listing_id)
        response = self._make_request("PUT", endpoint, json_data=inventory_data)
        return self._handle_response(response)
    
    def _get_current_shop_id(self) -> str:
        """
        Get the shop ID for the authenticated user
        
        This is helpful when you don't know your shop ID yet.
        It uses the 'me' endpoint to get user info, then extracts shop ID.
        """
        # Get authenticated user info
        endpoint = "/users/me"
        response = self._make_request("GET", endpoint)
        user_data = self._handle_response(response)
        
        # Extract shop ID from user data
        shop_id = user_data.get("shop_id")
        if not shop_id:
            raise EtsyAPIError("No shop associated with this account")
        
        # Store for future use
        self.shop_id = str(shop_id)
        logger.info(f"Retrieved shop ID: {self.shop_id}")
        
        return self.shop_id
    
    def get_all_listings(self, 
                        shop_id: str = None,
                        state: str = "active",
                        progress_callback=None) -> List[Dict[str, Any]]:
        """
        Get all listings for a shop (handles pagination automatically)
        
        This is a convenience method that fetches all pages of listings.
        For shops with many items, this can take a while, so we provide
        a progress callback option.
        
        Args:
            shop_id: Shop ID
            state: Listing state filter
            progress_callback: Function called with (current, total) for progress
            
        Returns:
            List of all listings
        """
        shop_id = shop_id or self.shop_id
        all_listings = []
        offset = 0
        limit = 100  # Max allowed by Etsy
        
        # First request to get total count
        first_page = self.get_shop_listings(
            shop_id=shop_id,
            state=state,
            limit=limit,
            offset=offset
        )
        
        total_count = first_page.get("count", 0)
        all_listings.extend(first_page.get("results", []))
        
        if progress_callback:
            progress_callback(len(all_listings), total_count)
        
        # Fetch remaining pages
        while len(all_listings) < total_count:
            offset += limit
            
            page = self.get_shop_listings(
                shop_id=shop_id,
                state=state,
                limit=limit,
                offset=offset
            )
            
            all_listings.extend(page.get("results", []))
            
            if progress_callback:
                progress_callback(len(all_listings), total_count)
            
            # Small delay to be nice to the API
            time.sleep(0.1)
        
        logger.info(f"Fetched {len(all_listings)} listings")
        return all_listings
    
    def get_request_stats(self) -> Dict[str, Any]:
        """
        Get statistics about API usage
        
        Useful for monitoring your API consumption and performance
        """
        elapsed_time = time.time() - self._request_start_time
        
        return {
            "total_requests": self._request_count,
            "elapsed_seconds": elapsed_time,
            "requests_per_minute": (self._request_count / elapsed_time) * 60 if elapsed_time > 0 else 0,
            "rate_limit_remaining": self.rate_limiter.get_remaining_calls(),
            "daily_limit_remaining": self.rate_limiter.get_daily_remaining(),
        }
    
    def close(self):
        """
        Clean up resources
        
        Always call this when done with the client to properly
        close HTTP connections and free resources.
        """
        self.http_client.close()
        logger.info(f"API client closed after {self._request_count} requests")
    
    def __enter__(self):
        """Support using client as context manager"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Ensure cleanup on context exit"""
        self.close()
```

## File: src/api/endpoints.py
```py
"""
Etsy API v3 Endpoints
Centralized endpoint definitions for maintainability and consistency
"""

from typing import Optional, Dict, Any
from urllib.parse import quote


class EtsyEndpoints:
    """
    Centralized management of Etsy API endpoints
    
    Think of this class as a well-organized address book for the Etsy API.
    Instead of memorizing complex URL patterns, you can simply ask for
    the endpoint you need by calling a descriptive method.
    
    All endpoints follow Etsy's RESTful patterns:
    - Collections use plural nouns (shops, listings, receipts)
    - Individual resources use IDs in the path
    - Related resources are nested (shop/listings, listing/inventory)
    
    Note: All endpoints return relative paths. The base URL
    (https://api.etsy.com/v3/application) is added by the API client.
    """
    
    # Shop Endpoints
    # These endpoints relate to shop-level operations
    
    @staticmethod
    def get_shop(shop_id: str) -> str:
        """
        Get shop details endpoint
        
        Returns information about the shop including:
        - Shop name and description
        - Policies (shipping, returns, etc.)
        - Location and currency
        - Creation date and statistics
        """
        # URL encode shop_id in case it contains special characters
        return f"/shops/{quote(str(shop_id))}"
    
    @staticmethod
    def get_current_user() -> str:
        """
        Get authenticated user endpoint
        
        Useful for getting your own user ID and associated shop ID
        when you don't know them yet.
        """
        return "/users/me"
    
    @staticmethod
    def get_shop_sections(shop_id: str) -> str:
        """
        Get shop sections endpoint
        
        Sections are categories within your shop that help organize listings.
        Like having different aisles in a store.
        """
        return f"/shops/{quote(str(shop_id))}/sections"
    
    # Listing Endpoints
    # These handle individual product operations
    
    @staticmethod
    def get_shop_listings(shop_id: str) -> str:
        """
        Get all listings for a shop
        
        This is paginated, so you'll need to handle multiple requests
        for shops with many items. Returns summaries, not full details.
        """
        return f"/shops/{quote(str(shop_id))}/listings"
    
    @staticmethod
    def get_listing(listing_id: int) -> str:
        """
        Get single listing details
        
        Returns comprehensive information about a specific listing,
        more detailed than what you get from the shop listings endpoint.
        """
        return f"/listings/{listing_id}"
    
    @staticmethod
    def create_listing(shop_id: str) -> str:
        """
        Create new listing endpoint
        
        Used for adding new products to your shop programmatically.
        Requires listings_w scope.
        """
        return f"/shops/{quote(str(shop_id))}/listings"
    
    @staticmethod
    def update_listing(listing_id: int) -> str:
        """
        Update existing listing endpoint
        
        For modifying product details like title, description, price.
        Note: Inventory updates use a different endpoint.
        """
        return f"/listings/{listing_id}"
    
    @staticmethod
    def delete_listing(listing_id: int) -> str:
        """
        Delete listing endpoint
        
        Permanently removes a listing. Use with caution!
        """
        return f"/listings/{listing_id}"
    
    # Inventory Endpoints
    # These handle stock levels and variations
    
    @staticmethod
    def get_listing_inventory(listing_id: int) -> str:
        """
        Get inventory for a listing
        
        Returns complex inventory data including:
        - SKUs for each variation
        - Current quantity levels
        - Pricing for each variation
        - Product variations (size, color, etc.)
        """
        return f"/listings/{listing_id}/inventory"
    
    @staticmethod
    def update_listing_inventory(listing_id: int) -> str:
        """
        Update inventory levels
        
        This is how you update stock quantities programmatically.
        The request body structure can be complex for items with variations.
        """
        return f"/listings/{listing_id}/inventory"
    
    # Image Endpoints
    # For managing product photos
    
    @staticmethod
    def get_listing_images(listing_id: int) -> str:
        """
        Get all images for a listing
        
        Returns array of image objects with URLs and metadata.
        Images are crucial for sales, so monitor these carefully.
        """
        return f"/listings/{listing_id}/images"
    
    @staticmethod
    def upload_listing_image(listing_id: int) -> str:
        """
        Upload new image to listing
        
        Add product photos programmatically.
        Note: Etsy has specific image requirements (size, format).
        """
        return f"/listings/{listing_id}/images"
    
    @staticmethod
    def delete_listing_image(listing_id: int, image_id: int) -> str:
        """
        Delete specific image from listing
        
        Remove unwanted product photos.
        """
        return f"/listings/{listing_id}/images/{image_id}"
    
    # Transaction and Receipt Endpoints
    # These handle order management
    
    @staticmethod
    def get_shop_receipts(shop_id: str) -> str:
        """
        Get receipts (orders) for a shop
        
        Receipts contain complete order information:
        - Buyer details
        - Items purchased
        - Payment status
        - Shipping information
        
        Essential for order fulfillment and analytics.
        """
        return f"/shops/{quote(str(shop_id))}/receipts"
    
    @staticmethod
    def get_receipt(receipt_id: int) -> str:
        """
        Get single receipt details
        
        More detailed information about a specific order.
        """
        return f"/receipts/{receipt_id}"
    
    @staticmethod
    def get_receipt_transactions(receipt_id: int) -> str:
        """
        Get transactions for a receipt
        
        Transactions are the individual items within an order.
        One receipt can have multiple transactions.
        """
        return f"/receipts/{receipt_id}/transactions"
    
    @staticmethod
    def update_receipt(receipt_id: int) -> str:
        """
        Update receipt status
        
        Mark orders as shipped, update tracking, etc.
        """
        return f"/receipts/{receipt_id}"
    
    # Shipping Endpoints
    # For managing shipping profiles and labels
    
    @staticmethod
    def get_shop_shipping_profiles(shop_id: str) -> str:
        """
        Get shipping profiles for shop
        
        Shipping profiles define your shipping costs and methods.
        Understanding these helps automate shipping calculations.
        """
        return f"/shops/{quote(str(shop_id))}/shipping-profiles"
    
    @staticmethod
    def create_receipt_shipment(receipt_id: int) -> str:
        """
        Create shipment for receipt
        
        Mark an order as shipped with tracking information.
        """
        return f"/receipts/{receipt_id}/shipments"
    
    # Financial Endpoints
    # For payment and ledger information
    
    @staticmethod
    def get_payment_account_ledger(shop_id: str) -> str:
        """
        Get payment ledger entries
        
        Shows your financial transactions:
        - Sales income
        - Etsy fees
        - Refunds
        - Payouts
        
        Requires billing_r scope.
        """
        return f"/shops/{quote(str(shop_id))}/payment-account/ledger"
    
    @staticmethod
    def get_shop_payment(shop_id: str, payment_id: int) -> str:
        """
        Get specific payment details
        
        Detailed information about a single payment transaction.
        """
        return f"/shops/{quote(str(shop_id))}/payments/{payment_id}"
    
    # Review Endpoints
    # For managing customer feedback
    
    @staticmethod
    def get_listing_reviews(listing_id: int) -> str:
        """
        Get reviews for a listing
        
        Customer reviews are crucial for sales.
        Monitor these to track customer satisfaction.
        """
        return f"/listings/{listing_id}/reviews"
    
    # Utility Methods
    # Helper methods for common patterns
    
    @staticmethod
    def build_url_with_params(endpoint: str, params: Dict[str, Any]) -> str:
        """
        Build URL with query parameters
        
        Helper method to properly format URLs with parameters.
        The actual parameter encoding is handled by the HTTP client.
        
        Args:
            endpoint: Base endpoint path
            params: Dictionary of query parameters
            
        Returns:
            Endpoint path (parameters are added by the client)
        """
        # Note: We don't actually append params here because
        # the HTTP client handles that properly with encoding
        return endpoint
    
    @staticmethod
    def get_listing_analytics_url(listing_id: int, 
                                 start_date: str, 
                                 end_date: str) -> str:
        """
        Get analytics URL for a listing
        
        Note: Analytics endpoints may require additional permissions
        or be available only to certain account types.
        
        Args:
            listing_id: The listing to get analytics for
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
        """
        # This is a hypothetical endpoint - check Etsy's current docs
        return f"/listings/{listing_id}/stats"
    
    @staticmethod
    def validate_endpoint(endpoint: str) -> bool:
        """
        Validate that an endpoint looks correct
        
        Basic sanity check to catch common mistakes like:
        - Missing leading slash
        - Double slashes
        - Trailing slashes (Etsy doesn't like these)
        
        Returns:
            True if endpoint appears valid
        """
        if not endpoint.startswith('/'):
            return False
        
        if '//' in endpoint:
            return False
        
        if endpoint.endswith('/') and len(endpoint) > 1:
            return False
        
        return True
    
    @classmethod
    def get_all_endpoints(cls) -> Dict[str, str]:
        """
        Get a dictionary of all available endpoints
        
        Useful for documentation or debugging.
        Shows all the methods available in this class.
        
        Returns:
            Dict mapping method names to their docstrings
        """
        endpoints = {}
        
        for attr_name in dir(cls):
            if not attr_name.startswith('_'):  # Skip private methods
                attr = getattr(cls, attr_name)
                if callable(attr) and hasattr(attr, '__doc__'):
                    endpoints[attr_name] = attr.__doc__.strip() if attr.__doc__ else "No description"
        
        return endpoints


# Validation helper for ensuring IDs are valid
def validate_shop_id(shop_id: Any) -> str:
    """
    Validate and convert shop ID to string
    
    Shop IDs can be strings or integers in different contexts.
    This ensures consistency throughout the application.
    
    Args:
        shop_id: The shop ID to validate
        
    Returns:
        Valid shop ID as string
        
    Raises:
        ValueError: If shop_id is invalid
    """
    if shop_id is None:
        raise ValueError("Shop ID cannot be None")
    
    shop_id_str = str(shop_id).strip()
    
    if not shop_id_str or shop_id_str == "0":
        raise ValueError(f"Invalid shop ID: {shop_id}")
    
    return shop_id_str


def validate_listing_id(listing_id: Any) -> int:
    """
    Validate and convert listing ID to integer
    
    Listing IDs should always be positive integers.
    
    Args:
        listing_id: The listing ID to validate
        
    Returns:
        Valid listing ID as integer
        
    Raises:
        ValueError: If listing_id is invalid
    """
    if listing_id is None:
        raise ValueError("Listing ID cannot be None")
    
    try:
        listing_id_int = int(listing_id)
        
        if listing_id_int <= 0:
            raise ValueError(f"Listing ID must be positive: {listing_id}")
            
        return listing_id_int
        
    except (ValueError, TypeError) as e:
        raise ValueError(f"Invalid listing ID: {listing_id}") from e
```

## File: src/api/rate_limiter.py
```py
"""
Rate Limiter for Etsy API
Implements token bucket algorithm with Redis backing for distributed systems
"""

import time
import threading
from datetime import datetime, timedelta
from typing import Optional, Tuple
import logging

import redis
from dataclasses import dataclass, field

from config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class RateLimitStatus:
    """
    Current status of rate limiting
    
    This gives you a snapshot of how many requests you can make
    and when limits will reset. It's like checking your speedometer
    and fuel gauge while driving.
    """
    calls_remaining: int
    period_reset_time: float
    daily_remaining: int
    daily_reset_time: float
    is_limited: bool = False
    retry_after: Optional[float] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization"""
        return {
            "calls_remaining": self.calls_remaining,
            "period_reset_seconds": max(0, self.period_reset_time - time.time()),
            "daily_remaining": self.daily_remaining,
            "daily_reset_seconds": max(0, self.daily_reset_time - time.time()),
            "is_limited": self.is_limited,
            "retry_after": self.retry_after
        }


class RateLimiter:
    """
    Implements token bucket algorithm for rate limiting
    
    How it works:
    1. You have a bucket that can hold a certain number of tokens (requests)
    2. Every time you make a request, you take a token from the bucket
    3. The bucket refills at a constant rate
    4. If the bucket is empty, you must wait for it to refill
    
    We use two buckets:
    - Short-term: 10 requests per second (burst protection)
    - Daily: 10,000 requests per day (quota protection)
    
    Redis backing ensures this works correctly even with multiple
    processes or servers accessing the API.
    """
    
    def __init__(self, 
                 calls: int = 10, 
                 period: float = 1.0,
                 daily_limit: int = 10000,
                 redis_client: Optional[redis.Redis] = None):
        """
        Initialize rate limiter
        
        Args:
            calls: Number of calls allowed per period
            period: Time period in seconds
            daily_limit: Maximum calls per day
            redis_client: Redis client for distributed rate limiting
        """
        self.calls = calls
        self.period = period
        self.daily_limit = daily_limit
        
        # Redis client for distributed systems
        self.redis_client = redis_client or redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=5
        )
        
        # Keys for Redis storage
        self.short_term_key = f"rate_limit:short:{settings.get_rate_limit_key()}"
        self.daily_key = f"rate_limit:daily:{settings.get_rate_limit_key()}"
        
        # Local cache for performance (reduces Redis calls)
        self._local_cache = {
            "last_check": 0,
            "tokens": calls,
            "daily_tokens": daily_limit
        }
        self._cache_lock = threading.Lock()
        
        # Initialize Redis keys if not present
        self._initialize_redis_keys()
    
    def _initialize_redis_keys(self):
        """
        Set up Redis keys with proper expiration
        
        We use Redis EXPIRE to automatically clean up old rate limit data
        """
        try:
            # Short-term bucket (expires after 1 minute of inactivity)
            if not self.redis_client.exists(self.short_term_key):
                self.redis_client.hset(self.short_term_key, mapping={
                    "tokens": str(self.calls),
                    "last_refill": str(time.time())
                })
                self.redis_client.expire(self.short_term_key, 60)
            
            # Daily bucket (expires at end of day)
            if not self.redis_client.exists(self.daily_key):
                self.redis_client.hset(self.daily_key, mapping={
                    "tokens": str(self.daily_limit),
                    "reset_time": str(self._get_next_daily_reset())
                })
                # Set expiration to next midnight
                seconds_until_midnight = self._get_next_daily_reset() - time.time()
                self.redis_client.expire(self.daily_key, int(seconds_until_midnight))
                
        except redis.RedisError as e:
            logger.warning(f"Redis initialization failed, using local limiting: {e}")
    
    def _get_next_daily_reset(self) -> float:
        """
        Calculate next daily reset time (midnight UTC)
        
        Daily limits reset at midnight UTC to match Etsy's behavior
        """
        now = datetime.utcnow()
        tomorrow = now.date() + timedelta(days=1)
        midnight = datetime.combine(tomorrow, datetime.min.time())
        return midnight.timestamp()
    
    def _refill_tokens(self, elapsed: float) -> float:
        """
        Calculate how many tokens to add based on elapsed time
        
        Tokens refill continuously at a rate of calls/period.
        For example, with 10 calls per second, you get 1 new token
        every 0.1 seconds.
        """
        return elapsed * (self.calls / self.period)
    
    def check_and_wait(self) -> bool:
        """
        Check if request can proceed, waiting if necessary
        
        This is the main method called before each API request.
        It checks both short-term and daily limits, waiting if needed.
        
        Returns:
            True if request can proceed
            
        Raises:
            RateLimitError if daily limit exceeded
        """
        while True:
            status = self.check_limit()
            
            if not status.is_limited:
                # Good to go!
                return True
            
            if status.daily_remaining <= 0:
                # Daily limit exceeded - this is serious
                logger.error("Daily API limit exceeded!")
                raise RateLimitError(
                    f"Daily limit of {self.daily_limit} requests exceeded. "
                    f"Resets in {status.daily_reset_time - time.time():.0f} seconds"
                )
            
            # Short-term limit hit - just wait a bit
            wait_time = status.retry_after or 0.1
            logger.debug(f"Rate limited, waiting {wait_time:.2f} seconds")
            time.sleep(wait_time)
    
    def check_limit(self) -> RateLimitStatus:
        """
        Check current rate limit status without consuming a token
        
        This lets you see the current state without making a request,
        useful for monitoring and dashboard displays.
        """
        try:
            # Try Redis first for distributed accuracy
            return self._check_redis_limit()
        except redis.RedisError as e:
            # Fall back to local limiting if Redis fails
            logger.warning(f"Redis error, using local rate limiting: {e}")
            return self._check_local_limit()
    
    def _check_redis_limit(self) -> RateLimitStatus:
        """
        Check rate limits using Redis (distributed-safe)
        
        Redis ensures multiple processes/servers respect the same limits
        """
        current_time = time.time()
        
        # Get short-term bucket status
        short_term_data = self.redis_client.hgetall(self.short_term_key)
        if not short_term_data:
            self._initialize_redis_keys()
            short_term_data = self.redis_client.hgetall(self.short_term_key)
        
        tokens = float(short_term_data.get("tokens", self.calls))
        last_refill = float(short_term_data.get("last_refill", current_time))
        
        # Calculate refill
        elapsed = current_time - last_refill
        tokens_to_add = self._refill_tokens(elapsed)
        tokens = min(self.calls, tokens + tokens_to_add)
        
        # Get daily bucket status
        daily_data = self.redis_client.hgetall(self.daily_key)
        daily_tokens = int(daily_data.get("tokens", self.daily_limit))
        daily_reset = float(daily_data.get("reset_time", self._get_next_daily_reset()))
        
        # Check if daily reset needed
        if current_time >= daily_reset:
            daily_tokens = self.daily_limit
            daily_reset = self._get_next_daily_reset()
            
            # Update Redis with new daily values
            self.redis_client.hset(self.daily_key, mapping={
                "tokens": str(daily_tokens),
                "reset_time": str(daily_reset)
            })
            seconds_until_midnight = daily_reset - current_time
            self.redis_client.expire(self.daily_key, int(seconds_until_midnight))
        
        # Determine if limited
        is_limited = tokens < 1 or daily_tokens <= 0
        retry_after = None
        
        if is_limited and tokens < 1:
            # Calculate wait time for next token
            tokens_needed = 1 - tokens
            retry_after = tokens_needed * (self.period / self.calls)
        
        return RateLimitStatus(
            calls_remaining=int(tokens),
            period_reset_time=current_time + (self.period - elapsed % self.period),
            daily_remaining=daily_tokens,
            daily_reset_time=daily_reset,
            is_limited=is_limited,
            retry_after=retry_after
        )
    
    def _check_local_limit(self) -> RateLimitStatus:
        """
        Check rate limits using local memory (fallback)
        
        Less accurate than Redis but ensures the app keeps working
        even if Redis is temporarily unavailable
        """
        with self._cache_lock:
            current_time = time.time()
            elapsed = current_time - self._local_cache["last_check"]
            
            # Refill tokens
            tokens_to_add = self._refill_tokens(elapsed)
            self._local_cache["tokens"] = min(
                self.calls, 
                self._local_cache["tokens"] + tokens_to_add
            )
            self._local_cache["last_check"] = current_time
            
            # Simple daily tracking (resets at midnight)
            if current_time >= self._get_next_daily_reset():
                self._local_cache["daily_tokens"] = self.daily_limit
            
            is_limited = (self._local_cache["tokens"] < 1 or 
                         self._local_cache["daily_tokens"] <= 0)
            
            return RateLimitStatus(
                calls_remaining=int(self._local_cache["tokens"]),
                period_reset_time=current_time + self.period,
                daily_remaining=self._local_cache["daily_tokens"],
                daily_reset_time=self._get_next_daily_reset(),
                is_limited=is_limited,
                retry_after=(1 - self._local_cache["tokens"]) * (self.period / self.calls) if is_limited else None
            )
    
    def record_request(self):
        """
        Record that a request was made (consume a token)
        
        Call this after a successful API request to update the counts
        """
        try:
            self._record_redis_request()
        except redis.RedisError as e:
            logger.warning(f"Redis error, recording locally: {e}")
            self._record_local_request()
    
    def _record_redis_request(self):
        """Record request in Redis (distributed-safe)"""
        current_time = time.time()
        
        # Use Redis pipeline for atomic operations
        with self.redis_client.pipeline() as pipe:
            # Update short-term bucket
            pipe.hget(self.short_term_key, "tokens")
            pipe.hget(self.short_term_key, "last_refill")
            
            tokens, last_refill = pipe.execute()
            
            tokens = float(tokens or self.calls)
            last_refill = float(last_refill or current_time)
            
            # Calculate refill
            elapsed = current_time - last_refill
            tokens_to_add = self._refill_tokens(elapsed)
            tokens = min(self.calls, tokens + tokens_to_add) - 1  # Subtract 1 for this request
            
            # Update values
            pipe.hset(self.short_term_key, mapping={
                "tokens": str(max(0, tokens)),
                "last_refill": str(current_time)
            })
            pipe.expire(self.short_term_key, 60)
            
            # Update daily count
            pipe.hincrby(self.daily_key, "tokens", -1)
            
            pipe.execute()
    
    def _record_local_request(self):
        """Record request locally (fallback)"""
        with self._cache_lock:
            self._local_cache["tokens"] = max(0, self._local_cache["tokens"] - 1)
            self._local_cache["daily_tokens"] = max(0, self._local_cache["daily_tokens"] - 1)
    
    def get_remaining_calls(self) -> int:
        """Get number of calls remaining in current period"""
        status = self.check_limit()
        return status.calls_remaining
    
    def get_daily_remaining(self) -> int:
        """Get number of calls remaining today"""
        status = self.check_limit()
        return status.daily_remaining
    
    def reset_limits(self):
        """
        Reset all limits (useful for testing)
        
        WARNING: Only use this for testing or in emergencies.
        It doesn't actually give you more API calls from Etsy!
        """
        try:
            self.redis_client.delete(self.short_term_key, self.daily_key)
            self._initialize_redis_keys()
            
            with self._cache_lock:
                self._local_cache["tokens"] = self.calls
                self._local_cache["daily_tokens"] = self.daily_limit
                
            logger.info("Rate limits reset")
        except Exception as e:
            logger.error(f"Failed to reset limits: {e}")
    
    def get_usage_percentage(self) -> Tuple[float, float]:
        """
        Get usage as percentage of limits
        
        Returns:
            Tuple of (short_term_percentage, daily_percentage)
            
        Useful for dashboard displays and alerting when approaching limits
        """
        status = self.check_limit()
        
        short_term_pct = (self.calls - status.calls_remaining) / self.calls * 100
        daily_pct = (self.daily_limit - status.daily_remaining) / self.daily_limit * 100
        
        return (short_term_pct, daily_pct)


class RateLimitError(Exception):
    """Raised when rate limits are exceeded"""
    pass


# Convenience decorator for rate-limited functions
def rate_limited(limiter: RateLimiter):
    """
    Decorator to add rate limiting to any function
    
    Usage:
        limiter = RateLimiter()
        
        @rate_limited(limiter)
        def my_api_call():
            # This will automatically check rate limits
            return make_request()
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            limiter.check_and_wait()
            result = func(*args, **kwargs)
            limiter.record_request()
            return result
        return wrapper
    return decorator
```

## File: src/auth/__init__.py
```py

```

## File: src/auth/oauth_handler.py
```py
"""
OAuth 2.0 Authentication Handler for Etsy API v3
Implements the Authorization Code flow with PKCE (Proof Key for Code Exchange)
"""

import base64
import hashlib
import secrets
import json
import time
from typing import Optional, Dict, Tuple
from urllib.parse import urlencode, parse_qs, urlparse
import logging

import httpx
from cryptography.fernet import Fernet

from config.settings import settings

logger = logging.getLogger(__name__)


class OAuthHandler:
    """
    Manages OAuth 2.0 authentication flow with Etsy API
    
    The OAuth flow works in several steps:
    1. Generate a code verifier and challenge (PKCE)
    2. Build authorization URL for user consent
    3. Exchange authorization code for access token
    4. Refresh tokens when they expire
    """
    
    def __init__(self):
        self.client_id = settings.ETSY_API_KEY
        self.client_secret = settings.ETSY_API_SECRET
        self.redirect_uri = settings.ETSY_REDIRECT_URI
        self.base_url = "https://www.etsy.com"
        self.token_url = f"{settings.ETSY_API_BASE_URL}/oauth/token"
        
        # Initialize encryption for secure token storage
        self.cipher_suite = Fernet(self._get_or_create_encryption_key())
        
        # HTTP client with timeout and retry logic
        self.http_client = httpx.Client(
            timeout=30.0,
            headers={"x-api-key": self.client_id}
        )
    
    def _get_or_create_encryption_key(self) -> bytes:
        """
        Generate or retrieve encryption key for token storage
        This ensures tokens are encrypted at rest
        """
        key_file = Path("config/.encryption_key")
        
        if key_file.exists():
            with open(key_file, "rb") as f:
                return f.read()
        else:
            # Generate new key and save it securely
            key = Fernet.generate_key()
            key_file.parent.mkdir(exist_ok=True)
            with open(key_file, "wb") as f:
                f.write(key)
            # Set restrictive permissions (owner read/write only)
            key_file.chmod(0o600)
            return key
    
    def _base64_url_encode(self, data: bytes) -> str:
        """
        Base64 URL encoding without padding
        Required for PKCE challenge generation
        """
        # Standard base64 encoding
        encoded = base64.urlsafe_b64encode(data).decode('utf-8')
        # Remove padding characters
        return encoded.rstrip('=')
    
    def generate_pkce_pair(self) -> Tuple[str, str]:
        """
        Generate PKCE (Proof Key for Code Exchange) verifier and challenge
        
        PKCE adds an extra layer of security to the OAuth flow by:
        1. Creating a random verifier (like a password)
        2. Hashing it to create a challenge
        3. Sending only the challenge in the initial request
        4. Proving ownership by sending the verifier when exchanging the code
        
        Returns:
            Tuple of (code_verifier, code_challenge)
        """
        # Generate cryptographically secure random verifier (43-128 characters)
        code_verifier = self._base64_url_encode(secrets.token_bytes(32))
        
        # Create SHA256 hash of verifier for the challenge
        challenge_bytes = hashlib.sha256(code_verifier.encode('utf-8')).digest()
        code_challenge = self._base64_url_encode(challenge_bytes)
        
        logger.debug(f"Generated PKCE pair - Verifier length: {len(code_verifier)}")
        
        return code_verifier, code_challenge
    
    def generate_state(self) -> str:
        """
        Generate secure state parameter to prevent CSRF attacks
        
        The state parameter is like a unique ticket that we check later
        to ensure the response came from our request
        """
        return secrets.token_urlsafe(32)
    
    def build_authorization_url(self, state: str, code_challenge: str) -> str:
        """
        Build the URL where users grant permission to your app
        
        This URL takes users to Etsy's consent page where they can:
        - See what permissions your app is requesting
        - Approve or deny access
        - Get redirected back to your app with an authorization code
        """
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(settings.get_oauth_scopes()),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",  # SHA256 hashing method
        }
        
        auth_url = f"{self.base_url}/oauth/connect?{urlencode(params)}"
        logger.info(f"Generated authorization URL for scopes: {params['scope']}")
        
        return auth_url
    
    def exchange_code_for_token(self, 
                               authorization_code: str, 
                               code_verifier: str) -> Dict[str, any]:
        """
        Exchange the authorization code for access and refresh tokens
        
        After user approval, Etsy redirects back with a code.
        We exchange this code (plus our PKCE verifier) for tokens that
        actually let us make API calls.
        
        Returns:
            Dict containing access_token, refresh_token, expires_in, etc.
        """
        data = {
            "grant_type": "authorization_code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "code": authorization_code,
            "code_verifier": code_verifier,
        }
        
        try:
            # Make POST request with form-encoded data
            response = self.http_client.post(
                self.token_url,
                data=data,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "x-api-key": self.client_id,
                }
            )
            response.raise_for_status()
            
            token_data = response.json()
            
            # Add timestamp for token expiry calculation
            token_data["obtained_at"] = int(time.time())
            
            logger.info("Successfully obtained access token")
            logger.debug(f"Token expires in {token_data.get('expires_in')} seconds")
            
            return token_data
            
        except httpx.HTTPStatusError as e:
            logger.error(f"Token exchange failed: {e.response.status_code}")
            logger.error(f"Response: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error during token exchange: {str(e)}")
            raise
    
    def refresh_access_token(self, refresh_token: str) -> Dict[str, any]:
        """
        Refresh an expired access token using the refresh token
        
        Access tokens expire (usually after 1 hour), but refresh tokens
        last longer. This method gets a new access token without requiring
        user interaction.
        """
        data = {
            "grant_type": "refresh_token",
            "client_id": self.client_id,
            "refresh_token": refresh_token,
        }
        
        try:
            response = self.http_client.post(
                self.token_url,
                data=data,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "x-api-key": self.client_id,
                }
            )
            response.raise_for_status()
            
            token_data = response.json()
            token_data["obtained_at"] = int(time.time())
            
            logger.info("Successfully refreshed access token")
            
            return token_data
            
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 400:
                # Refresh token might be expired or revoked
                logger.error("Refresh token is invalid or expired")
                raise TokenExpiredError("Refresh token expired - re-authentication required")
            else:
                logger.error(f"Token refresh failed: {e.response.status_code}")
                raise
    
    def encrypt_token_data(self, token_data: Dict[str, any]) -> str:
        """
        Encrypt token data for secure storage
        
        Never store tokens in plain text! This method encrypts the token
        data so even if someone accesses your database, they can't use the tokens.
        """
        json_data = json.dumps(token_data)
        encrypted = self.cipher_suite.encrypt(json_data.encode())
        return encrypted.decode()
    
    def decrypt_token_data(self, encrypted_data: str) -> Dict[str, any]:
        """
        Decrypt stored token data
        """
        decrypted = self.cipher_suite.decrypt(encrypted_data.encode())
        return json.loads(decrypted.decode())
    
    def is_token_expired(self, token_data: Dict[str, any]) -> bool:
        """
        Check if access token has expired or is about to expire
        
        We check a bit early (using TOKEN_REFRESH_BUFFER) to ensure
        we refresh before the token actually expires, avoiding failed requests.
        """
        if "obtained_at" not in token_data or "expires_in" not in token_data:
            return True
        
        current_time = int(time.time())
        token_age = current_time - token_data["obtained_at"]
        
        # Consider expired if within buffer time of expiry
        return token_age >= (token_data["expires_in"] - settings.TOKEN_REFRESH_BUFFER)
    
    def validate_callback(self, callback_url: str, expected_state: str) -> str:
        """
        Validate OAuth callback and extract authorization code
        
        When Etsy redirects back to your app, this method:
        1. Verifies the state parameter matches (prevents CSRF)
        2. Checks for errors from Etsy
        3. Extracts the authorization code
        
        Returns:
            Authorization code for token exchange
        """
        parsed_url = urlparse(callback_url)
        params = parse_qs(parsed_url.query)
        
        # Check for OAuth errors
        if "error" in params:
            error = params["error"][0]
            error_description = params.get("error_description", ["Unknown error"])[0]
            raise OAuthError(f"OAuth error: {error} - {error_description}")
        
        # Validate state parameter
        if "state" not in params or params["state"][0] != expected_state:
            raise OAuthError("Invalid state parameter - possible CSRF attack")
        
        # Extract authorization code
        if "code" not in params:
            raise OAuthError("No authorization code in callback")
        
        return params["code"][0]
    
    def __del__(self):
        """Cleanup HTTP client on deletion"""
        if hasattr(self, 'http_client'):
            self.http_client.close()


class OAuthError(Exception):
    """Custom exception for OAuth-related errors"""
    pass


class TokenExpiredError(OAuthError):
    """Raised when tokens cannot be refreshed and re-authentication is needed"""
    pass


# Helper class for managing OAuth sessions
class OAuthSession:
    """
    Manages the complete OAuth session lifecycle
    
    This class coordinates the OAuth flow and provides a simple interface
    for the rest of the application to authenticate with Etsy.
    """
    
    def __init__(self):
        self.handler = OAuthHandler()
        self.state = None
        self.code_verifier = None
        
    def start_auth_flow(self) -> str:
        """
        Start the OAuth authentication flow
        
        Returns:
            Authorization URL to redirect the user to
        """
        # Generate PKCE pair and state
        self.code_verifier, code_challenge = self.handler.generate_pkce_pair()
        self.state = self.handler.generate_state()
        
        # Store state with timestamp for cleanup
        self._store_auth_session()
        
        # Build and return authorization URL
        return self.handler.build_authorization_url(self.state, code_challenge)
    
    def complete_auth_flow(self, callback_url: str) -> Dict[str, any]:
        """
        Complete the OAuth flow after user authorization
        
        Args:
            callback_url: The full URL Etsy redirected to
            
        Returns:
            Token data including access_token and refresh_token
        """
        # Validate callback and extract code
        auth_code = self.handler.validate_callback(callback_url, self.state)
        
        # Exchange code for tokens
        token_data = self.handler.exchange_code_for_token(auth_code, self.code_verifier)
        
        # Clean up auth session data
        self._cleanup_auth_session()
        
        return token_data
    
    def _store_auth_session(self):
        """Store auth session data temporarily (implement based on your storage)"""
        # This would typically store in Redis or similar with TTL
        pass
    
    def _cleanup_auth_session(self):
        """Clean up stored auth session data"""
        # Remove stored state and verifier
        pass
```

## File: src/auth/token_manager.py
```py
"""
Token Manager for Etsy OAuth 2.0
Handles secure storage, retrieval, and automatic refresh of tokens
"""

import json
import time
import threading
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from pathlib import Path
import logging

import redis
from sqlalchemy import create_engine, Column, String, Integer, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

from config.settings import settings
from .oauth_handler import OAuthHandler, TokenExpiredError

logger = logging.getLogger(__name__)

Base = declarative_base()


class TokenStore(Base):
    """
    Database model for storing OAuth tokens
    
    We use a database instead of just files because:
    1. It's more secure (with proper database permissions)
    2. It handles concurrent access better
    3. It keeps an audit trail of token changes
    4. It's easier to backup and restore
    """
    __tablename__ = "oauth_tokens"
    
    id = Column(Integer, primary_key=True)
    shop_id = Column(String, unique=True, nullable=False, index=True)
    encrypted_token_data = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_refresh = Column(DateTime)
    refresh_count = Column(Integer, default=0)
    
    def __repr__(self):
        return f"<TokenStore(shop_id='{self.shop_id}', updated={self.updated_at})>"


class TokenManager:
    """
    Manages OAuth token lifecycle with automatic refresh
    
    This class is like a smart assistant that:
    1. Stores your tokens securely in the database
    2. Automatically refreshes them before they expire
    3. Handles errors gracefully if refresh fails
    4. Provides thread-safe access to tokens
    """
    
    def __init__(self, shop_id: str = "default"):
        """
        Initialize token manager for a specific shop
        
        Args:
            shop_id: Unique identifier for the shop (useful for multi-shop support)
        """
        self.shop_id = shop_id
        self.oauth_handler = OAuthHandler()
        
        # Initialize database connection
        self.engine = create_engine(
            settings.DATABASE_URL,
            pool_pre_ping=True,  # Verify connections before using them
            echo=settings.database_echo
        )
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine)
        
        # Initialize Redis for caching and distributed locking
        self.redis_client = redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=5
        )
        
        # Thread lock for token refresh (prevents multiple simultaneous refreshes)
        self._refresh_lock = threading.Lock()
        
        # Cache key for quick token access
        self._cache_key = f"etsy_token:{self.shop_id}"
        
        # Start background refresh checker
        self._start_refresh_monitor()
    
    def store_tokens(self, token_data: Dict[str, Any]) -> None:
        """
        Store new tokens in database and cache
        
        This method:
        1. Encrypts the token data for security
        2. Stores it in the database for persistence
        3. Caches it in Redis for fast access
        4. Logs the operation for debugging
        """
        encrypted_data = self.oauth_handler.encrypt_token_data(token_data)
        
        with self.SessionLocal() as session:
            # Check if tokens already exist for this shop
            token_store = session.query(TokenStore).filter_by(
                shop_id=self.shop_id
            ).first()
            
            if token_store:
                # Update existing record
                token_store.encrypted_token_data = encrypted_data
                token_store.updated_at = datetime.utcnow()
                logger.info(f"Updated tokens for shop {self.shop_id}")
            else:
                # Create new record
                token_store = TokenStore(
                    shop_id=self.shop_id,
                    encrypted_token_data=encrypted_data
                )
                session.add(token_store)
                logger.info(f"Stored new tokens for shop {self.shop_id}")
            
            session.commit()
        
        # Cache the token data for quick access
        self._cache_tokens(token_data)
    
    def get_valid_token(self) -> str:
        """
        Get a valid access token, refreshing if necessary
        
        This is the main method other parts of the app will use.
        It handles all the complexity of token management internally.
        
        Returns:
            Valid access token ready to use
            
        Raises:
            TokenExpiredError: If tokens can't be refreshed (requires re-auth)
        """
        # Try to get from cache first (fastest)
        token_data = self._get_cached_tokens()
        
        if not token_data:
            # Not in cache, get from database
            token_data = self._get_stored_tokens()
            
            if not token_data:
                raise TokenExpiredError("No tokens found - authentication required")
            
            # Restore to cache for next time
            self._cache_tokens(token_data)
        
        # Check if token needs refresh
        if self.oauth_handler.is_token_expired(token_data):
            logger.info("Token expired or expiring soon, refreshing...")
            token_data = self._refresh_tokens(token_data)
        
        return token_data["access_token"]
    
    def _get_stored_tokens(self) -> Optional[Dict[str, Any]]:
        """
        Retrieve tokens from database
        
        Returns decrypted token data or None if not found
        """
        with self.SessionLocal() as session:
            token_store = session.query(TokenStore).filter_by(
                shop_id=self.shop_id
            ).first()
            
            if not token_store:
                return None
            
            try:
                return self.oauth_handler.decrypt_token_data(
                    token_store.encrypted_token_data
                )
            except Exception as e:
                logger.error(f"Failed to decrypt tokens: {e}")
                return None
    
    def _cache_tokens(self, token_data: Dict[str, Any]) -> None:
        """
        Cache tokens in Redis for fast access
        
        We use a TTL slightly less than token expiry to ensure
        we don't serve expired tokens from cache
        """
        try:
            # Calculate TTL based on token expiry
            ttl = token_data.get("expires_in", 3600) - 60  # 1 minute buffer
            
            self.redis_client.setex(
                self._cache_key,
                ttl,
                json.dumps(token_data)
            )
            logger.debug(f"Cached tokens with TTL of {ttl} seconds")
        except Exception as e:
            # Cache errors shouldn't break the app
            logger.warning(f"Failed to cache tokens: {e}")
    
    def _get_cached_tokens(self) -> Optional[Dict[str, Any]]:
        """
        Retrieve tokens from Redis cache
        
        Returns None if not found or on error (fallback to database)
        """
        try:
            cached = self.redis_client.get(self._cache_key)
            if cached:
                return json.loads(cached)
        except Exception as e:
            logger.warning(f"Cache retrieval error: {e}")
        
        return None
    
    def _refresh_tokens(self, current_token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Refresh expired tokens with proper locking
        
        This method ensures only one refresh happens at a time,
        even if multiple parts of the app request tokens simultaneously
        """
        with self._refresh_lock:
            # Double-check expiry after acquiring lock
            # (another thread might have already refreshed)
            fresh_data = self._get_cached_tokens()
            if fresh_data and not self.oauth_handler.is_token_expired(fresh_data):
                return fresh_data
            
            try:
                # Perform the refresh
                new_token_data = self.oauth_handler.refresh_access_token(
                    current_token_data["refresh_token"]
                )
                
                # Store the new tokens
                self.store_tokens(new_token_data)
                
                # Update refresh statistics
                self._update_refresh_stats()
                
                logger.info("Successfully refreshed tokens")
                return new_token_data
                
            except TokenExpiredError:
                # Refresh token is expired - need full re-authentication
                self._clear_tokens()
                raise
            except Exception as e:
                logger.error(f"Token refresh failed: {e}")
                # Return current tokens if refresh fails but they're still valid
                if not self.oauth_handler.is_token_expired(current_token_data):
                    return current_token_data
                raise
    
    def _update_refresh_stats(self) -> None:
        """
        Track token refresh statistics for monitoring
        
        This helps you understand:
        - How often tokens are being refreshed
        - If there are any patterns in refresh failures
        - When the last successful refresh occurred
        """
        with self.SessionLocal() as session:
            token_store = session.query(TokenStore).filter_by(
                shop_id=self.shop_id
            ).first()
            
            if token_store:
                token_store.last_refresh = datetime.utcnow()
                token_store.refresh_count += 1
                session.commit()
    
    def _clear_tokens(self) -> None:
        """
        Clear all stored tokens (used when re-authentication is needed)
        
        This ensures the app doesn't try to use invalid tokens
        """
        # Clear from cache
        try:
            self.redis_client.delete(self._cache_key)
        except Exception as e:
            logger.warning(f"Failed to clear cache: {e}")
        
        # Clear from database
        with self.SessionLocal() as session:
            session.query(TokenStore).filter_by(
                shop_id=self.shop_id
            ).delete()
            session.commit()
        
        logger.info(f"Cleared all tokens for shop {self.shop_id}")
    
    def _start_refresh_monitor(self) -> None:
        """
        Start background thread to proactively refresh tokens
        
        Instead of waiting for a request to fail, this monitors
        token expiry and refreshes proactively during low activity
        """
        def monitor():
            while True:
                try:
                    # Check every 5 minutes
                    time.sleep(300)
                    
                    token_data = self._get_stored_tokens()
                    if token_data and self.oauth_handler.is_token_expired(token_data):
                        logger.info("Proactive token refresh triggered")
                        self._refresh_tokens(token_data)
                        
                except Exception as e:
                    logger.error(f"Refresh monitor error: {e}")
        
        # Start as daemon thread (dies when main program exits)
        monitor_thread = threading.Thread(target=monitor, daemon=True)
        monitor_thread.start()
        logger.debug("Started token refresh monitor")
    
    def get_token_info(self) -> Optional[Dict[str, Any]]:
        """
        Get information about current tokens (for debugging/monitoring)
        
        Returns token metadata without sensitive data
        """
        with self.SessionLocal() as session:
            token_store = session.query(TokenStore).filter_by(
                shop_id=self.shop_id
            ).first()
            
            if not token_store:
                return None
            
            token_data = self._get_cached_tokens() or self._get_stored_tokens()
            
            if not token_data:
                return None
            
            # Calculate time until expiry
            time_until_expiry = None
            if "obtained_at" in token_data and "expires_in" in token_data:
                expiry_time = token_data["obtained_at"] + token_data["expires_in"]
                time_until_expiry = expiry_time - int(time.time())
            
            return {
                "shop_id": self.shop_id,
                "last_updated": token_store.updated_at.isoformat(),
                "last_refresh": token_store.last_refresh.isoformat() if token_store.last_refresh else None,
                "refresh_count": token_store.refresh_count,
                "expires_in_seconds": time_until_expiry,
                "is_expired": self.oauth_handler.is_token_expired(token_data) if token_data else True,
            }
    
    def force_refresh(self) -> str:
        """
        Force a token refresh (useful for testing or manual intervention)
        
        Returns:
            New access token
        """
        token_data = self._get_stored_tokens()
        if not token_data:
            raise TokenExpiredError("No tokens to refresh")
        
        new_token_data = self._refresh_tokens(token_data)
        return new_token_data["access_token"]


# Singleton instance for easy access throughout the app
_token_manager_instance = None

def get_token_manager(shop_id: str = "default") -> TokenManager:
    """
    Get or create a TokenManager instance
    
    Using this function ensures we don't create multiple managers
    for the same shop, which could cause synchronization issues
    """
    global _token_manager_instance
    
    if _token_manager_instance is None or _token_manager_instance.shop_id != shop_id:
        _token_manager_instance = TokenManager(shop_id)
    
    return _token_manager_instance
```

## File: src/collectors/__init__.py
```py

```

## File: src/collectors/analytics_collector.py
```py
# src/collectors/analytics_collector.py

import logging
from datetime import datetime, date, timedelta
from typing import Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import func, and_, text, text

from src.models.database import get_db
from src.models.shop import Shop
from src.models.receipt import Receipt, Transaction
from src.models.analytics import ShopAnalytics, MetricPeriod

logger = logging.getLogger(__name__)

class AnalyticsCollector:
    """Calculates and stores aggregated analytics data."""

    def __init__(self):
        self.stats = {'daily_analytics_updated': 0, 'errors': 0}

    def collect(self, days_back: int = 1) -> Dict[str, Any]:
        logger.info(f"Starting analytics calculation for the last {days_back} day(s).")
        start_time = datetime.utcnow()

        try:
            with get_db() as db:
                shops = db.query(Shop).all()
                for shop in shops:
                    for i in range(days_back):
                        target_date = date.today() - timedelta(days=i)
                        self._calculate_daily_shop_analytics(db, shop.id, target_date)
                        self.stats['daily_analytics_updated'] += 1
                db.commit()

            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(f"Analytics calculation completed in {duration:.2f}s. Stats: {self.stats}")
            return {'success': True, 'duration': duration, 'stats': self.stats}

        except Exception as e:
            logger.error(f"Analytics calculation failed: {str(e)}", exc_info=True)
            self.stats['errors'] += 1
            return {'success': False, 'error': str(e), 'stats': self.stats}

    def _calculate_daily_shop_analytics(self, db: Session, shop_id: int, for_date: date):
        """Calculate and save daily analytics for a single shop and day."""
        start_time = datetime.combine(for_date, datetime.min.time())
        end_time = datetime.combine(for_date, datetime.max.time())

        # Find or create analytics record
        analytics = db.query(ShopAnalytics).filter(
            ShopAnalytics.shop_id == shop_id,
            ShopAnalytics.period_type == MetricPeriod.DAILY,
            ShopAnalytics.period_start == start_time
        ).first()

        if not analytics:
            analytics = ShopAnalytics(
                shop_id=shop_id,
                period_type=MetricPeriod.DAILY,
                period_start=start_time,
                period_end=end_time
            )
            db.add(analytics)

        # Aggregate data from receipts and transactions
        query = db.query(
            func.count(Receipt.id).label('orders_count'),
            func.sum(Transaction.quantity).label('units_sold'),
            func.sum(Receipt.grandtotal_cents).label('gross_revenue_cents')
        ).join(Transaction).filter(
            and_(
                Receipt.shop_id == shop_id,
                Receipt.created_timestamp >= start_time,
                Receipt.created_timestamp <= end_time,
                Receipt.is_paid == True
            )
        )
        
        result = query.one()

        analytics.orders_count = result.orders_count or 0
        analytics.units_sold = result.units_sold or 0
        analytics.gross_revenue_cents = result.gross_revenue_cents or 0
        
        if analytics.orders_count > 0:
            analytics.avg_order_value_cents = analytics.gross_revenue_cents / analytics.orders_count
        else:
            analytics.avg_order_value_cents = 0

        # Placeholder for other metrics
        # analytics.total_views = ... (This data is harder to get from Etsy API)
        
        analytics.calculate_performance_score()

```

## File: src/collectors/listing_collector.py
```py
# src/collectors/listing_collector.py

import logging
from datetime import datetime
from typing import Dict, Any
from decimal import Decimal

from sqlalchemy.orm import Session

from src.api.client import EtsyAPIClient
from src.models.database import get_db
from src.models.shop import get_or_create_shop
from src.models.listing import Listing, ListingVariation

logger = logging.getLogger(__name__)

class ListingCollector:
    """Collects and updates listing and inventory data from Etsy."""

    def __init__(self, shop_id: str = None):
        self.api_client = EtsyAPIClient(shop_id=shop_id)
        self.shop_id = shop_id
        self.stats = {'listings_processed': 0, 'inventory_updated': 0, 'errors': 0}

    def collect(self) -> Dict[str, Any]:
        logger.info("Starting listing data collection.")
        start_time = datetime.utcnow()

        try:
            if not self.shop_id:
                self.shop_id = self.api_client._get_current_shop_id()

            with get_db() as db:
                shop = get_or_create_shop(db, self.shop_id)
                all_listings_data = self.api_client.get_all_listings(shop_id=self.shop_id)
                self.stats['listings_processed'] = len(all_listings_data)

                for listing_data in all_listings_data:
                    self._process_listing(db, shop.id, listing_data)
                
                db.commit()

            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(f"Listing collection completed in {duration:.2f} seconds. Stats: {self.stats}")
            return {'success': True, 'duration': duration, 'stats': self.stats}

        except Exception as e:
            logger.error(f"Listing collection failed: {str(e)}", exc_info=True)
            self.stats['errors'] += 1
            return {'success': False, 'error': str(e), 'stats': self.stats}

    def _process_listing(self, db: Session, local_shop_id: int, listing_data: Dict[str, Any]):
        """Process a single listing and its inventory."""
        etsy_listing_id = str(listing_data['listing_id'])
        listing = db.query(Listing).filter_by(etsy_listing_id=etsy_listing_id).first()
        if not listing:
            listing = Listing(shop_id=local_shop_id)
            db.add(listing)

        listing.update_from_etsy_data(listing_data)
        
        # If the listing has variations, fetch detailed inventory
        if listing_data.get('has_variations', False):
            try:
                inventory_data = self.api_client.get_listing_inventory(listing.etsy_listing_id)
                self._update_inventory(db, listing, inventory_data)
                self.stats['inventory_updated'] += 1
            except Exception as e:
                logger.error(f"Failed to fetch inventory for listing {etsy_listing_id}: {e}")
                self.stats['errors'] += 1

    def _update_inventory(self, db: Session, listing: Listing, inventory_data: Dict[str, Any]):
        """Update inventory and variations for a listing."""
        # Clear existing variations to resync
        db.query(ListingVariation).filter_by(listing_id=listing.id).delete()
        
        products = inventory_data.get('products', [])
        for product_data in products:
            for prop in product_data.get('property_values', []):
                for i, value_id in enumerate(prop.get('value_ids', [])):
                    variation = ListingVariation(
                        listing_id=listing.id,
                        property_id=prop.get('property_id'),
                        property_name=prop.get('property_name'),
                        value_id=value_id,
                        value=prop.get('values', [])[i]
                    )
                    # Find corresponding offering for price/quantity
                    offering = self._find_offering(product_data, prop, value_id)
                    if offering:
                        variation.quantity = offering.get('quantity')
                        if 'price' in offering:
                             variation.price_diff_cents = int(Decimal(offering['price']['amount']) / Decimal(offering['price']['divisor']) * 100) - listing.price_cents
                    
                    db.add(variation)
    
    def _find_offering(self, product_data, prop, value_id):
        # Simplified logic to associate offerings with variations
        # A more robust solution might be needed for complex variation combinations
        if len(product_data.get('offerings', [])) == 1:
            return product_data['offerings'][0]
        return None # Placeholder for more complex logic

```

## File: src/collectors/receipt_collector.py
```py
# src/collectors/receipt_collector.py

import logging
from datetime import datetime, timedelta
from typing import Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import desc

from src.api.client import EtsyAPIClient
from src.models.database import get_db
from src.models.shop import get_or_create_shop
from src.models.receipt import Receipt, Transaction
from src.models.listing import Listing

logger = logging.getLogger(__name__)

class ReceiptCollector:
    """Collects and updates receipt and transaction data from Etsy."""

    def __init__(self, shop_id: str = None):
        self.api_client = EtsyAPIClient(shop_id=shop_id)
        self.shop_id = shop_id
        self.stats = {'receipts_processed': 0, 'transactions_processed': 0, 'errors': 0}

    def collect(self) -> Dict[str, Any]:
        logger.info("Starting receipt data collection.")
        start_time = datetime.utcnow()

        try:
            if not self.shop_id:
                self.shop_id = self.api_client._get_current_shop_id()

            with get_db() as db:
                shop = get_or_create_shop(db, self.shop_id)
                
                # Find the last receipt's creation date to avoid re-fetching everything
                last_receipt = db.query(Receipt).order_by(desc(Receipt.created_timestamp)).first()
                min_created = int(last_receipt.created_timestamp.timestamp()) + 1 if last_receipt else None

                all_receipts_data = self.api_client.get_shop_receipts(shop_id=self.shop_id, min_created=min_created, limit=100)
                
                # A proper implementation would handle pagination here. 
                # For simplicity, we process the first page.
                
                self.stats['receipts_processed'] = len(all_receipts_data.get('results', []))
                for receipt_data in all_receipts_data.get('results', []):
                    self._process_receipt(db, shop.id, receipt_data)
                
                db.commit()

            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(f"Receipt collection completed in {duration:.2f} seconds. Stats: {self.stats}")
            return {'success': True, 'duration': duration, 'stats': self.stats}

        except Exception as e:
            logger.error(f"Receipt collection failed: {str(e)}", exc_info=True)
            self.stats['errors'] += 1
            return {'success': False, 'error': str(e), 'stats': self.stats}

    def _process_receipt(self, db: Session, local_shop_id: int, receipt_data: Dict[str, Any]):
        """Process a single receipt and its transactions."""
        etsy_receipt_id = str(receipt_data['receipt_id'])
        receipt = db.query(Receipt).filter_by(etsy_receipt_id=etsy_receipt_id).first()
        if not receipt:
            receipt = Receipt(shop_id=local_shop_id)
            db.add(receipt)
        
        receipt.update_from_etsy_data(receipt_data)

        for transaction_data in receipt_data.get('transactions', []):
            self._process_transaction(db, receipt, transaction_data)
            self.stats['transactions_processed'] += 1
            
    def _process_transaction(self, db: Session, receipt: Receipt, transaction_data: Dict[str, Any]):
        etsy_transaction_id = str(transaction_data['transaction_id'])
        transaction = db.query(Transaction).filter_by(etsy_transaction_id=etsy_transaction_id).first()
        if not transaction:
            transaction = Transaction(receipt_id=receipt.id)
            db.add(transaction)
        
        # Link to local listing if it exists
        listing = db.query(Listing).filter_by(etsy_listing_id=str(transaction_data.get('listing_id'))).first()
        if listing:
            transaction.listing_id = listing.id

        transaction.update_from_etsy_data(transaction_data)

```

## File: src/collectors/shop_collector.py
```py
"""
Shop Data Collector
Fetches and updates shop information from Etsy API
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

from sqlalchemy.orm import Session

from config.settings import settings
from src.api.client import EtsyAPIClient, EtsyAPIError
from src.models.database import get_db
from src.models.shop import Shop, ShopHistory, ShopSection, get_or_create_shop
from src.models.analytics import generate_alert, Alert

logger = logging.getLogger(__name__)


class ShopCollector:
    """
    Collects and updates shop data from Etsy
    
    This collector handles:
    1. Fetching current shop information
    2. Updating the database with changes
    3. Creating historical snapshots
    4. Generating alerts for important changes
    
    It's designed to be run periodically (e.g., every hour) to keep
    your local data in sync with Etsy.
    """
    
    def __init__(self, shop_id: Optional[str] = None):
        """
        Initialize the shop collector
        
        Args:
            shop_id: Etsy shop ID to collect data for
                    If not provided, will fetch from API
        """
        self.api_client = EtsyAPIClient(shop_id=shop_id)
        self.shop_id = shop_id
        self.stats = {
            'shops_updated': 0,
            'sections_updated': 0,
            'errors': 0,
            'alerts_generated': 0
        }
    
    def collect(self) -> Dict[str, Any]:
        """
        Main collection method - orchestrates the entire process
        
        Returns:
            Dictionary with collection statistics and any errors
        """
        logger.info("Starting shop data collection")
        start_time = datetime.utcnow()
        
        try:
            # Get or discover shop ID
            if not self.shop_id:
                self.shop_id = self._discover_shop_id()
            
            # Collect shop data
            shop_data = self._fetch_shop_data()
            
            # Update database
            with get_db() as db:
                shop = self._update_shop(db, shop_data)
                
                # Collect sections if available
                sections_data = self._fetch_sections_data()
                if sections_data:
                    self._update_sections(db, shop, sections_data)
                
                # Create historical snapshot
                self._create_snapshot(db, shop)
                
                # Check for alerts
                self._check_shop_alerts(db, shop)
                
                db.commit()
            
            # Calculate duration
            duration = (datetime.utcnow() - start_time).total_seconds()
            
            logger.info(f"Shop collection completed in {duration:.2f} seconds")
            logger.info(f"Stats: {self.stats}")
            
            return {
                'success': True,
                'duration': duration,
                'stats': self.stats,
                'shop_id': self.shop_id
            }
            
        except Exception as e:
            logger.error(f"Shop collection failed: {str(e)}", exc_info=True)
            self.stats['errors'] += 1
            
            return {
                'success': False,
                'error': str(e),
                'stats': self.stats
            }
    
    def _discover_shop_id(self) -> str:
        """
        Discover shop ID from authenticated user
        
        This is useful when you don't know your shop ID yet.
        It fetches the current user's information and extracts their shop ID.
        """
        logger.info("Discovering shop ID from authenticated user")
        
        try:
            # This will call the /users/me endpoint
            shop_id = self.api_client._get_current_shop_id()
            logger.info(f"Discovered shop ID: {shop_id}")
            return shop_id
            
        except EtsyAPIError as e:
            logger.error(f"Failed to discover shop ID: {e}")
            raise
    
    def _fetch_shop_data(self) -> Dict[str, Any]:
        """
        Fetch shop information from Etsy API
        
        Makes the actual API call to get shop details.
        Includes error handling and logging.
        """
        logger.debug(f"Fetching shop data for shop_id: {self.shop_id}")
        
        try:
            shop_data = self.api_client.get_shop(self.shop_id)
            logger.debug(f"Retrieved shop: {shop_data.get('shop_name', 'Unknown')}")
            return shop_data
            
        except EtsyAPIError as e:
            logger.error(f"Failed to fetch shop data: {e}")
            raise
    
    def _fetch_sections_data(self) -> Optional[List[Dict[str, Any]]]:
        """
        Fetch shop sections (categories) from Etsy API
        
        Sections help organize products within a shop.
        Not all shops use sections, so this might return None.
        """
        logger.debug("Fetching shop sections")
        
        try:
            endpoint = f"/shops/{self.shop_id}/sections"
            response = self.api_client._make_request("GET", endpoint)
            data = self.api_client._handle_response(response)
            
            sections = data.get('results', [])
            logger.debug(f"Found {len(sections)} sections")
            return sections
            
        except EtsyAPIError as e:
            logger.warning(f"Failed to fetch sections: {e}")
            return None
    
    def _update_shop(self, db: Session, shop_data: Dict[str, Any]) -> Shop:
        """
        Update shop record in database
        
        This method:
        1. Finds or creates the shop record
        2. Detects what changed
        3. Updates the record
        4. Logs significant changes
        """
        # Get or create shop
        shop = get_or_create_shop(db, str(shop_data['shop_id']))
        
        # Track changes for logging
        changes = []
        
        # Check for significant changes before update
        if shop.shop_name and shop.shop_name != shop_data.get('shop_name'):
            changes.append(f"Name: '{shop.shop_name}' → '{shop_data.get('shop_name')}'")
        
        if shop.is_vacation != shop_data.get('is_vacation', False):
            vacation_status = "ON" if shop_data.get('is_vacation') else "OFF"
            changes.append(f"Vacation mode: {vacation_status}")
        
        old_active = shop.listing_active_count or 0
        new_active = shop_data.get('listing_active_count', 0)
        if abs(old_active - new_active) > 5:  # Significant change
            changes.append(f"Active listings: {old_active} → {new_active}")
        
        # Update shop data
        shop.update_from_etsy_data(shop_data)
        
        # Log changes
        if changes:
            logger.info(f"Shop '{shop.shop_name}' changes: {'; '.join(changes)}")
        
        self.stats['shops_updated'] += 1
        return shop
    
    def _update_sections(self, db: Session, shop: Shop, sections_data: List[Dict[str, Any]]):
        """
        Update shop sections in database
        
        Sections can be added, removed, or reordered by shop owners,
        so we need to handle all these cases.
        """
        # Get existing sections
        existing_sections = {s.etsy_section_id: s for s in 
                           db.query(ShopSection).filter_by(shop_id=shop.id).all()}
        
        seen_ids = set()
        
        for section_data in sections_data:
            section_id = str(section_data['section_id'])
            seen_ids.add(section_id)
            
            if section_id in existing_sections:
                # Update existing section
                section = existing_sections[section_id]
                section.title = section_data['title']
                section.rank = section_data.get('rank', 0)
                section.active_listing_count = section_data.get('active_listing_count', 0)
            else:
                # Create new section
                section = ShopSection(
                    shop_id=shop.id,
                    etsy_section_id=section_id,
                    title=section_data['title'],
                    rank=section_data.get('rank', 0),
                    active_listing_count=section_data.get('active_listing_count', 0)
                )
                db.add(section)
                logger.info(f"Added new section: {section.title}")
        
        # Remove sections that no longer exist
        for section_id, section in existing_sections.items():
            if section_id not in seen_ids:
                logger.info(f"Removing deleted section: {section.title}")
                db.delete(section)
        
        self.stats['sections_updated'] = len(sections_data)
    
    def _create_snapshot(self, db: Session, shop: Shop):
        """
        Create historical snapshot of current shop state
        
        Snapshots allow you to track changes over time and
        generate trend reports.
        """
        # Check if we already have a snapshot for today
        today = datetime.utcnow().date()
        existing_snapshot = db.query(ShopHistory).filter(
            ShopHistory.shop_id == shop.id,
            func.date(ShopHistory.snapshot_date) == today,
            ShopHistory.snapshot_type == 'daily'
        ).first()
        
        if existing_snapshot:
            # Update existing snapshot
            existing_snapshot.listing_active_count = shop.listing_active_count
            existing_snapshot.listing_inactive_count = shop.listing_inactive_count
            existing_snapshot.favorites_count = shop.favorites_count
            logger.debug("Updated existing daily snapshot")
        else:
            # Create new snapshot
            snapshot = ShopHistory.create_snapshot(shop, 'daily')
            db.add(snapshot)
            logger.debug("Created new daily snapshot")
    
    def _check_shop_alerts(self, db: Session, shop: Shop):
        """
        Check for conditions that should generate alerts
        
        This method implements business rules for when to alert
        the shop owner about important conditions.
        """
        alerts_generated = []
        
        # Check 1: Vacation mode
        if shop.is_vacation:
            # Check if we already have an active vacation alert
            existing_alert = db.query(Alert).filter(
                Alert.shop_id == shop.id,
                Alert.alert_type == 'vacation_mode',
                Alert.is_resolved == False
            ).first()
            
            if not existing_alert:
                alert = generate_alert(
                    db=db,
                    shop_id=shop.id,
                    alert_type='vacation_mode',
                    severity='warning',
                    title='Shop is in Vacation Mode',
                    message=f'Your shop has been in vacation mode since {shop.updated_at}. '
                           f'Customers cannot make purchases while vacation mode is active.',
                    suggested_action='Consider turning off vacation mode if you\'re ready to accept orders.'
                )
                alerts_generated.append(alert)
        
        # Check 2: Low active listings
        if shop.listing_active_count < 10:
            # Small shops might have fewer listings by design
            # Only alert if there's been a significant drop
            history = db.query(ShopHistory).filter(
                ShopHistory.shop_id == shop.id,
                ShopHistory.snapshot_date >= datetime.utcnow() - timedelta(days=7)
            ).order_by(ShopHistory.snapshot_date).first()
            
            if history and history.listing_active_count > shop.listing_active_count * 2:
                alert = generate_alert(
                    db=db,
                    shop_id=shop.id,
                    alert_type='low_active_listings',
                    severity='warning',
                    title='Significant Drop in Active Listings',
                    message=f'Active listings dropped from {history.listing_active_count} '
                           f'to {shop.listing_active_count} in the past week.',
                    metric_name='listing_active_count',
                    metric_value=shop.listing_active_count,
                    threshold_value=10,
                    suggested_action='Review expired or sold out listings and consider relisting.'
                )
                alerts_generated.append(alert)
        
        # Check 3: Stagnant favorites (no growth)
        if shop.favorites_count > 100:  # Only for established shops
            week_ago = datetime.utcnow() - timedelta(days=7)
            old_snapshot = db.query(ShopHistory).filter(
                ShopHistory.shop_id == shop.id,
                ShopHistory.snapshot_date <= week_ago
            ).order_by(ShopHistory.snapshot_date.desc()).first()
            
            if old_snapshot and old_snapshot.favorites_count >= shop.favorites_count:
                alert = generate_alert(
                    db=db,
                    shop_id=shop.id,
                    alert_type='stagnant_growth',
                    severity='info',
                    title='Shop Favorites Not Growing',
                    message=f'Shop favorites have not increased in the past week '
                           f'(still at {shop.favorites_count}).',
                    metric_name='favorites_count',
                    metric_value=shop.favorites_count,
                    suggested_action='Consider promoting your shop or adding new products to attract attention.'
                )
                alerts_generated.append(alert)
        
        # Update statistics
        self.stats['alerts_generated'] = len(alerts_generated)
        
        if alerts_generated:
            logger.info(f"Generated {len(alerts_generated)} alerts")
            for alert in alerts_generated:
                logger.debug(f"Alert: {alert.title}")
    
    def collect_historical_data(self, days_back: int = 30) -> Dict[str, Any]:
        """
        Collect historical data for trend analysis
        
        This method would typically be used during initial setup
        to backfill historical data if available from Etsy's API.
        
        Note: Etsy's API has limited historical data access,
        so this might not get everything you want.
        """
        logger.info(f"Collecting historical data for {days_back} days")
        
        # This is a placeholder - Etsy's API doesn't provide
        # extensive historical data, but you could:
        # 1. Fetch recent orders to build sales history
        # 2. Use current snapshot as starting point
        # 3. Gradually build history going forward
        
        return {
            'message': 'Historical data collection not fully implemented',
            'note': 'Etsy API has limited historical data access'
        }


# Convenience function for running the collector
def run_shop_collection(shop_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Run a single shop collection cycle
    
    This is what you'd call from a scheduler or manually
    to update shop data.
    
    Args:
        shop_id: Etsy shop ID (optional)
        
    Returns:
        Collection results dictionary
    """
    collector = ShopCollector(shop_id)
    return collector.collect()


# Example of how to use in a scheduled task
if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run collection
    result = run_shop_collection()
    
    if result['success']:
        print(f"✓ Shop collection successful!")
        print(f"  - Duration: {result['duration']:.2f} seconds")
        print(f"  - Shops updated: {result['stats']['shops_updated']}")
        print(f"  - Alerts generated: {result['stats']['alerts_generated']}")
    else:
        print(f"✗ Shop collection failed: {result['error']}")
        print(f"  - Errors: {result['stats']['errors']}")
```

## File: src/models/__init__.py
```py

```

## File: src/models/analytics.py
```py
"""
Analytics Models
Store aggregated metrics and performance data for business intelligence
"""

from datetime import datetime, date, timedelta
from typing import Optional, List, Dict, Any
from decimal import Decimal
from enum import Enum

from sqlalchemy import select, and_, func, case
from sqlalchemy.orm import Session

from .database import (
    Base, Column, Integer, String, Float, Boolean, DateTime, Date, Text, JSON,
    ForeignKey, Index, UniqueConstraint, relationship, TimestampMixin
)

class MetricPeriod(str, Enum):
    """Time periods for metric aggregation"""
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"


class ShopAnalytics(Base, TimestampMixin):
    """
    Aggregated analytics for the entire shop
    
    This model stores pre-calculated metrics at different time granularities,
    making it fast to generate dashboards and reports without querying
    massive amounts of raw data.
    """
    __tablename__ = "shop_analytics"
    
    id = Column(Integer, primary_key=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False)
    
    # Time period
    period_type = Column(String(20), nullable=False)  # daily, weekly, monthly
    period_start = Column(DateTime, nullable=False)
    period_end = Column(DateTime, nullable=False)
    
    # Traffic metrics
    total_views = Column(Integer, default=0)
    unique_visitors = Column(Integer, default=0)  # If available
    listing_views = Column(Integer, default=0)
    shop_home_views = Column(Integer, default=0)
    
    # Engagement metrics
    total_favorites = Column(Integer, default=0)
    new_favorites = Column(Integer, default=0)
    removed_favorites = Column(Integer, default=0)
    
    # Sales metrics
    orders_count = Column(Integer, default=0)
    units_sold = Column(Integer, default=0)
    
    # Revenue metrics (in cents)
    gross_revenue_cents = Column(Integer, default=0)
    net_revenue_cents = Column(Integer, default=0)  # After fees
    shipping_revenue_cents = Column(Integer, default=0)
    
    # Average metrics
    avg_order_value_cents = Column(Integer, default=0)
    avg_items_per_order = Column(Float, default=0)
    
    # Conversion metrics
    conversion_rate = Column(Float, default=0)  # orders/views
    favorite_to_sale_rate = Column(Float, default=0)
    cart_abandonment_rate = Column(Float, default=0)  # If trackable
    
    # Product metrics
    active_listings_count = Column(Integer, default=0)
    new_listings_count = Column(Integer, default=0)
    sold_out_count = Column(Integer, default=0)
    
    # Customer metrics
    new_customers_count = Column(Integer, default=0)
    returning_customers_count = Column(Integer, default=0)
    customer_retention_rate = Column(Float, default=0)
    
    # Top performers (stored as JSON)
    top_viewed_listings = Column(JSON)  # [{listing_id, views}, ...]
    top_selling_listings = Column(JSON)  # [{listing_id, units_sold, revenue}, ...]
    top_search_terms = Column(JSON)  # If available from Etsy
    
    # Calculated scores
    performance_score = Column(Float)  # Custom performance metric
    
    # Relationships
    shop = relationship("Shop", back_populates="analytics")
    
    # Indexes for efficient querying
    __table_args__ = (
        UniqueConstraint('shop_id', 'period_type', 'period_start', name='uq_shop_analytics_period'),
        Index('idx_shop_analytics_period', 'shop_id', 'period_type', 'period_start'),
        Index('idx_shop_analytics_date_range', 'shop_id', 'period_start', 'period_end'),
    )
    
    def __repr__(self):
        return f"<ShopAnalytics(shop_id={self.shop_id}, period={self.period_type}, start={self.period_start})>"
    
    @property
    def gross_revenue(self) -> Decimal:
        """Get gross revenue as decimal"""
        return Decimal(self.gross_revenue_cents) / 100
    
    @property
    def net_revenue(self) -> Decimal:
        """Get net revenue as decimal"""
        return Decimal(self.net_revenue_cents) / 100
    
    @property
    def avg_order_value(self) -> Decimal:
        """Get average order value as decimal"""
        return Decimal(self.avg_order_value_cents) / 100
    
    def calculate_performance_score(self):
        """
        Calculate a custom performance score (0-100)
        
        This combines multiple metrics into a single score
        that represents overall shop health and performance.
        """
        score = 0
        
        # Conversion rate component (0-40 points)
        if self.conversion_rate > 0:
            # Typical Etsy conversion rates are 1-3%
            conversion_score = min(40, (self.conversion_rate / 0.03) * 40)
            score += conversion_score
        
        # Revenue growth component (0-30 points)
        # Would need historical data to calculate properly
        revenue_score = 15  # Placeholder
        score += revenue_score
        
        # Customer retention component (0-20 points)
        if self.customer_retention_rate > 0:
            retention_score = min(20, self.customer_retention_rate * 20)
            score += retention_score
        
        # Inventory health component (0-10 points)
        if self.active_listings_count > 0:
            inventory_score = max(0, 10 - (self.sold_out_count / self.active_listings_count) * 10)
            score += inventory_score
        
        self.performance_score = round(score, 2)


class ListingAnalytics(Base, TimestampMixin):
    """
    Detailed analytics for individual listings
    
    This provides deeper insights into individual product performance,
    helping identify which products drive your business.
    """
    __tablename__ = "listing_analytics"
    
    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    
    # Time period
    period_type = Column(String(20), nullable=False)
    period_start = Column(DateTime, nullable=False)
    period_end = Column(DateTime, nullable=False)
    
    # Traffic and engagement
    views = Column(Integer, default=0)
    favorites_added = Column(Integer, default=0)
    favorites_removed = Column(Integer, default=0)
    
    # Sales performance
    units_sold = Column(Integer, default=0)
    revenue_cents = Column(Integer, default=0)
    
    # Calculated metrics
    conversion_rate = Column(Float, default=0)
    view_to_favorite_rate = Column(Float, default=0)
    
    # Position metrics
    search_impressions = Column(Integer, default=0)  # If available
    avg_search_position = Column(Float)  # If available
    
    # Inventory metrics
    stock_level_start = Column(Integer)
    stock_level_end = Column(Integer)
    stockout_days = Column(Integer, default=0)
    
    # Price metrics
    price_changes_count = Column(Integer, default=0)
    avg_price_cents = Column(Integer)
    
    # Competition metrics (if tracking)
    market_position = Column(Integer)  # Rank within category
    
    # Relationships
    listing = relationship("Listing")
    
    __table_args__ = (
        UniqueConstraint('listing_id', 'period_type', 'period_start', name='uq_listing_analytics_period'),
        Index('idx_listing_analytics_period', 'listing_id', 'period_type', 'period_start'),
    )
    
    def __repr__(self):
        return f"<ListingAnalytics(listing_id={self.listing_id}, period={self.period_type})>"


class CategoryAnalytics(Base, TimestampMixin):
    """
    Analytics by product category/section
    
    Helps understand which categories perform best in your shop.
    """
    __tablename__ = "category_analytics"
    
    id = Column(Integer, primary_key=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False)
    section_id = Column(Integer, ForeignKey("shop_sections.id"), nullable=True)
    
    # Category identification
    category_name = Column(String(200))
    taxonomy_id = Column(Integer)  # Etsy's category ID
    
    # Time period
    period_type = Column(String(20), nullable=False)
    period_start = Column(DateTime, nullable=False)
    period_end = Column(DateTime, nullable=False)
    
    # Metrics
    listing_count = Column(Integer, default=0)
    total_views = Column(Integer, default=0)
    total_sales = Column(Integer, default=0)
    revenue_cents = Column(Integer, default=0)
    avg_price_cents = Column(Integer, default=0)
    conversion_rate = Column(Float, default=0)
    
    # Share of shop performance
    revenue_share = Column(Float, default=0)  # % of shop revenue
    sales_share = Column(Float, default=0)  # % of shop sales
    
    __table_args__ = (
        Index('idx_category_analytics', 'shop_id', 'period_type', 'period_start'),
    )


class CustomerAnalytics(Base, TimestampMixin):
    """
    Customer behavior analytics
    
    Track customer patterns to improve retention and targeting.
    """
    __tablename__ = "customer_analytics"
    
    id = Column(Integer, primary_key=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False)
    
    # Time period
    period_type = Column(String(20), nullable=False)
    period_start = Column(DateTime, nullable=False)
    period_end = Column(DateTime, nullable=False)
    
    # Customer segments
    total_customers = Column(Integer, default=0)
    new_customers = Column(Integer, default=0)
    returning_customers = Column(Integer, default=0)
    
    # Purchase behavior
    single_purchase_customers = Column(Integer, default=0)
    multi_purchase_customers = Column(Integer, default=0)
    avg_purchases_per_customer = Column(Float, default=0)
    
    # Value metrics
    avg_customer_lifetime_value_cents = Column(Integer, default=0)
    avg_order_value_new_cents = Column(Integer, default=0)
    avg_order_value_returning_cents = Column(Integer, default=0)
    
    # Geographic distribution (if available)
    top_countries = Column(JSON)  # [{country, customer_count, revenue}, ...]
    top_states = Column(JSON)  # For US customers
    
    # Product preferences
    top_first_purchases = Column(JSON)  # Products that bring in new customers
    
    __table_args__ = (
        UniqueConstraint('shop_id', 'period_type', 'period_start', name='uq_customer_analytics_period'),
        Index('idx_customer_analytics', 'shop_id', 'period_type', 'period_start'),
    )


class Alert(Base, TimestampMixin):
    """
    System-generated alerts based on analytics
    
    This model stores alerts that the system generates when
    it detects important conditions or anomalies.
    """
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=True)
    
    # Alert details
    alert_type = Column(String(50), nullable=False)  # low_stock, high_demand, price_anomaly, etc.
    severity = Column(String(20), nullable=False)  # info, warning, critical
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    
    # Alert data
    metric_name = Column(String(100))
    metric_value = Column(Float)
    threshold_value = Column(Float)
    
    # Status
    is_read = Column(Boolean, default=False)
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime)
    resolved_by = Column(String(100))  # manual, automatic, ignored
    
    # Actions
    suggested_action = Column(Text)
    action_taken = Column(Text)
    
    # Additional context
    context_data = Column(JSON)
    
    # Relationships
    shop = relationship("Shop")
    listing = relationship("Listing")
    
    __table_args__ = (
        Index('idx_alert_shop_status', 'shop_id', 'is_resolved', 'created_at'),
        Index('idx_alert_type', 'alert_type', 'severity'),
    )
    
    def __repr__(self):
        return f"<Alert(type='{self.alert_type}', severity='{self.severity}', resolved={self.is_resolved})>"


# Analytics calculation functions

def calculate_shop_daily_analytics(db: Session, shop_id: int, date: date) -> ShopAnalytics:
    """
    Calculate daily analytics for a shop
    
    This aggregates data from various sources to create
    a comprehensive daily analytics record.
    """
    start_time = datetime.combine(date, datetime.min.time())
    end_time = datetime.combine(date, datetime.max.time())
    
    analytics = ShopAnalytics(
        shop_id=shop_id,
        period_type=MetricPeriod.DAILY,
        period_start=start_time,
        period_end=end_time
    )
    
    # Calculate metrics from source data
    # This is a simplified example - real implementation would query
    # transaction data, view logs, etc.
    
    # Get listing metrics
    from .listing import Listing
    active_listings = db.query(func.count(Listing.id)).filter(
        and_(
            Listing.shop_id == shop_id,
            Listing.state == 'active'
        )
    ).scalar()
    analytics.active_listings_count = active_listings or 0
    
    # Calculate performance score
    analytics.calculate_performance_score()
    
    return analytics


def generate_alert(db: Session,
                  shop_id: int,
                  alert_type: str,
                  severity: str,
                  title: str,
                  message: str,
                  **kwargs) -> Alert:
    """
    Create a new alert
    
    This is called by various monitoring processes when they
    detect conditions that need human attention.
    """
    alert = Alert(
        shop_id=shop_id,
        alert_type=alert_type,
        severity=severity,
        title=title,
        message=message,
        listing_id=kwargs.get('listing_id'),
        metric_name=kwargs.get('metric_name'),
        metric_value=kwargs.get('metric_value'),
        threshold_value=kwargs.get('threshold_value'),
        suggested_action=kwargs.get('suggested_action'),
        context_data=kwargs.get('context_data')
    )
    
    db.add(alert)
    return alert


def get_analytics_summary(db: Session, 
                         shop_id: int, 
                         days: int = 30) -> Dict[str, Any]:
    """
    Get a comprehensive analytics summary
    
    This provides a high-level overview of shop performance
    over the specified period.
    """
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)
    
    # Get the most recent analytics records
    recent_analytics = db.query(ShopAnalytics).filter(
        and_(
            ShopAnalytics.shop_id == shop_id,
            ShopAnalytics.period_type == MetricPeriod.DAILY,
            ShopAnalytics.period_start >= start_date
        )
    ).all()
    
    if not recent_analytics:
        return {"error": "No analytics data available"}
    
    # Aggregate metrics
    total_revenue = sum(a.gross_revenue_cents for a in recent_analytics)
    total_orders = sum(a.orders_count for a in recent_analytics)
    total_views = sum(a.total_views for a in recent_analytics)
    
    # Calculate averages
    avg_daily_revenue = total_revenue / len(recent_analytics)
    avg_daily_orders = total_orders / len(recent_analytics)
    avg_conversion_rate = sum(a.conversion_rate for a in recent_analytics) / len(recent_analytics)
    
    # Find best performing day
    best_day = max(recent_analytics, key=lambda a: a.gross_revenue_cents)
    
    return {
        "period_days": days,
        "data_points": len(recent_analytics),
        "totals": {
            "revenue": float(Decimal(total_revenue) / 100),
            "orders": total_orders,
            "views": total_views
        },
        "averages": {
            "daily_revenue": float(Decimal(avg_daily_revenue) / 100),
            "daily_orders": avg_daily_orders,
            "conversion_rate": avg_conversion_rate
        },
        "best_day": {
            "date": best_day.period_start.isoformat(),
            "revenue": float(best_day.gross_revenue),
            "orders": best_day.orders_count
        }
    }
```

## File: src/models/database.py
```py
"""
Database connection and base model setup
Provides the foundation for all database operations
"""

import logging

from sqlalchemy import (text, 
    create_engine, MetaData, event, inspect, text,
    Column, Integer, String, Float, Boolean, DateTime, Text, JSON,
    ForeignKey, Index, UniqueConstraint, CheckConstraint, Date
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship, backref
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.pool import Pool
from sqlalchemy.sql import func
from contextlib import contextmanager
from datetime import datetime
import json

from config.settings import settings

logger = logging.getLogger(__name__)

# Create database engine with connection pooling
# Connection pooling is like having a set of pre-opened database connections
# ready to use, which is much faster than opening a new connection each time
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=settings.DATABASE_POOL_SIZE,  # Number of connections to maintain
    max_overflow=settings.DATABASE_MAX_OVERFLOW,  # Extra connections when needed
    pool_pre_ping=True,  # Test connections before using them
    echo=settings.database_echo,  # Log SQL queries in debug mode
)

# Configure connection pool logging
@event.listens_for(Pool, "connect")
def set_sqlite_pragma(dbapi_conn, connection_record):
    """
    Set up database connection parameters
    
    This runs whenever a new connection is created, ensuring
    each connection is properly configured for our needs.
    """
    # If using SQLite (for development), enable foreign keys
    if 'sqlite' in settings.DATABASE_URL:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

# Create session factory
# Sessions are like conversations with the database - you start one,
# make your changes, then commit or rollback
SessionLocal = sessionmaker(
    autocommit=False,  # We'll explicitly commit when ready
    autoflush=False,   # Don't automatically sync to database
    bind=engine
)

# Base class for all models
# This provides common functionality that all our models will inherit
Base = declarative_base()

# Naming convention for database constraints
# This ensures consistent, predictable names for foreign keys, indexes, etc.
Base.metadata.naming_convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s"
}

@contextmanager
def get_db() -> Session:
    """
    Provide a transactional scope for database operations
    
    This is a context manager that ensures:
    1. Sessions are properly closed after use
    2. Transactions are rolled back on errors
    3. Resources are cleaned up
    
    Usage:
        with get_db() as db:
            user = db.query(User).first()
            # Database session automatically closes when done
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()  # Commit if no exception
    except Exception:
        db.rollback()  # Rollback on any error
        raise
    finally:
        db.close()  # Always close the session

def init_db():
    """
    Initialize database with all tables
    
    Call this once when setting up your application
    to create all the necessary database tables.
    """
    logger.info("Creating database tables...")
    
    # Import all models to ensure they're registered
    from . import shop, listing, analytics
    
    # Create all tables
    Base.metadata.create_all(bind=engine)
    
    logger.info("Database initialization complete")

def drop_all_tables():
    """
    Drop all tables (use with caution!)
    
    This is useful for development/testing but should
    never be called in production as it deletes all data.
    """
    logger.warning("Dropping all database tables...")
    Base.metadata.drop_all(bind=engine)
    logger.warning("All tables dropped")

class DatabaseHealth:
    """
    Database health check utilities
    
    These methods help monitor database connectivity and performance,
    essential for a reliable monitoring system.
    """
    
    @staticmethod
    def check_connection() -> bool:
        """
        Test database connectivity
        
        Returns:
            True if database is accessible
        """
        try:
            with engine.connect() as conn:
                result = conn.execute(text("SELECT 1"))
                result.close()
            return True
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return False
    
    @staticmethod
    def get_connection_pool_status() -> dict:
        """
        Get connection pool statistics
        
        Helps monitor if you're running out of connections
        or if connections are being held too long.
        
        Returns:
            Dict with pool statistics
        """
        pool = engine.pool
        return {
            "size": pool.size(),
            "checked_in": pool.checkedin(),
            "checked_out": pool.checkedout(),
            "overflow": pool.overflow(),
            "total": pool.size() + pool.overflow()
        }
    
    @staticmethod
    def get_table_sizes() -> dict:
        """
        Get size of all tables in the database
        
        Useful for monitoring data growth and identifying
        tables that might need cleanup or optimization.
        
        Returns:
            Dict mapping table names to row counts
        """
        sizes = {}
        
        with get_db() as db:
            # Get all table names
            inspector = inspect(engine)
            tables = inspector.get_table_names()
            
            for table in tables:
                try:
                    # Count rows in each table
                    result = db.execute(text(f"SELECT COUNT(*) FROM {table}"))
                    count = result.scalar()
                    sizes[table] = count
                except Exception as e:
                    logger.error(f"Error counting rows in {table}: {e}")
                    sizes[table] = -1
        
        return sizes

# Common mixins for shared functionality
class TimestampMixin:
    """
    Add created_at and updated_at timestamps to any model
    
    This is a mixin - a class that provides specific functionality
    that can be mixed into other classes. It ensures consistent
    timestamp handling across all models.
    """
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

class SoftDeleteMixin:
    """
    Add soft delete functionality to any model
    
    Soft delete means marking records as deleted without actually
    removing them from the database. This is useful for:
    1. Audit trails
    2. Recovering accidentally deleted data
    3. Historical analysis
    """
    deleted_at = Column(DateTime, nullable=True)
    is_deleted = Column(Boolean, default=False, nullable=False)
    
    def soft_delete(self):
        """Mark record as deleted without removing it"""
        self.deleted_at = datetime.utcnow()
        self.is_deleted = True
    
    def restore(self):
        """Restore a soft-deleted record"""
        self.deleted_at = None
        self.is_deleted = False

# Re-export commonly used items for convenience
__all__ = [
    'Base', 'engine', 'SessionLocal', 'get_db', 'init_db',
    'Column', 'Integer', 'String', 'Float', 'Boolean', 'DateTime', 'Text', 'JSON',
    'ForeignKey', 'Index', 'UniqueConstraint', 'CheckConstraint', 'Date',
    'relationship', 'backref', 'hybrid_property', 'func',
    'TimestampMixin', 'SoftDeleteMixin', 'inspect'
]
```

## File: src/models/listing.py
```py
"""
Listing Model
Represents Etsy product listings with full detail tracking
"""

from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple
from decimal import Decimal

from sqlalchemy import select, and_, or_, func
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import ARRAY

from .database import (
    Base, Column, Integer, String, Float, Boolean, DateTime, Text, JSON,
    ForeignKey, Index, UniqueConstraint, relationship, TimestampMixin
)

class Listing(Base, TimestampMixin):
    """
    Product listing entity
    
    This model represents a single product in your Etsy shop.
    It stores all the details customers see, plus metadata for
    tracking performance and managing inventory.
    
    Etsy listings can be complex with variations, multiple images,
    and various states, so this model is comprehensive.
    """
    __tablename__ = "listings"
    
    # Primary identification
    id = Column(Integer, primary_key=True)
    etsy_listing_id = Column(String(50), unique=True, nullable=False, index=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False)
    
    # Basic listing information
    title = Column(String(500), nullable=False)
    description = Column(Text)
    
    # State and visibility
    state = Column(String(20), nullable=False)  # active, inactive, sold_out, draft, expired
    is_customizable = Column(Boolean, default=False)
    is_digital = Column(Boolean, default=False)
    is_supply = Column(Boolean, default=False)  # Craft supply vs finished product
    
    # Categorization
    section_id = Column(Integer, ForeignKey("shop_sections.id"), nullable=True)
    taxonomy_id = Column(Integer)  # Etsy's category system
    
    # Pricing (stored as cents to avoid float precision issues)
    price_cents = Column(Integer, nullable=False)
    currency_code = Column(String(3), nullable=False)
    
    # Inventory
    quantity = Column(Integer, default=0)
    sku = Column(String(100))
    
    # Manufacturing and processing
    processing_min_days = Column(Integer)
    processing_max_days = Column(Integer)
    who_made = Column(String(20))  # i_did, someone_else, collective
    when_made = Column(String(20))  # made_to_order, 2020_2023, 2010_2019, etc.
    is_vintage = Column(Boolean, default=False)
    
    # Shipping
    ships_from_country = Column(String(2))  # ISO country code
    shipping_profile_id = Column(String(50))
    
    # Tags and materials (stored as JSON arrays)
    tags = Column(JSON)  # List of tags
    materials = Column(JSON)  # List of materials
    styles = Column(JSON)  # List of style tags
    
    # Metrics
    views = Column(Integer, default=0)
    favorites = Column(Integer, default=0)
    
    # Images
    primary_image_url = Column(String(500))
    image_urls = Column(JSON)  # List of all image URLs
    
    # Dates
    created_timestamp = Column(DateTime)  # When created on Etsy
    updated_timestamp = Column(DateTime)  # Last updated on Etsy
    published_timestamp = Column(DateTime)  # When first published
    last_modified_timestamp = Column(DateTime)  # Any modification
    ending_timestamp = Column(DateTime)  # For listings that expire
    
    # SEO and visibility
    url = Column(String(500))  # Listing URL on Etsy
    featured_rank = Column(Integer)  # If featured in shop
    
    # Additional data
    meta_data = Column(JSON)  # Extra fields from Etsy
    last_synced = Column(DateTime)  # When we last pulled from Etsy
    
    # Relationships
    shop = relationship("Shop", back_populates="listings")
    section = relationship("ShopSection", back_populates="listings")
    variations = relationship("ListingVariation", back_populates="listing", cascade="all, delete-orphan")
    inventory_history = relationship("InventoryHistory", back_populates="listing", lazy="dynamic")
    listing_history = relationship("ListingHistory", back_populates="listing", lazy="dynamic")
    performance_metrics = relationship("ListingPerformance", back_populates="listing", lazy="dynamic")
    transactions = relationship("Transaction", back_populates="listing", lazy="dynamic")
    
    # Indexes for common queries
    __table_args__ = (
        Index('idx_listing_shop_state', 'shop_id', 'state'),
        Index('idx_listing_updated', 'last_synced'),
        Index('idx_listing_price', 'price_cents'),
        Index('idx_listing_quantity', 'quantity'),
        Index('idx_listing_performance', 'views', 'favorites'),
    )
    
    def __repr__(self):
        return f"<Listing(id={self.id}, title='{self.title[:30]}...', state='{self.state}')>"
    
    @property
    def price(self) -> Decimal:
        """Get price as decimal dollars/euros/etc"""
        return Decimal(self.price_cents) / 100
    
    @price.setter
    def price(self, value: float):
        """Set price from decimal value"""
        self.price_cents = int(value * 100)
    
    @property
    def is_active(self) -> bool:
        """Check if listing is currently active"""
        return self.state == "active"
    
    @property
    def is_sold_out(self) -> bool:
        """Check if listing is sold out"""
        return self.state == "sold_out" or self.quantity == 0
    
    @property
    def needs_update(self) -> bool:
        """Check if listing data needs refreshing"""
        if not self.last_synced:
            return True
        
        from config.settings import settings
        age = datetime.utcnow() - self.last_synced
        return age.total_seconds() > settings.LISTING_UPDATE_INTERVAL
    
    @property
    def processing_time_range(self) -> str:
        """Get human-readable processing time"""
        if not self.processing_min_days:
            return "Ready to ship"
        
        if self.processing_min_days == self.processing_max_days:
            days = self.processing_min_days
            return f"{days} business day{'s' if days != 1 else ''}"
        
        return f"{self.processing_min_days}-{self.processing_max_days} business days"
    
    def update_from_etsy_data(self, etsy_data: Dict[str, Any]):
        """
        Update listing from Etsy API response
        
        Maps Etsy's response structure to our database fields,
        handling type conversions and nested data.
        """
        # Direct field mappings
        field_mapping = {
            'listing_id': 'etsy_listing_id',
            'title': 'title',
            'description': 'description',
            'state': 'state',
            'is_customizable': 'is_customizable',
            'is_digital': 'is_digital',
            'is_supply': 'is_supply',
            'quantity': 'quantity',
            'sku': 'sku',
            'views': 'views',
            'num_favorers': 'favorites',
            'featured_rank': 'featured_rank',
            'url': 'url',
            'who_made': 'who_made',
            'when_made': 'when_made',
            'is_vintage': 'is_vintage',
        }
        
        for etsy_field, model_field in field_mapping.items():
            if etsy_field in etsy_data:
                setattr(self, model_field, etsy_data[etsy_field])
        
        # Price handling (Etsy provides price as an object)
        if 'price' in etsy_data:
            price_data = etsy_data['price']
            self.price_cents = price_data.get('amount', 0)
            self.currency_code = price_data.get('currency_code', 'USD')
        
        # Processing time
        if 'processing_min' in etsy_data:
            self.processing_min_days = etsy_data['processing_min']
        if 'processing_max' in etsy_data:
            self.processing_max_days = etsy_data['processing_max']
        
        # Lists stored as JSON
        if 'tags' in etsy_data:
            self.tags = etsy_data['tags']
        if 'materials' in etsy_data:
            self.materials = etsy_data['materials']
        if 'style' in etsy_data:
            self.styles = etsy_data['style']
        
        # Images
        if 'images' in etsy_data and etsy_data['images']:
            self.image_urls = [img.get('url_fullxfull', img.get('url_570xN')) 
                              for img in etsy_data['images']]
            self.primary_image_url = self.image_urls[0] if self.image_urls else None
        
        # Timestamps (Etsy uses unix timestamps)
        timestamp_fields = {
            'created_timestamp': 'created_timestamp',
            'updated_timestamp': 'updated_timestamp',
            'published_timestamp': 'published_timestamp',
            'last_modified_timestamp': 'last_modified_timestamp',
            'ending_timestamp': 'ending_timestamp'
        }
        
        for etsy_field, model_field in timestamp_fields.items():
            if etsy_field in etsy_data and etsy_data[etsy_field]:
                setattr(self, model_field, datetime.fromtimestamp(etsy_data[etsy_field]))
        
        # Update sync timestamp
        self.last_synced = datetime.utcnow()
        
        # Store extra fields
        known_fields = set(field_mapping.keys()) | set(timestamp_fields.keys()) | {'price', 'tags', 'materials', 'style', 'images'}
        extra_fields = {k: v for k, v in etsy_data.items() if k not in known_fields}
        if extra_fields:
            self.meta_data = extra_fields
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'etsy_listing_id': self.etsy_listing_id,
            'title': self.title,
            'state': self.state,
            'price': float(self.price),
            'currency_code': self.currency_code,
            'quantity': self.quantity,
            'sku': self.sku,
            'views': self.views,
            'favorites': self.favorites,
            'primary_image_url': self.primary_image_url,
            'tags': self.tags or [],
            'materials': self.materials or [],
            'processing_time': self.processing_time_range,
            'is_customizable': self.is_customizable,
            'is_digital': self.is_digital,
            'url': self.url,
            'created_at': self.created_timestamp.isoformat() if self.created_timestamp else None,
            'updated_at': self.updated_timestamp.isoformat() if self.updated_timestamp else None,
            'last_synced': self.last_synced.isoformat() if self.last_synced else None
        }


class ListingVariation(Base, TimestampMixin):
    """
    Product variations (size, color, etc.)
    
    Many products have variations - different sizes, colors, materials, etc.
    Each variation can have its own price and inventory level.
    """
    __tablename__ = "listing_variations"
    
    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    
    # Variation details
    property_id = Column(Integer)  # Etsy's property ID (size, color, etc.)
    property_name = Column(String(100))  # Human-readable property name
    scale_id = Column(Integer)  # For sized items
    value_id = Column(Integer)  # Etsy's value ID
    value = Column(String(200))  # Human-readable value
    
    # Variation-specific data
    price_diff_cents = Column(Integer, default=0)  # Price difference from base
    quantity = Column(Integer, default=0)
    sku = Column(String(100))
    is_available = Column(Boolean, default=True)
    
    # Relationship
    listing = relationship("Listing", back_populates="variations")
    
    __table_args__ = (
        Index('idx_variation_listing', 'listing_id'),
        UniqueConstraint('listing_id', 'property_id', 'value_id', name='uq_listing_variation'),
    )
    
    def __repr__(self):
        return f"<ListingVariation(property='{self.property_name}', value='{self.value}')>"


class ListingHistory(Base, TimestampMixin):
    """
    Historical tracking of listing changes
    
    This captures snapshots of listing data over time,
    allowing you to track price changes, inventory levels,
    and performance metrics historically.
    """
    __tablename__ = "listing_history"
    
    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    
    # What changed
    change_type = Column(String(50))  # price, quantity, state, content, etc.
    
    # Snapshot of key fields
    state = Column(String(20))
    price_cents = Column(Integer)
    quantity = Column(Integer)
    title = Column(String(500))
    views = Column(Integer)
    favorites = Column(Integer)
    
    # Change details
    old_value = Column(JSON)  # Previous value(s)
    new_value = Column(JSON)  # New value(s)
    change_reason = Column(String(200))  # If known
    
    # When it changed
    change_timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)
    
    # Relationship
    listing = relationship("Listing", back_populates="listing_history")
    
    __table_args__ = (
        Index('idx_listing_history_date', 'listing_id', 'change_timestamp'),
        Index('idx_listing_history_type', 'listing_id', 'change_type'),
    )
    
    def __repr__(self):
        return f"<ListingHistory(listing_id={self.listing_id}, type='{self.change_type}', date={self.change_timestamp})>"


class InventoryHistory(Base, TimestampMixin):
    """
    Detailed inventory tracking over time
    
    This tracks inventory changes separately from general listing changes,
    providing a complete audit trail of stock levels.
    """
    __tablename__ = "inventory_history"
    
    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    variation_id = Column(Integer, ForeignKey("listing_variations.id"), nullable=True)
    
    # Inventory snapshot
    quantity_before = Column(Integer, nullable=False)
    quantity_after = Column(Integer, nullable=False)
    quantity_change = Column(Integer, nullable=False)  # Can be negative
    
    # Reason for change
    change_reason = Column(String(50))  # sale, manual_update, restock, adjustment
    reference_id = Column(String(100))  # Order ID, adjustment ID, etc.
    notes = Column(Text)
    
    # When it happened
    change_timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)
    
    # Relationships
    listing = relationship("Listing", back_populates="inventory_history")
    
    __table_args__ = (
        Index('idx_inventory_history_listing', 'listing_id', 'change_timestamp'),
        Index('idx_inventory_history_reason', 'change_reason'),
    )
    
    def __repr__(self):
        return f"<InventoryHistory(listing_id={self.listing_id}, change={self.quantity_change:+d})>"


class ListingPerformance(Base, TimestampMixin):
    """
    Performance metrics for listings
    
    This model stores calculated metrics that help you understand
    how well each listing is performing relative to others.
    """
    __tablename__ = "listing_performance"
    
    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False, unique=True)
    
    # View metrics
    views_today = Column(Integer, default=0)
    views_week = Column(Integer, default=0)
    views_month = Column(Integer, default=0)
    views_total = Column(Integer, default=0)
    
    # Favorite metrics
    favorites_today = Column(Integer, default=0)
    favorites_week = Column(Integer, default=0)
    favorites_month = Column(Integer, default=0)
    
    # Sales metrics
    sales_today = Column(Integer, default=0)
    sales_week = Column(Integer, default=0)
    sales_month = Column(Integer, default=0)
    sales_total = Column(Integer, default=0)
    
    # Revenue metrics (in cents)
    revenue_today_cents = Column(Integer, default=0)
    revenue_week_cents = Column(Integer, default=0)
    revenue_month_cents = Column(Integer, default=0)
    revenue_total_cents = Column(Integer, default=0)
    
    # Calculated rates
    conversion_rate = Column(Float)  # sales/views
    favorite_rate = Column(Float)  # favorites/views
    
    # Rankings within shop
    views_rank = Column(Integer)
    favorites_rank = Column(Integer)
    sales_rank = Column(Integer)
    revenue_rank = Column(Integer)
    
    # Last calculation time
    calculated_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationship
    listing = relationship("Listing", back_populates="performance_metrics", uselist=False)
    
    def __repr__(self):
        return f"<ListingPerformance(listing_id={self.listing_id}, conversion={self.conversion_rate:.2%})>"
    
    @property
    def revenue_today(self) -> Decimal:
        """Get today's revenue as decimal"""
        return Decimal(self.revenue_today_cents) / 100
    
    @property
    def revenue_week(self) -> Decimal:
        """Get this week's revenue as decimal"""
        return Decimal(self.revenue_week_cents) / 100
    
    @property
    def revenue_month(self) -> Decimal:
        """Get this month's revenue as decimal"""
        return Decimal(self.revenue_month_cents) / 100


# Utility functions for listing operations

def get_low_stock_listings(db: Session, shop_id: int, threshold: int = 5) -> List[Listing]:
    """
    Get listings with low inventory
    
    Args:
        db: Database session
        shop_id: Shop ID to check
        threshold: Quantity threshold for "low stock"
        
    Returns:
        List of listings with quantity <= threshold
    """
    return db.query(Listing).filter(
        and_(
            Listing.shop_id == shop_id,
            Listing.state == 'active',
            Listing.quantity <= threshold,
            Listing.quantity > 0  # Not completely out of stock
        )
    ).order_by(Listing.quantity).all()


def get_top_performing_listings(db: Session, 
                               shop_id: int, 
                               metric: str = 'views', 
                               limit: int = 10) -> List[Tuple[Listing, ListingPerformance]]:
    """
    Get top performing listings by various metrics
    
    Args:
        db: Database session
        shop_id: Shop ID
        metric: One of 'views', 'favorites', 'sales', 'revenue', 'conversion_rate'
        limit: Number of results to return
        
    Returns:
        List of (Listing, ListingPerformance) tuples
    """
    query = db.query(Listing, ListingPerformance).join(
        ListingPerformance
    ).filter(
        Listing.shop_id == shop_id,
        Listing.state == 'active'
    )
    
    # Order by requested metric
    if metric == 'views':
        query = query.order_by(ListingPerformance.views_month.desc())
    elif metric == 'favorites':
        query = query.order_by(ListingPerformance.favorites_month.desc())
    elif metric == 'sales':
        query = query.order_by(ListingPerformance.sales_month.desc())
    elif metric == 'revenue':
        query = query.order_by(ListingPerformance.revenue_month_cents.desc())
    elif metric == 'conversion_rate':
        query = query.order_by(ListingPerformance.conversion_rate.desc())
    
    return query.limit(limit).all()


def calculate_listing_trends(db: Session, listing_id: int, days: int = 30) -> Dict[str, Any]:
    """
    Calculate performance trends for a listing
    
    Analyzes historical data to identify trends in views,
    favorites, and sales over the specified period.
    
    Args:
        db: Database session
        listing_id: Listing to analyze
        days: Number of days to analyze
        
    Returns:
        Dictionary of trend data and statistics
    """
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    
    # Get historical snapshots
    history = db.query(ListingHistory).filter(
        and_(
            ListingHistory.listing_id == listing_id,
            ListingHistory.change_timestamp >= cutoff_date,
            ListingHistory.change_type.in_(['views', 'favorites', 'state', 'quantity'])
        )
    ).order_by(ListingHistory.change_timestamp).all()
    
    if not history:
        return {'error': 'No historical data available'}
    
    # Analyze trends
    views_trend = []
    favorites_trend = []
    
    for record in history:
        if record.views is not None:
            views_trend.append({
                'date': record.change_timestamp.isoformat(),
                'value': record.views
            })
        if record.favorites is not None:
            favorites_trend.append({
                'date': record.change_timestamp.isoformat(),
                'value': record.favorites
            })
    
    return {
        'period_days': days,
        'data_points': len(history),
        'views_trend': views_trend,
        'favorites_trend': favorites_trend,
        'first_snapshot': history[0].change_timestamp.isoformat(),
        'last_snapshot': history[-1].change_timestamp.isoformat()
    }
```

## File: src/models/receipt.py
```py
# src/models/receipt.py

"""
Receipt and Transaction Models
Represents Etsy orders and the items within them
"""

from datetime import datetime
from typing import Dict, Any
from decimal import Decimal

from .database import (
    Base, Column, Integer, String, Boolean, DateTime, Text, JSON,
    ForeignKey, Index, relationship, TimestampMixin
)

class Receipt(Base, TimestampMixin):
    """
    Represents an order placed in the shop.
    Contains all buyer, shipping, and payment information for a single order.
    """
    __tablename__ = "receipts"

    id = Column(Integer, primary_key=True)
    etsy_receipt_id = Column(String(50), unique=True, nullable=False, index=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False)

    # Buyer information
    buyer_user_id = Column(Integer, index=True)
    buyer_email = Column(String(255))
    buyer_name = Column(String(255))

    # Shipping information
    shipping_address_1 = Column(String(255))
    shipping_address_2 = Column(String(255))
    shipping_city = Column(String(100))
    shipping_state = Column(String(100))
    shipping_zip = Column(String(50))
    shipping_country_iso = Column(String(2))

    # Order status
    status = Column(String(50)) # paid, completed, open, payment processing, canceled
    is_paid = Column(Boolean, default=False)
    is_shipped = Column(Boolean, default=False)
    is_gift = Column(Boolean, default=False)

    # Timestamps from Etsy
    created_timestamp = Column(DateTime)
    paid_timestamp = Column(DateTime)
    shipped_timestamp = Column(DateTime)

    # Financials (in cents)
    grandtotal_cents = Column(Integer)
    subtotal_cents = Column(Integer)
    total_price_cents = Column(Integer)
    total_shipping_cost_cents = Column(Integer)
    total_tax_cost_cents = Column(Integer)
    total_vat_cost_cents = Column(Integer)
    discount_cents = Column(Integer)
    gift_wrap_price_cents = Column(Integer)
    
    # Relationships
    shop = relationship("Shop", back_populates="receipts")
    transactions = relationship("Transaction", back_populates="receipt", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Receipt(id={self.id}, etsy_id={self.etsy_receipt_id}, status='{self.status}')>"

    def update_from_etsy_data(self, etsy_data: Dict[str, Any]):
        """Update receipt from Etsy API response"""
        self.etsy_receipt_id = str(etsy_data['receipt_id'])
        self.buyer_user_id = etsy_data.get('buyer_user_id')
        self.buyer_email = etsy_data.get('buyer_email')
        self.buyer_name = etsy_data.get('name')
        self.shipping_address_1 = etsy_data.get('first_line')
        self.shipping_address_2 = etsy_data.get('second_line')
        self.shipping_city = etsy_data.get('city')
        self.shipping_state = etsy_data.get('state')
        self.shipping_zip = etsy_data.get('zip')
        self.shipping_country_iso = etsy_data.get('country_iso')
        self.status = etsy_data.get('status')
        self.is_paid = etsy_data.get('is_paid', False)
        self.is_shipped = etsy_data.get('is_shipped', False)
        self.is_gift = etsy_data.get('is_gift', False)
        self.created_timestamp = datetime.fromtimestamp(etsy_data.get('created_timestamp')) if etsy_data.get('created_timestamp') else None
        self.paid_timestamp = datetime.fromtimestamp(etsy_data.get('paid_timestamp')) if etsy_data.get('paid_timestamp') else None
        self.shipped_timestamp = datetime.fromtimestamp(etsy_data.get('shipped_timestamp')) if etsy_data.get('shipped_timestamp') else None

        # Handle monetary values safely
        for field in ['grandtotal', 'subtotal', 'total_price', 'total_shipping_cost', 'total_tax_cost', 'total_vat_cost', 'discount_amt', 'gift_wrap_price']:
            if etsy_data.get(field):
                amount = etsy_data[field].get('amount', 0)
                divisor = etsy_data[field].get('divisor', 100)
                cents = int(Decimal(amount) / Decimal(divisor) * 100)
                field_name_cents = f"{field}_cents" if field != 'discount_amt' else 'discount_cents'
                setattr(self, field_name_cents, cents)

class Transaction(Base, TimestampMixin):
    """
    Represents a single item within a receipt (an order line item).
    """
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True)
    etsy_transaction_id = Column(String(50), unique=True, nullable=False, index=True)
    receipt_id = Column(Integer, ForeignKey("receipts.id"), nullable=False)
    
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=True)
    etsy_listing_id = Column(String(50), index=True)
    
    title = Column(String(500))
    quantity = Column(Integer)
    sku = Column(String(255))
    
    # Financials (in cents)
    price_cents = Column(Integer)
    shipping_cost_cents = Column(Integer)
    
    variations = Column(JSON)
    
    # Relationships
    receipt = relationship("Receipt", back_populates="transactions")
    listing = relationship("Listing")

    def __repr__(self):
        return f"<Transaction(id={self.id}, etsy_id={self.etsy_transaction_id}, quantity={self.quantity})>"

    def update_from_etsy_data(self, etsy_data: Dict[str, Any]):
        self.etsy_transaction_id = str(etsy_data['transaction_id'])
        self.etsy_listing_id = str(etsy_data.get('listing_id'))
        self.title = etsy_data.get('title')
        self.quantity = etsy_data.get('quantity')
        self.sku = etsy_data.get('sku')
        self.variations = etsy_data.get('variations')
        
        if etsy_data.get('price'):
            self.price_cents = int(Decimal(etsy_data['price']['amount']) / Decimal(etsy_data['price']['divisor']) * 100)
        
        if etsy_data.get('shipping_cost'):
            self.shipping_cost_cents = int(Decimal(etsy_data['shipping_cost']['amount']) / Decimal(etsy_data['shipping_cost']['divisor']) * 100)

```

## File: src/models/shop.py
```py
"""
Shop Model
Represents an Etsy shop with all its attributes and history
"""

from datetime import datetime
from typing import Optional, List, Dict, Any

from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from .database import (
    Base, Column, Integer, String, Float, Boolean, DateTime, Text, JSON,
    ForeignKey, Index, relationship, TimestampMixin
)
from .receipt import Receipt

class Shop(Base, TimestampMixin):
    """
    Main shop entity
    
    This model stores the current state of your Etsy shop.
    It's the central entity that other models (listings, receipts) relate to.
    
    We track both Etsy's data and our own metadata to provide
    a complete picture of shop performance over time.
    """
    __tablename__ = "shops"
    
    # Primary identification
    id = Column(Integer, primary_key=True)
    etsy_shop_id = Column(String(50), unique=True, nullable=False, index=True)
    
    # Basic shop information
    shop_name = Column(String(200), nullable=False)
    title = Column(String(500))  # Shop title/tagline
    announcement = Column(Text)  # Shop announcement message
    
    # Shop status
    is_active = Column(Boolean, default=True, nullable=False)
    is_vacation = Column(Boolean, default=False, nullable=False)
    vacation_message = Column(Text)
    vacation_autoreply = Column(Text)
    
    # Location and language
    currency_code = Column(String(3), nullable=False)  # USD, EUR, etc.
    language = Column(String(10))  # en-US, fr-FR, etc.
    location = Column(String(200))  # Shop location
    
    # URLs and identifiers
    url = Column(String(500))  # Shop URL on Etsy
    icon_url = Column(String(500))  # Shop icon/logo URL
    banner_url = Column(String(500))  # Shop banner URL
    
    # Statistics (updated periodically)
    listing_active_count = Column(Integer, default=0)
    listing_inactive_count = Column(Integer, default=0)
    listing_sold_count = Column(Integer, default=0)  # All-time sold
    favorites_count = Column(Integer, default=0)  # Shop favorites
    
    # Business details
    seller_name = Column(String(200))
    seller_email = Column(String(200))
    accepts_custom_requests = Column(Boolean, default=False)
    
    # Policy IDs (policies stored separately if needed)
    policy_welcome = Column(Text)
    policy_payment = Column(Text)
    policy_shipping = Column(Text)
    policy_refunds = Column(Text)
    policy_privacy = Column(Text)
    
    # Dates
    opened_date = Column(DateTime)  # When shop opened on Etsy
    last_updated_from_etsy = Column(DateTime)  # Last sync with Etsy
    
    # Additional metadata
    meta_data = Column(JSON)  # Flexible field for extra data
    
    # Relationships
    listings = relationship("Listing", back_populates="shop", lazy="dynamic")
    receipts = relationship("Receipt", back_populates="shop", lazy="dynamic")
    shop_history = relationship("ShopHistory", back_populates="shop", lazy="dynamic")
    analytics = relationship("ShopAnalytics", back_populates="shop", lazy="dynamic")
    
    # Indexes for common queries
    __table_args__ = (
        Index('idx_shop_active_updated', 'is_active', 'last_updated_from_etsy'),
        Index('idx_shop_name', 'shop_name'),
    )
    
    def __repr__(self):
        return f"<Shop(id={self.id}, name='{self.shop_name}', etsy_id='{self.etsy_shop_id}')>"
    
    @property
    def total_listings(self) -> int:
        """Total number of listings (active + inactive)"""
        return self.listing_active_count + self.listing_inactive_count
    
    @property
    def needs_update(self) -> bool:
        """
        Check if shop data needs refreshing
        
        Returns True if data is older than the configured update interval
        """
        if not self.last_updated_from_etsy:
            return True
        
        from config.settings import settings
        age = datetime.utcnow() - self.last_updated_from_etsy
        return age.total_seconds() > settings.SHOP_UPDATE_INTERVAL
    
    def update_from_etsy_data(self, etsy_data: Dict[str, Any]):
        """
        Update shop attributes from Etsy API response
        
        This method knows how to map Etsy's response structure
        to our database fields, handling any differences or transformations.
        
        Args:
            etsy_data: Raw response from Etsy API get_shop endpoint
        """
        # Map Etsy fields to our model
        field_mapping = {
            'shop_id': 'etsy_shop_id',
            'shop_name': 'shop_name',
            'title': 'title',
            'announcement': 'announcement',
            'is_vacation': 'is_vacation',
            'vacation_message': 'vacation_message',
            'vacation_autoreply': 'vacation_autoreply',
            'currency_code': 'currency_code',
            'language': 'language',
            'url': 'url',
            'listing_active_count': 'listing_active_count',
            'listing_inactive_count': 'listing_inactive_count',
            'num_favorers': 'favorites_count',
            'accepts_custom_requests': 'accepts_custom_requests',
        }
        
        # Update mapped fields
        for etsy_field, model_field in field_mapping.items():
            if etsy_field in etsy_data:
                setattr(self, model_field, etsy_data[etsy_field])
        
        # Handle nested or computed fields
        if 'icon_url_fullxfull' in etsy_data:
            self.icon_url = etsy_data['icon_url_fullxfull']
        
        if 'banner_url_fullxfull' in etsy_data:
            self.banner_url = etsy_data['banner_url_fullxfull']
        
        # Convert creation timestamp
        if 'create_date' in etsy_data:
            self.opened_date = datetime.fromtimestamp(etsy_data['create_date'])
        
        # Store any extra fields in meta_data
        known_fields = set(field_mapping.keys())
        extra_fields = {k: v for k, v in etsy_data.items() if k not in known_fields}
        if extra_fields:
            self.meta_data = extra_fields
        
        # Update sync timestamp
        self.last_updated_from_etsy = datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert shop to dictionary for API responses
        
        Useful for creating JSON responses in your web dashboard
        """
        return {
            'id': self.id,
            'etsy_shop_id': self.etsy_shop_id,
            'shop_name': self.shop_name,
            'title': self.title,
            'is_active': self.is_active,
            'is_vacation': self.is_vacation,
            'currency_code': self.currency_code,
            'listing_active_count': self.listing_active_count,
            'listing_inactive_count': self.listing_inactive_count,
            'listing_sold_count': self.listing_sold_count,
            'favorites_count': self.favorites_count,
            'url': self.url,
            'opened_date': self.opened_date.isoformat() if self.opened_date else None,
            'last_updated': self.last_updated_from_etsy.isoformat() if self.last_updated_from_etsy else None,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }


class ShopHistory(Base, TimestampMixin):
    """
    Historical snapshots of shop data
    
    This model stores periodic snapshots of your shop's state,
    allowing you to track changes and trends over time.
    
    For example, you can see how your favorite count or active
    listing count has changed week over week.
    """
    __tablename__ = "shop_history"
    
    id = Column(Integer, primary_key=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False)
    
    # Snapshot of key metrics
    listing_active_count = Column(Integer)
    listing_inactive_count = Column(Integer)
    listing_sold_count = Column(Integer)
    favorites_count = Column(Integer)
    
    # Financial snapshot (if available)
    revenue_today = Column(Float)
    revenue_week = Column(Float)
    revenue_month = Column(Float)
    
    # Snapshot metadata
    snapshot_date = Column(DateTime, nullable=False, default=datetime.utcnow)
    snapshot_type = Column(String(50))  # 'daily', 'weekly', 'monthly'
    
    # Relationship
    shop = relationship("Shop", back_populates="shop_history")
    
    # Indexes for time-based queries
    __table_args__ = (
        Index('idx_shop_history_date', 'shop_id', 'snapshot_date'),
        Index('idx_shop_history_type', 'shop_id', 'snapshot_type'),
    )
    
    def __repr__(self):
        return f"<ShopHistory(shop_id={self.shop_id}, date={self.snapshot_date})>"
    
    @classmethod
    def create_snapshot(cls, shop: Shop, snapshot_type: str = 'daily') -> 'ShopHistory':
        """
        Create a new history snapshot from current shop state
        
        Args:
            shop: Shop instance to snapshot
            snapshot_type: Type of snapshot (daily, weekly, monthly)
            
        Returns:
            New ShopHistory instance
        """
        return cls(
            shop_id=shop.id,
            listing_active_count=shop.listing_active_count,
            listing_inactive_count=shop.listing_inactive_count,
            listing_sold_count=shop.listing_sold_count,
            favorites_count=shop.favorites_count,
            snapshot_type=snapshot_type
        )


class ShopSection(Base, TimestampMixin):
    """
    Shop sections for organizing listings
    
    Sections are like categories within your shop.
    They help customers navigate and find products.
    """
    __tablename__ = "shop_sections"
    
    id = Column(Integer, primary_key=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False)
    etsy_section_id = Column(String(50), unique=True, nullable=False)
    
    title = Column(String(200), nullable=False)
    rank = Column(Integer)  # Display order
    active_listing_count = Column(Integer, default=0)
    
    # Relationships
    shop = relationship("Shop")
    listings = relationship("Listing", back_populates="section")
    
    __table_args__ = (
        Index('idx_section_shop', 'shop_id', 'rank'),
    )
    
    def __repr__(self):
        return f"<ShopSection(title='{self.title}', listings={self.active_listing_count})>"


# Utility functions for shop operations

def get_or_create_shop(db: Session, etsy_shop_id: str) -> Shop:
    """
    Get existing shop or create new one
    
    This is a common pattern - we often need to ensure a shop
    exists before we can add listings or other related data.
    
    Args:
        db: Database session
        etsy_shop_id: Etsy's shop ID
        
    Returns:
        Shop instance (existing or newly created)
    """
    shop = db.query(Shop).filter_by(etsy_shop_id=etsy_shop_id).first()
    
    if not shop:
        shop = Shop(etsy_shop_id=etsy_shop_id)
        db.add(shop)
        db.flush()  # Get ID without committing
    
    return shop


def get_shop_growth_metrics(db: Session, shop_id: int, days: int = 30) -> Dict[str, Any]:
    """
    Calculate shop growth metrics over specified period
    
    This analyzes historical data to show trends like:
    - Listing growth rate
    - Favorites growth rate
    - Sales velocity changes
    
    Args:
        db: Database session
        shop_id: Shop ID
        days: Number of days to analyze
        
    Returns:
        Dictionary of growth metrics
    """
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    
    # Get oldest and newest snapshots in period
    snapshots = db.query(ShopHistory).filter(
        and_(
            ShopHistory.shop_id == shop_id,
            ShopHistory.snapshot_date >= cutoff_date
        )
    ).order_by(ShopHistory.snapshot_date).all()
    
    if len(snapshots) < 2:
        return {
            'period_days': days,
            'insufficient_data': True
        }
    
    oldest = snapshots[0]
    newest = snapshots[-1]
    
    # Calculate growth rates
    def growth_rate(old_val, new_val):
        if not old_val or old_val == 0:
            return 0
        return ((new_val - old_val) / old_val) * 100
    
    return {
        'period_days': days,
        'snapshots_analyzed': len(snapshots),
        'listing_growth_rate': growth_rate(
            oldest.listing_active_count, 
            newest.listing_active_count
        ),
        'favorites_growth_rate': growth_rate(
            oldest.favorites_count,
            newest.favorites_count
        ),
        'sales_growth_rate': growth_rate(
            oldest.listing_sold_count,
            newest.listing_sold_count
        ),
        'absolute_changes': {
            'listings': newest.listing_active_count - oldest.listing_active_count,
            'favorites': newest.favorites_count - oldest.favorites_count,
            'sales': newest.listing_sold_count - oldest.listing_sold_count
        }
    }
```

## File: src/services/__init__.py
```py

```

## File: src/services/scheduler.py
```py
# src/services/scheduler.py

from celery import Celery
from celery.schedules import crontab

from config.settings import settings

# Initialize Celery
celery_app = Celery(
    "etsy_monitor_tasks",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
)

# --- Task Definitions ---
@celery_app.task(name="collect_shop_data")
def collect_shop_data():
    from src.collectors.shop_collector import ShopCollector
    collector = ShopCollector()
    return collector.collect()

@celery_app.task(name="collect_listing_data")
def collect_listing_data():
    from src.collectors.listing_collector import ListingCollector
    collector = ListingCollector()
    return collector.collect()

@celery_app.task(name="collect_receipt_data")
def collect_receipt_data():
    from src.collectors.receipt_collector import ReceiptCollector
    collector = ReceiptCollector()
    return collector.collect()

@celery_app.task(name="calculate_analytics")
def calculate_analytics():
    from src.collectors.analytics_collector import AnalyticsCollector
    collector = AnalyticsCollector()
    # Calculate for the last 2 days to catch any delays
    return collector.collect(days_back=2)

# --- Beat Schedule (for periodic tasks) ---
celery_app.conf.beat_schedule = {
    'collect-shop-hourly': {
        'task': 'collect_shop_data',
        'schedule': crontab(minute='0'),  # Every hour
    },
    'collect-listings-every-30-mins': {
        'task': 'collect_listing_data',
        'schedule': crontab(minute='*/30'),  # Every 30 minutes
    },
    'collect-receipts-every-15-mins': {
        'task': 'collect_receipt_data',
        'schedule': crontab(minute='*/15'),  # Every 15 minutes
    },
    'calculate-analytics-daily': {
        'task': 'calculate_analytics',
        'schedule': crontab(hour='3', minute='0'),  # Every day at 3 AM
    },
}

```

