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