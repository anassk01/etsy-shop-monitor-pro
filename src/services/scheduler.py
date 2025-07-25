# src/services/scheduler.py

from celery import Celery
from celery.schedules import crontab

from config.settings import settings

# Initialize Celery
celery_app = Celery(
    "etsy_monitor_tasks",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
)

# --- Task Definitions ---
@celery_app.task(name="collect_shop_data")
def collect_shop_data():
    from src.collectors.shop_collector import ShopCollector
    collector = ShopCollector()
    return collector.collect()

@celery_app.task(name="collect_listing_data")
def collect_listing_data():
    from src.collectors.listing_collector import ListingCollector
    collector = ListingCollector()
    return collector.collect()

@celery_app.task(name="collect_receipt_data")
def collect_receipt_data():
    from src.collectors.receipt_collector import ReceiptCollector
    collector = ReceiptCollector()
    return collector.collect()

@celery_app.task(name="calculate_analytics")
def calculate_analytics():
    from src.collectors.analytics_collector import AnalyticsCollector
    collector = AnalyticsCollector()
    # Calculate for the last 2 days to catch any delays
    return collector.collect(days_back=2)

# --- Beat Schedule (for periodic tasks) ---
celery_app.conf.beat_schedule = {
    'collect-shop-hourly': {
        'task': 'collect_shop_data',
        'schedule': crontab(minute='0'),  # Every hour
    },
    'collect-listings-every-30-mins': {
        'task': 'collect_listing_data',
        'schedule': crontab(minute='*/30'),  # Every 30 minutes
    },
    'collect-receipts-every-15-mins': {
        'task': 'collect_receipt_data',
        'schedule': crontab(minute='*/15'),  # Every 15 minutes
    },
    'calculate-analytics-daily': {
        'task': 'calculate_analytics',
        'schedule': crontab(hour='3', minute='0'),  # Every day at 3 AM
    },
}
