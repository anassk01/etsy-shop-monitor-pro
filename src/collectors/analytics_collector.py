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
