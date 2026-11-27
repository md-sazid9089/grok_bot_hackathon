from datetime import datetime, timezone
from mongoengine import (
    Document, StringField, FloatField, DateTimeField, ReferenceField
)


class Negotiation(Document):
    meta = {
        'collection': 'negotiations',
        'indexes': ['business', 'funder'],
    }

    business = ReferenceField('Business', required=True)
    funder = ReferenceField('FunderProfile', required=True)

    equity_pct = FloatField(required=True)         # percentage being negotiated
    offered_price = FloatField(required=True)      # investor's offer
    counter_price = FloatField(null=True)          # business counter (nullable)

    status = StringField(
        choices=['pending', 'countered', 'accepted', 'declined', 'paid'],
        default='pending',
        required=True,
    )

    stripe_payment_intent = StringField(max_length=255)
    solana_reference = StringField(max_length=128)   # Solana Pay reference key

    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
    updated_at = DateTimeField(default=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return f'<Negotiation {self.status} biz={self.business.id} funder={self.funder.id}>'
