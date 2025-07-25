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