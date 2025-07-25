# src/collectors/listing_collector.py

import logging
from datetime import datetime
from typing import Dict, Any
from decimal import Decimal

from sqlalchemy.orm import Session

from src.api.client import EtsyAPIClient
from src.models.database import get_db
from src.models.shop import get_or_create_shop
from src.models.listing import Listing, ListingVariation

logger = logging.getLogger(__name__)

class ListingCollector:
    """Collects and updates listing and inventory data from Etsy."""

    def __init__(self, shop_id: str = None):
        self.api_client = EtsyAPIClient(shop_id=shop_id)
        self.shop_id = shop_id
        self.stats = {'listings_processed': 0, 'inventory_updated': 0, 'errors': 0}

    def collect(self) -> Dict[str, Any]:
        logger.info("Starting listing data collection.")
        start_time = datetime.utcnow()

        try:
            if not self.shop_id:
                self.shop_id = self.api_client._get_current_shop_id()

            with get_db() as db:
                shop = get_or_create_shop(db, self.shop_id)
                all_listings_data = self.api_client.get_all_listings(shop_id=self.shop_id)
                self.stats['listings_processed'] = len(all_listings_data)

                for listing_data in all_listings_data:
                    self._process_listing(db, shop.id, listing_data)
                
                db.commit()

            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(f"Listing collection completed in {duration:.2f} seconds. Stats: {self.stats}")
            return {'success': True, 'duration': duration, 'stats': self.stats}

        except Exception as e:
            logger.error(f"Listing collection failed: {str(e)}", exc_info=True)
            self.stats['errors'] += 1
            return {'success': False, 'error': str(e), 'stats': self.stats}

    def _process_listing(self, db: Session, local_shop_id: int, listing_data: Dict[str, Any]):
        """Process a single listing and its inventory."""
        etsy_listing_id = str(listing_data['listing_id'])
        listing = db.query(Listing).filter_by(etsy_listing_id=etsy_listing_id).first()
        if not listing:
            listing = Listing(shop_id=local_shop_id)
            db.add(listing)

        listing.update_from_etsy_data(listing_data)
        
        # If the listing has variations, fetch detailed inventory
        if listing_data.get('has_variations', False):
            try:
                inventory_data = self.api_client.get_listing_inventory(listing.etsy_listing_id)
                self._update_inventory(db, listing, inventory_data)
                self.stats['inventory_updated'] += 1
            except Exception as e:
                logger.error(f"Failed to fetch inventory for listing {etsy_listing_id}: {e}")
                self.stats['errors'] += 1

    def _update_inventory(self, db: Session, listing: Listing, inventory_data: Dict[str, Any]):
        """Update inventory and variations for a listing."""
        # Clear existing variations to resync
        db.query(ListingVariation).filter_by(listing_id=listing.id).delete()
        
        products = inventory_data.get('products', [])
        for product_data in products:
            for prop in product_data.get('property_values', []):
                for i, value_id in enumerate(prop.get('value_ids', [])):
                    variation = ListingVariation(
                        listing_id=listing.id,
                        property_id=prop.get('property_id'),
                        property_name=prop.get('property_name'),
                        value_id=value_id,
                        value=prop.get('values', [])[i]
                    )
                    # Find corresponding offering for price/quantity
                    offering = self._find_offering(product_data, prop, value_id)
                    if offering:
                        variation.quantity = offering.get('quantity')
                        if 'price' in offering:
                             variation.price_diff_cents = int(Decimal(offering['price']['amount']) / Decimal(offering['price']['divisor']) * 100) - listing.price_cents
                    
                    db.add(variation)
    
    def _find_offering(self, product_data, prop, value_id):
        # Simplified logic to associate offerings with variations
        # A more robust solution might be needed for complex variation combinations
        if len(product_data.get('offerings', [])) == 1:
            return product_data['offerings'][0]
        return None # Placeholder for more complex logic
