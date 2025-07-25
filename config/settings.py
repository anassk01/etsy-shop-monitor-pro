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