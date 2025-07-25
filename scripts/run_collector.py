"""
Run Data Collectors
Manual script to trigger data collection from Etsy
"""

import sys
import os
import logging
import argparse
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.collectors.shop_collector import ShopCollector
from src.collectors.listing_collector import ListingCollector
from src.collectors.receipt_collector import ReceiptCollector
from src.collectors.analytics_collector import AnalyticsCollector
from src.auth.token_manager import TokenManager, TokenExpiredError
from src.models.database import DatabaseHealth
from config.settings import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def check_prerequisites():
    """Check that everything is ready for collection"""
    print("🔍 Checking prerequisites...")
    
    # Check database
    if not DatabaseHealth.check_connection():
        print("❌ Database connection failed!")
        print("   Please ensure PostgreSQL is running and configured correctly.")
        return False
    print("✓ Database connected")
    
    # Check authentication
    try:
        token_manager = TokenManager()
        token_info = token_manager.get_token_info()
        
        if not token_info:
            print("❌ No authentication tokens found!")
            print("   Please run: python scripts/initial_auth.py")
            return False
        
        if token_info['is_expired']:
            print("⚠️  Tokens expired - attempting refresh...")
            try:
                token_manager.force_refresh()
                print("✓ Tokens refreshed successfully")
            except TokenExpiredError:
                print("❌ Token refresh failed - re-authentication required")
                print("   Please run: python scripts/initial_auth.py")
                return False
        else:
            print("✓ Authentication valid")
            
    except Exception as e:
        print(f"❌ Authentication check failed: {e}")
        return False
    
    return True


def run_shop_collection():
    """Run shop data collection"""
    print("\n📊 Collecting shop data...")
    
    try:
        collector = ShopCollector()
        result = collector.collect()
        
        if result['success']:
            stats = result['stats']
            print(f"✓ Shop data collected successfully!")
            print(f"  - Shops updated: {stats['shops_updated']}")
            print(f"  - Sections updated: {stats['sections_updated']}")
            print(f"  - Alerts generated: {stats['alerts_generated']}")
            print(f"  - Duration: {result['duration']:.2f} seconds")
            return True
        else:
            print(f"❌ Collection failed: {result['error']}")
            return False
            
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        logger.exception("Shop collection error")
        return False


def run_listing_collection():
    """Run listing data collection"""
    print("\n📦 Collecting listing data...")
    
    try:
        collector = ListingCollector()
        result = collector.collect()
        
        if result['success']:
            stats = result['stats']
            print(f"✓ Listing data collected successfully!")
            print(f"  - Listings processed: {stats['listings_processed']}")
            print(f"  - Inventories updated: {stats['inventory_updated']}")
            print(f"  - Duration: {result['duration']:.2f} seconds")
            return True
        else:
            print(f"❌ Collection failed: {result['error']}")
            return False
            
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        logger.exception("Listing collection error")
        return False


def run_receipt_collection():
    """Run receipt data collection"""
    print("\n🧾 Collecting receipt data...")
    
    try:
        collector = ReceiptCollector()
        result = collector.collect()
        
        if result['success']:
            stats = result['stats']
            print(f"✓ Receipt data collected successfully!")
            print(f"  - Receipts processed: {stats['receipts_processed']}")
            print(f"  - Transactions processed: {stats['transactions_processed']}")
            print(f"  - Duration: {result['duration']:.2f} seconds")
            return True
        else:
            print(f"❌ Collection failed: {result['error']}")
            return False
            
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        logger.exception("Receipt collection error")
        return False


def run_analytics_calculation():
    """Calculate analytics from collected data"""
    print("\n📈 Calculating analytics...")
    
    try:
        collector = AnalyticsCollector()
        result = collector.collect(days_back=2) # Calculate for today and yesterday
        
        if result['success']:
            stats = result['stats']
            print("✓ Analytics calculation successful!")
            print(f"  - Daily records updated: {stats['daily_analytics_updated']}")
            print(f"  - Duration: {result['duration']:.2f} seconds")
            return True
        else:
            print(f"❌ Calculation failed: {result['error']}")
            return False

    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        logger.exception("Analytics calculation error")
        return False


def main():
    """Main collection process"""
    parser = argparse.ArgumentParser(
        description='Run Etsy data collectors',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/run_collector.py              # Run all collectors
  python scripts/run_collector.py --shop-only  # Only collect shop data
  python scripts/run_collector.py --dry-run    # Check prerequisites only
        """
    )
    
    parser.add_argument(
        '--shop-only',
        action='store_true',
        help='Only collect shop data'
    )
    parser.add_argument(
        '--listings-only',
        action='store_true',
        help='Only collect listing data'
    )
    parser.add_argument(
        '--receipts-only',
        action='store_true',
        help='Only collect receipt data'
    )
    parser.add_argument(
        '--analytics-only',
        action='store_true',
        help='Only calculate analytics'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Check prerequisites without collecting data'
    )
    
    args = parser.parse_args()
    
    print("\n" + "="*60)
    print("🛍️  Etsy Shop Monitor - Data Collection")
    print("="*60)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60 + "\n")
    
    # Check prerequisites
    if not check_prerequisites():
        print("\n❌ Prerequisites check failed. Please fix the issues above.")
        return 1
    
    if args.dry_run:
        print("\n✅ Dry run completed - all prerequisites met!")
        return 0
    
    # Determine what to collect
    collect_all = not (args.shop_only or args.listings_only or args.receipts_only or args.analytics_only)
    success = True
    
    # Run collections
    if collect_all or args.shop_only:
        if not run_shop_collection():
            success = False
    
    if collect_all or args.listings_only:
        if not run_listing_collection():
            success = False
    
    if collect_all or args.receipts_only:
        if not run_receipt_collection():
            success = False
    
    if collect_all or args.analytics_only:
        if not run_analytics_calculation():
            success = False
    
    # Summary
    print("\n" + "="*60)
    if success:
        print("✅ Data collection completed successfully!")
    else:
        print("⚠️  Data collection completed with errors")
    print(f"Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60 + "\n")
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())