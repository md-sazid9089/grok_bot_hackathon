from datetime import datetime, timezone
from mongoengine import (
    Document, StringField, BooleanField, DateTimeField, ReferenceField
)


class NetworkingProfile(Document):
    meta = {'collection': 'networking_profiles', 'indexes': ['business']}

    business = ReferenceField('Business', unique=True, required=True)
    display_name = StringField(max_length=255)
    display_description = StringField()
    display_sector = BooleanField(default=True)
    display_location = BooleanField(default=False)
    display_website = BooleanField(default=False)
    is_visible = BooleanField(default=False)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
    updated_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
