from datetime import datetime, timezone
from mongoengine import (
    Document, StringField, DateTimeField, ReferenceField
)


class BusinessNews(Document):
    meta = {'collection': 'business_news', 'indexes': ['business']}

    business = ReferenceField('Business', required=True)
    sector = ReferenceField('BusinessSector', null=True)
    headline = StringField(max_length=500, required=True)
    summary = StringField()
    source_name = StringField(max_length=255)
    article_url = StringField(max_length=1000, required=True)
    published_at = DateTimeField()
    cached_at = DateTimeField(required=True)
    refresh_after = DateTimeField(required=True)
