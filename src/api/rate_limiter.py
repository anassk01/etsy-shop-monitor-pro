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