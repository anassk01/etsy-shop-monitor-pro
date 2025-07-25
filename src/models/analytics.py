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