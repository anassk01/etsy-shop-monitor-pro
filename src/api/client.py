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