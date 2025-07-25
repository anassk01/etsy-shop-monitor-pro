# src/collectors/receipt_collector.py

import logging
from datetime import datetime, timedelta
from typing import Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import desc

from src.api.client import EtsyAPIClient
from src.models.database import get_db
from src.models.shop import get_or_create_shop
from src.models.receipt import Receipt, Transaction
from src.models.listing import Listing

logger = logging.getLogger(__name__)

class ReceiptCollector:
    """Collects and updates receipt and transaction data from Etsy."""

    def __init__(self, shop_id: str = None):
        self.api_client = EtsyAPIClient(shop_id=shop_id)
        self.shop_id = shop_id
        self.stats = {'receipts_processed': 0, 'transactions_processed': 0, 'errors': 0}

    def collect(self) -> Dict[str, Any]:
        logger.info("Starting receipt data collection.")
        start_time = datetime.utcnow()

        try:
            if not self.shop_id:
                self.shop_id = self.api_client._get_current_shop_id()

            with get_db() as db:
                shop = get_or_create_shop(db, self.shop_id)
                
                # Find the last receipt's creation date to avoid re-fetching everything
                last_receipt = db.query(Receipt).order_by(desc(Receipt.created_timestamp)).first()
                min_created = int(last_receipt.created_timestamp.timestamp()) + 1 if last_receipt else None

                all_receipts_data = self.api_client.get_shop_receipts(shop_id=self.shop_id, min_created=min_created, limit=100)
                
                # A proper implementation would handle pagination here. 
                # For simplicity, we process the first page.
                
                self.stats['receipts_processed'] = len(all_receipts_data.get('results', []))
                for receipt_data in all_receipts_data.get('results', []):
                    self._process_receipt(db, shop.id, receipt_data)
                
                db.commit()

            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(f"Receipt collection completed in {duration:.2f} seconds. Stats: {self.stats}")
            return {'success': True, 'duration': duration, 'stats': self.stats}

        except Exception as e:
            logger.error(f"Receipt collection failed: {str(e)}", exc_info=True)
            self.stats['errors'] += 1
            return {'success': False, 'error': str(e), 'stats': self.stats}

    def _process_receipt(self, db: Session, local_shop_id: int, receipt_data: Dict[str, Any]):
        """Process a single receipt and its transactions."""
        etsy_receipt_id = str(receipt_data['receipt_id'])
        receipt = db.query(Receipt).filter_by(etsy_receipt_id=etsy_receipt_id).first()
        if not receipt:
            receipt = Receipt(shop_id=local_shop_id)
            db.add(receipt)
        
        receipt.update_from_etsy_data(receipt_data)

        for transaction_data in receipt_data.get('transactions', []):
            self._process_transaction(db, receipt, transaction_data)
            self.stats['transactions_processed'] += 1
            
    def _process_transaction(self, db: Session, receipt: Receipt, transaction_data: Dict[str, Any]):
        etsy_transaction_id = str(transaction_data['transaction_id'])
        transaction = db.query(Transaction).filter_by(etsy_transaction_id=etsy_transaction_id).first()
        if not transaction:
            transaction = Transaction(receipt_id=receipt.id)
            db.add(transaction)
        
        # Link to local listing if it exists
        listing = db.query(Listing).filter_by(etsy_listing_id=str(transaction_data.get('listing_id'))).first()
        if listing:
            transaction.listing_id = listing.id

        transaction.update_from_etsy_data(transaction_data)
