from datetime import datetime, timezone
from mongoengine import (
    Document, StringField, BooleanField, IntField, FloatField,
    DateTimeField, ReferenceField, ListField, DictField
)


class MarketingTactic(Document):
    meta = {'collection': 'marketing_tactics', 'indexes': ['business']}

    business = ReferenceField('Business', required=True)
    tactic_name = StringField(max_length=255, required=True)
    description = StringField(required=True)
    impactfulness_rating = IntField()   # 1-5
    cost_rating = IntField()            # 1-5
    display_index = IntField()
    ai_exhausted = BooleanField(default=False)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))


class MarketSaturation(Document):
    meta = {'collection': 'market_saturation', 'indexes': ['business']}

    business = ReferenceField('Business', required=True)
    location_query = StringField(max_length=500, required=True)
    location_normalized = StringField(max_length=500)
    sector = ReferenceField('BusinessSector', null=True)
    saturation_score = FloatField()
    narrative = StringField()
    competitor_count = IntField()
    competitor_data = ListField()
    cached_at = DateTimeField(required=True)
    refresh_after = DateTimeField(required=True)
