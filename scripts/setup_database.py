"""
Database Setup Script
Initializes the database schema and performs initial setup
"""

import sys
import os
import logging
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import inspect, text
from sqlalchemy.exc import OperationalError, ProgrammingError

from config.settings import settings
from src.models.database import engine, Base, init_db, DatabaseHealth
from src.models.shop import Shop, ShopHistory, ShopSection
from src.models.listing import Listing, ListingVariation, ListingHistory, InventoryHistory, ListingPerformance
from src.models.analytics import ShopAnalytics, ListingAnalytics, CategoryAnalytics, CustomerAnalytics, Alert

logger = logging.getLogger(__name__)


def print_banner():
    """Print setup banner"""
    print("\n" + "="*60)
    print("🗄️  Etsy Shop Monitor - Database Setup")
    print("="*60)
    print(f"\nDatabase: {settings.DATABASE_URL.split('@')[-1]}")
    print("="*60 + "\n")


def check_database_connection():
    """
    Check if we can connect to the database
    
    Returns:
        True if connection successful, False otherwise
    """
    print("📡 Checking database connection...")
    
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            result.close()
        print("✓ Database connection successful!")
        return True
    except OperationalError as e:
        print(f"✗ Cannot connect to database: {e}")
        print("\nPlease ensure:")
        print("  1. PostgreSQL is running")
        print("  2. Database credentials in .env are correct")
        print("  3. Database exists (or create it manually)")
        return False


def create_database_if_not_exists():
    """
    Attempt to create the database if it doesn't exist
    
    Note: This requires appropriate permissions
    """
    # Parse database name from URL
    db_url_parts = settings.DATABASE_URL.split('/')
    db_name = db_url_parts[-1].split('?')[0]
    
    # Create a connection URL without database name
    server_url = '/'.join(db_url_parts[:-1]) + '/postgres'
    
    print(f"🔨 Attempting to create database '{db_name}'...")
    
    try:
        # Connect to postgres database
        from sqlalchemy import create_engine
        temp_engine = create_engine(server_url, isolation_level='AUTOCOMMIT')
        
        with temp_engine.connect() as conn:
            # Check if database exists
            result = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :dbname"),
                {"dbname": db_name}
            )
            exists = result.fetchone() is not None
            result.close()
            
            if exists:
                print(f"✓ Database '{db_name}' already exists")
                return True
            
            # Create database
            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
            print(f"✓ Created database '{db_name}'")
            return True
            
    except Exception as e:
        print(f"✗ Could not create database: {e}")
        print("\nYou may need to create it manually:")
        print(f"  CREATE DATABASE {db_name};")
        return False


def get_existing_tables():
    """Get list of existing tables in the database"""
    inspector = inspect(engine)
    return set(inspector.get_table_names())


def create_tables():
    """Create all tables defined in the models"""
    print("\n📊 Creating database tables...")
    
    # Get existing tables
    existing_tables = get_existing_tables()
    
    # Define expected tables
    expected_tables = {
        'shops', 'shop_history', 'shop_sections',
        'listings', 'listing_variations', 'listing_history', 
        'inventory_history', 'listing_performance',
        'shop_analytics', 'listing_analytics', 
        'category_analytics', 'customer_analytics',
        'alerts', 'oauth_tokens'
    }
    
    # Show what will be created
    tables_to_create = expected_tables - existing_tables
    
    if not tables_to_create:
        print("✓ All tables already exist!")
    else:
        print(f"📝 Creating {len(tables_to_create)} new tables:")
        for table in sorted(tables_to_create):
            print(f"   - {table}")
    
    # Create tables
    try:
        Base.metadata.create_all(bind=engine)
        print("✓ Tables created successfully!")
        return True
    except Exception as e:
        print(f"✗ Error creating tables: {e}")
        return False


def create_indexes():
    """Create any custom indexes not defined in models"""
    print("\n🔍 Creating custom indexes...")
    
    custom_indexes = [
        # Add any custom indexes here if needed
        # Example:
        # "CREATE INDEX IF NOT EXISTS idx_listings_tags ON listings USING GIN (tags)",
    ]
    
    if not custom_indexes:
        print("✓ No custom indexes to create")
        return True
    
    try:
        with engine.connect() as conn:
            for index_sql in custom_indexes:
                conn.execute(text(index_sql))
                conn.commit()
        print(f"✓ Created {len(custom_indexes)} custom indexes")
        return True
    except Exception as e:
        print(f"✗ Error creating indexes: {e}")
        return False


def create_initial_data():
    """Create any initial data needed"""
    print("\n📥 Creating initial data...")
    
    # This is where you'd add any seed data
    # For now, we'll just verify the tables are empty and ready
    
    from src.models.database import get_db
    
    try:
        with get_db() as db:
            shop_count = db.query(Shop).count()
            if shop_count == 0:
                print("✓ Database is ready for data collection")
            else:
                print(f"✓ Found {shop_count} existing shop(s)")
        return True
    except Exception as e:
        print(f"✗ Error checking data: {e}")
        return False


def verify_setup():
    """Verify the database is properly set up"""
    print("\n🔬 Verifying database setup...")
    
    # Check connection
    if not DatabaseHealth.check_connection():
        return False
    
    # Check tables
    existing_tables = get_existing_tables()
    expected_tables = {
        'shops', 'listings', 'oauth_tokens', 'alerts'
    }
    
    missing_tables = expected_tables - existing_tables
    if missing_tables:
        print(f"✗ Missing required tables: {missing_tables}")
        return False
    
    print("✓ All required tables present")
    
    # Check connection pool
    pool_status = DatabaseHealth.get_connection_pool_status()
    print(f"✓ Connection pool status: {pool_status['checked_in']} available")
    
    return True


def main():
    """Main setup process"""
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print_banner()
    
    # Step 1: Check connection
    if not check_database_connection():
        # Try to create database
        if not create_database_if_not_exists():
            print("\n❌ Setup failed: Cannot connect to database")
            return 1
        
        # Check again
        if not check_database_connection():
            print("\n❌ Setup failed: Still cannot connect to database")
            return 1
    
    # Step 2: Create tables
    if not create_tables():
        print("\n❌ Setup failed: Could not create tables")
        return 1
    
    # Step 3: Create indexes
    if not create_indexes():
        print("\n⚠️  Warning: Some indexes could not be created")
        # Continue anyway
    
    # Step 4: Create initial data
    if not create_initial_data():
        print("\n⚠️  Warning: Could not create initial data")
        # Continue anyway
    
    # Step 5: Verify setup
    if not verify_setup():
        print("\n❌ Setup verification failed")
        return 1
    
    # Success!
    print("\n" + "="*60)
    print("✅ Database setup completed successfully!")
    print("="*60)
    print("\nNext steps:")
    print("  1. Run 'python scripts/initial_auth.py' to authenticate with Etsy")
    print("  2. Run 'python scripts/run_collector.py' to collect initial data")
    print("  3. Start the web dashboard with 'python main.py'")
    print("\n")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())