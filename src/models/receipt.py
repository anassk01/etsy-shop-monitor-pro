# src/models/receipt.py

"""
Receipt and Transaction Models
Represents Etsy orders and the items within them
"""

from datetime import datetime
from typing import Dict, Any
from decimal import Decimal

from .database import (
    Base, Column, Integer, String, Boolean, DateTime, Text, JSON,
    ForeignKey, Index, relationship, TimestampMixin
)

class Receipt(Base, TimestampMixin):
    """
    Represents an order placed in the shop.
    Contains all buyer, shipping, and payment information for a single order.
    """
    __tablename__ = "receipts"

    id = Column(Integer, primary_key=True)
    etsy_receipt_id = Column(String(50), unique=True, nullable=False, index=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False)

    # Buyer information
    buyer_user_id = Column(Integer, index=True)
    buyer_email = Column(String(255))
    buyer_name = Column(String(255))

    # Shipping information
    shipping_address_1 = Column(String(255))
    shipping_address_2 = Column(String(255))
    shipping_city = Column(String(100))
    shipping_state = Column(String(100))
    shipping_zip = Column(String(50))
    shipping_country_iso = Column(String(2))

    # Order status
    status = Column(String(50)) # paid, completed, open, payment processing, canceled
    is_paid = Column(Boolean, default=False)
    is_shipped = Column(Boolean, default=False)
    is_gift = Column(Boolean, default=False)

    # Timestamps from Etsy
    created_timestamp = Column(DateTime)
    paid_timestamp = Column(DateTime)
    shipped_timestamp = Column(DateTime)

    # Financials (in cents)
    grandtotal_cents = Column(Integer)
    subtotal_cents = Column(Integer)
    total_price_cents = Column(Integer)
    total_shipping_cost_cents = Column(Integer)
    total_tax_cost_cents = Column(Integer)
    total_vat_cost_cents = Column(Integer)
    discount_cents = Column(Integer)
    gift_wrap_price_cents = Column(Integer)
    
    # Relationships
    shop = relationship("Shop", back_populates="receipts")
    transactions = relationship("Transaction", back_populates="receipt", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Receipt(id={self.id}, etsy_id={self.etsy_receipt_id}, status='{self.status}')>"

    def update_from_etsy_data(self, etsy_data: Dict[str, Any]):
        """Update receipt from Etsy API response"""
        self.etsy_receipt_id = str(etsy_data['receipt_id'])
        self.buyer_user_id = etsy_data.get('buyer_user_id')
        self.buyer_email = etsy_data.get('buyer_email')
        self.buyer_name = etsy_data.get('name')
        self.shipping_address_1 = etsy_data.get('first_line')
        self.shipping_address_2 = etsy_data.get('second_line')
        self.shipping_city = etsy_data.get('city')
        self.shipping_state = etsy_data.get('state')
        self.shipping_zip = etsy_data.get('zip')
        self.shipping_country_iso = etsy_data.get('country_iso')
        self.status = etsy_data.get('status')
        self.is_paid = etsy_data.get('is_paid', False)
        self.is_shipped = etsy_data.get('is_shipped', False)
        self.is_gift = etsy_data.get('is_gift', False)
        self.created_timestamp = datetime.fromtimestamp(etsy_data.get('created_timestamp')) if etsy_data.get('created_timestamp') else None
        self.paid_timestamp = datetime.fromtimestamp(etsy_data.get('paid_timestamp')) if etsy_data.get('paid_timestamp') else None
        self.shipped_timestamp = datetime.fromtimestamp(etsy_data.get('shipped_timestamp')) if etsy_data.get('shipped_timestamp') else None

        # Handle monetary values safely
        for field in ['grandtotal', 'subtotal', 'total_price', 'total_shipping_cost', 'total_tax_cost', 'total_vat_cost', 'discount_amt', 'gift_wrap_price']:
            if etsy_data.get(field):
                amount = etsy_data[field].get('amount', 0)
                divisor = etsy_data[field].get('divisor', 100)
                cents = int(Decimal(amount) / Decimal(divisor) * 100)
                field_name_cents = f"{field}_cents" if field != 'discount_amt' else 'discount_cents'
                setattr(self, field_name_cents, cents)

class Transaction(Base, TimestampMixin):
    """
    Represents a single item within a receipt (an order line item).
    """
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True)
    etsy_transaction_id = Column(String(50), unique=True, nullable=False, index=True)
    receipt_id = Column(Integer, ForeignKey("receipts.id"), nullable=False)
    
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=True)
    etsy_listing_id = Column(String(50), index=True)
    
    title = Column(String(500))
    quantity = Column(Integer)
    sku = Column(String(255))
    
    # Financials (in cents)
    price_cents = Column(Integer)
    shipping_cost_cents = Column(Integer)
    
    variations = Column(JSON)
    
    # Relationships
    receipt = relationship("Receipt", back_populates="transactions")
    listing = relationship("Listing")

    def __repr__(self):
        return f"<Transaction(id={self.id}, etsy_id={self.etsy_transaction_id}, quantity={self.quantity})>"

    def update_from_etsy_data(self, etsy_data: Dict[str, Any]):
        self.etsy_transaction_id = str(etsy_data['transaction_id'])
        self.etsy_listing_id = str(etsy_data.get('listing_id'))
        self.title = etsy_data.get('title')
        self.quantity = etsy_data.get('quantity')
        self.sku = etsy_data.get('sku')
        self.variations = etsy_data.get('variations')
        
        if etsy_data.get('price'):
            self.price_cents = int(Decimal(etsy_data['price']['amount']) / Decimal(etsy_data['price']['divisor']) * 100)
        
        if etsy_data.get('shipping_cost'):
            self.shipping_cost_cents = int(Decimal(etsy_data['shipping_cost']['amount']) / Decimal(etsy_data['shipping_cost']['divisor']) * 100)
