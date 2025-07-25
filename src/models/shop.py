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