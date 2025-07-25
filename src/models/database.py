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