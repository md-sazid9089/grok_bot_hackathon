from datetime import datetime, timezone
from mongoengine import (
    Document, StringField, BooleanField, IntField, FloatField,
    DateTimeField, ReferenceField, ListField
)


class Logo(Document):
    meta = {'collection': 'logos', 'indexes': ['business']}

    business = ReferenceField('Business', required=True)
    keyword = StringField(max_length=255, required=True)
    file_url = StringField(max_length=1000, required=True)
    associated_objects = ListField()    # list of strings
    source_image_urls = ListField()     # list of URLs
    style = StringField(max_length=50, default='badge')
    palette_primary = StringField(max_length=7)
    palette_accent = StringField(max_length=7)
    palette_bg = StringField(max_length=7)
    is_current = BooleanField(default=True)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))


class BusinessName(Document):
    meta = {'collection': 'business_names', 'indexes': ['business']}

    business = ReferenceField('Business', required=True)
    name_text = StringField(max_length=255, required=True)
    rationale = StringField()
    is_favorite = BooleanField(default=False)
    generation_batch = IntField(required=True, default=1)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))


class AdvertisingTactic(Document):
    meta = {'collection': 'advertising_tactics', 'indexes': ['business']}

    business = ReferenceField('Business', required=True)
    tactic_name = StringField(max_length=255, required=True)
    description = StringField(required=True)
    estimated_cost_min = FloatField()
    estimated_cost_max = FloatField()
    expected_reach = StringField(max_length=255)
    generation_batch = IntField(required=True, default=1)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
