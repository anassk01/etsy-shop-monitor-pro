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