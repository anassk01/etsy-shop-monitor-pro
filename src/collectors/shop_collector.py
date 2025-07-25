"""
Shop Data Collector
Fetches and updates shop information from Etsy API
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

from sqlalchemy.orm import Session

from config.settings import settings
from src.api.client import EtsyAPIClient, EtsyAPIError
from src.models.database import get_db
from src.models.shop import Shop, ShopHistory, ShopSection, get_or_create_shop
from src.models.analytics import generate_alert, Alert

logger = logging.getLogger(__name__)


class ShopCollector:
    """
    Collects and updates shop data from Etsy
    
    This collector handles:
    1. Fetching current shop information
    2. Updating the database with changes
    3. Creating historical snapshots
    4. Generating alerts for important changes
    
    It's designed to be run periodically (e.g., every hour) to keep
    your local data in sync with Etsy.
    """
    
    def __init__(self, shop_id: Optional[str] = None):
        """
        Initialize the shop collector
        
        Args:
            shop_id: Etsy shop ID to collect data for
                    If not provided, will fetch from API
        """
        self.api_client = EtsyAPIClient(shop_id=shop_id)
        self.shop_id = shop_id
        self.stats = {
            'shops_updated': 0,
            'sections_updated': 0,
            'errors': 0,
            'alerts_generated': 0
        }
    
    def collect(self) -> Dict[str, Any]:
        """
        Main collection method - orchestrates the entire process
        
        Returns:
            Dictionary with collection statistics and any errors
        """
        logger.info("Starting shop data collection")
        start_time = datetime.utcnow()
        
        try:
            # Get or discover shop ID
            if not self.shop_id:
                self.shop_id = self._discover_shop_id()
            
            # Collect shop data
            shop_data = self._fetch_shop_data()
            
            # Update database
            with get_db() as db:
                shop = self._update_shop(db, shop_data)
                
                # Collect sections if available
                sections_data = self._fetch_sections_data()
                if sections_data:
                    self._update_sections(db, shop, sections_data)
                
                # Create historical snapshot
                self._create_snapshot(db, shop)
                
                # Check for alerts
                self._check_shop_alerts(db, shop)
                
                db.commit()
            
            # Calculate duration
            duration = (datetime.utcnow() - start_time).total_seconds()
            
            logger.info(f"Shop collection completed in {duration:.2f} seconds")
            logger.info(f"Stats: {self.stats}")
            
            return {
                'success': True,
                'duration': duration,
                'stats': self.stats,
                'shop_id': self.shop_id
            }
            
        except Exception as e:
            logger.error(f"Shop collection failed: {str(e)}", exc_info=True)
            self.stats['errors'] += 1
            
            return {
                'success': False,
                'error': str(e),
                'stats': self.stats
            }
    
    def _discover_shop_id(self) -> str:
        """
        Discover shop ID from authenticated user
        
        This is useful when you don't know your shop ID yet.
        It fetches the current user's information and extracts their shop ID.
        """
        logger.info("Discovering shop ID from authenticated user")
        
        try:
            # This will call the /users/me endpoint
            shop_id = self.api_client._get_current_shop_id()
            logger.info(f"Discovered shop ID: {shop_id}")
            return shop_id
            
        except EtsyAPIError as e:
            logger.error(f"Failed to discover shop ID: {e}")
            raise
    
    def _fetch_shop_data(self) -> Dict[str, Any]:
        """
        Fetch shop information from Etsy API
        
        Makes the actual API call to get shop details.
        Includes error handling and logging.
        """
        logger.debug(f"Fetching shop data for shop_id: {self.shop_id}")
        
        try:
            shop_data = self.api_client.get_shop(self.shop_id)
            logger.debug(f"Retrieved shop: {shop_data.get('shop_name', 'Unknown')}")
            return shop_data
            
        except EtsyAPIError as e:
            logger.error(f"Failed to fetch shop data: {e}")
            raise
    
    def _fetch_sections_data(self) -> Optional[List[Dict[str, Any]]]:
        """
        Fetch shop sections (categories) from Etsy API
        
        Sections help organize products within a shop.
        Not all shops use sections, so this might return None.
        """
        logger.debug("Fetching shop sections")
        
        try:
            endpoint = f"/shops/{self.shop_id}/sections"
            response = self.api_client._make_request("GET", endpoint)
            data = self.api_client._handle_response(response)
            
            sections = data.get('results', [])
            logger.debug(f"Found {len(sections)} sections")
            return sections
            
        except EtsyAPIError as e:
            logger.warning(f"Failed to fetch sections: {e}")
            return None
    
    def _update_shop(self, db: Session, shop_data: Dict[str, Any]) -> Shop:
        """
        Update shop record in database
        
        This method:
        1. Finds or creates the shop record
        2. Detects what changed
        3. Updates the record
        4. Logs significant changes
        """
        # Get or create shop
        shop = get_or_create_shop(db, str(shop_data['shop_id']))
        
        # Track changes for logging
        changes = []
        
        # Check for significant changes before update
        if shop.shop_name and shop.shop_name != shop_data.get('shop_name'):
            changes.append(f"Name: '{shop.shop_name}' → '{shop_data.get('shop_name')}'")
        
        if shop.is_vacation != shop_data.get('is_vacation', False):
            vacation_status = "ON" if shop_data.get('is_vacation') else "OFF"
            changes.append(f"Vacation mode: {vacation_status}")
        
        old_active = shop.listing_active_count or 0
        new_active = shop_data.get('listing_active_count', 0)
        if abs(old_active - new_active) > 5:  # Significant change
            changes.append(f"Active listings: {old_active} → {new_active}")
        
        # Update shop data
        shop.update_from_etsy_data(shop_data)
        
        # Log changes
        if changes:
            logger.info(f"Shop '{shop.shop_name}' changes: {'; '.join(changes)}")
        
        self.stats['shops_updated'] += 1
        return shop
    
    def _update_sections(self, db: Session, shop: Shop, sections_data: List[Dict[str, Any]]):
        """
        Update shop sections in database
        
        Sections can be added, removed, or reordered by shop owners,
        so we need to handle all these cases.
        """
        # Get existing sections
        existing_sections = {s.etsy_section_id: s for s in 
                           db.query(ShopSection).filter_by(shop_id=shop.id).all()}
        
        seen_ids = set()
        
        for section_data in sections_data:
            section_id = str(section_data['section_id'])
            seen_ids.add(section_id)
            
            if section_id in existing_sections:
                # Update existing section
                section = existing_sections[section_id]
                section.title = section_data['title']
                section.rank = section_data.get('rank', 0)
                section.active_listing_count = section_data.get('active_listing_count', 0)
            else:
                # Create new section
                section = ShopSection(
                    shop_id=shop.id,
                    etsy_section_id=section_id,
                    title=section_data['title'],
                    rank=section_data.get('rank', 0),
                    active_listing_count=section_data.get('active_listing_count', 0)
                )
                db.add(section)
                logger.info(f"Added new section: {section.title}")
        
        # Remove sections that no longer exist
        for section_id, section in existing_sections.items():
            if section_id not in seen_ids:
                logger.info(f"Removing deleted section: {section.title}")
                db.delete(section)
        
        self.stats['sections_updated'] = len(sections_data)
    
    def _create_snapshot(self, db: Session, shop: Shop):
        """
        Create historical snapshot of current shop state
        
        Snapshots allow you to track changes over time and
        generate trend reports.
        """
        # Check if we already have a snapshot for today
        today = datetime.utcnow().date()
        existing_snapshot = db.query(ShopHistory).filter(
            ShopHistory.shop_id == shop.id,
            func.date(ShopHistory.snapshot_date) == today,
            ShopHistory.snapshot_type == 'daily'
        ).first()
        
        if existing_snapshot:
            # Update existing snapshot
            existing_snapshot.listing_active_count = shop.listing_active_count
            existing_snapshot.listing_inactive_count = shop.listing_inactive_count
            existing_snapshot.favorites_count = shop.favorites_count
            logger.debug("Updated existing daily snapshot")
        else:
            # Create new snapshot
            snapshot = ShopHistory.create_snapshot(shop, 'daily')
            db.add(snapshot)
            logger.debug("Created new daily snapshot")
    
    def _check_shop_alerts(self, db: Session, shop: Shop):
        """
        Check for conditions that should generate alerts
        
        This method implements business rules for when to alert
        the shop owner about important conditions.
        """
        alerts_generated = []
        
        # Check 1: Vacation mode
        if shop.is_vacation:
            # Check if we already have an active vacation alert
            existing_alert = db.query(Alert).filter(
                Alert.shop_id == shop.id,
                Alert.alert_type == 'vacation_mode',
                Alert.is_resolved == False
            ).first()
            
            if not existing_alert:
                alert = generate_alert(
                    db=db,
                    shop_id=shop.id,
                    alert_type='vacation_mode',
                    severity='warning',
                    title='Shop is in Vacation Mode',
                    message=f'Your shop has been in vacation mode since {shop.updated_at}. '
                           f'Customers cannot make purchases while vacation mode is active.',
                    suggested_action='Consider turning off vacation mode if you\'re ready to accept orders.'
                )
                alerts_generated.append(alert)
        
        # Check 2: Low active listings
        if shop.listing_active_count < 10:
            # Small shops might have fewer listings by design
            # Only alert if there's been a significant drop
            history = db.query(ShopHistory).filter(
                ShopHistory.shop_id == shop.id,
                ShopHistory.snapshot_date >= datetime.utcnow() - timedelta(days=7)
            ).order_by(ShopHistory.snapshot_date).first()
            
            if history and history.listing_active_count > shop.listing_active_count * 2:
                alert = generate_alert(
                    db=db,
                    shop_id=shop.id,
                    alert_type='low_active_listings',
                    severity='warning',
                    title='Significant Drop in Active Listings',
                    message=f'Active listings dropped from {history.listing_active_count} '
                           f'to {shop.listing_active_count} in the past week.',
                    metric_name='listing_active_count',
                    metric_value=shop.listing_active_count,
                    threshold_value=10,
                    suggested_action='Review expired or sold out listings and consider relisting.'
                )
                alerts_generated.append(alert)
        
        # Check 3: Stagnant favorites (no growth)
        if shop.favorites_count > 100:  # Only for established shops
            week_ago = datetime.utcnow() - timedelta(days=7)
            old_snapshot = db.query(ShopHistory).filter(
                ShopHistory.shop_id == shop.id,
                ShopHistory.snapshot_date <= week_ago
            ).order_by(ShopHistory.snapshot_date.desc()).first()
            
            if old_snapshot and old_snapshot.favorites_count >= shop.favorites_count:
                alert = generate_alert(
                    db=db,
                    shop_id=shop.id,
                    alert_type='stagnant_growth',
                    severity='info',
                    title='Shop Favorites Not Growing',
                    message=f'Shop favorites have not increased in the past week '
                           f'(still at {shop.favorites_count}).',
                    metric_name='favorites_count',
                    metric_value=shop.favorites_count,
                    suggested_action='Consider promoting your shop or adding new products to attract attention.'
                )
                alerts_generated.append(alert)
        
        # Update statistics
        self.stats['alerts_generated'] = len(alerts_generated)
        
        if alerts_generated:
            logger.info(f"Generated {len(alerts_generated)} alerts")
            for alert in alerts_generated:
                logger.debug(f"Alert: {alert.title}")
    
    def collect_historical_data(self, days_back: int = 30) -> Dict[str, Any]:
        """
        Collect historical data for trend analysis
        
        This method would typically be used during initial setup
        to backfill historical data if available from Etsy's API.
        
        Note: Etsy's API has limited historical data access,
        so this might not get everything you want.
        """
        logger.info(f"Collecting historical data for {days_back} days")
        
        # This is a placeholder - Etsy's API doesn't provide
        # extensive historical data, but you could:
        # 1. Fetch recent orders to build sales history
        # 2. Use current snapshot as starting point
        # 3. Gradually build history going forward
        
        return {
            'message': 'Historical data collection not fully implemented',
            'note': 'Etsy API has limited historical data access'
        }


# Convenience function for running the collector
def run_shop_collection(shop_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Run a single shop collection cycle
    
    This is what you'd call from a scheduler or manually
    to update shop data.
    
    Args:
        shop_id: Etsy shop ID (optional)
        
    Returns:
        Collection results dictionary
    """
    collector = ShopCollector(shop_id)
    return collector.collect()


# Example of how to use in a scheduled task
if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run collection
    result = run_shop_collection()
    
    if result['success']:
        print(f"✓ Shop collection successful!")
        print(f"  - Duration: {result['duration']:.2f} seconds")
        print(f"  - Shops updated: {result['stats']['shops_updated']}")
        print(f"  - Alerts generated: {result['stats']['alerts_generated']}")
    else:
        print(f"✗ Shop collection failed: {result['error']}")
        print(f"  - Errors: {result['stats']['errors']}")