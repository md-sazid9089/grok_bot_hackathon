from datetime import datetime, timezone
from mongoengine import (
    Document, StringField, BooleanField, IntField, FloatField,
    DateTimeField, ReferenceField
)


class Product(Document):
    meta = {'collection': 'products', 'indexes': ['business']}

    business = ReferenceField('Business', required=True)
    name = StringField(max_length=255, required=True)
    type = StringField(choices=['product', 'service'], required=True)
    category = StringField(max_length=255)
    description = StringField()
    cost_to_produce = FloatField()
    price_to_charge = FloatField()
    estimated_monthly_sales = IntField()
    is_active = BooleanField(default=True)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
    updated_at = DateTimeField(default=lambda: datetime.now(timezone.utc))

    @property
    def suggestions(self):
        return list(ProductSuggestion.objects(product=self))

    @property
    def active_suggestions(self):
        return list(ProductSuggestion.objects(product=self, is_dismissed=False))

    @property
    def margin(self):
        if self.price_to_charge and self.cost_to_produce:
            return float(self.price_to_charge) - float(self.cost_to_produce)
        return None

    def __repr__(self):
        return f'<Product {self.name}>'


class ProductSuggestion(Document):
    meta = {'collection': 'product_suggestions', 'indexes': ['product']}

    product = ReferenceField(Product, required=True)
    suggestion_text = StringField(required=True)
    is_dismissed = BooleanField(default=False)
    dismissed_at = DateTimeField()
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
