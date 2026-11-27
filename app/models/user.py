from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from mongoengine import (
    Document, EmbeddedDocument, StringField, BooleanField,
    DateTimeField, ReferenceField, EmbeddedDocumentField, CASCADE
)


class UserSettings(EmbeddedDocument):
    show_business_in_directory = BooleanField(default=False)
    show_location_publicly = BooleanField(default=False)
    show_email_publicly = BooleanField(default=False)
    show_phone_publicly = BooleanField(default=False)
    email_notifications = BooleanField(default=True)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
    updated_at = DateTimeField(default=lambda: datetime.now(timezone.utc))


class User(UserMixin, Document):
    meta = {'collection': 'users', 'indexes': ['email']}

    email = StringField(max_length=255, unique=True, required=True)
    password_hash = StringField(max_length=255)
    first_name = StringField(max_length=100, required=True)
    last_name = StringField(max_length=100, required=True)
    phone = StringField(max_length=30)
    address_line1 = StringField(max_length=255)
    address_line2 = StringField(max_length=255)
    city = StringField(max_length=100)
    state = StringField(max_length=100)
    zip_code = StringField(max_length=20)
    country = StringField(max_length=100)
    bio = StringField()
    profile_photo_url = StringField(max_length=1000)
    social_instagram = StringField(max_length=255)
    social_linkedin = StringField(max_length=255)
    social_twitter = StringField(max_length=255)
    social_tiktok = StringField(max_length=255)
    social_facebook = StringField(max_length=255)
    social_website = StringField(max_length=500)
    is_funder = BooleanField(default=False, required=True)
    is_verified = BooleanField(default=False)
    is_admin_investor = BooleanField(default=False)  # bypasses Stripe/Solana payment requirement
    # Reference to active business (null if none selected)
    active_business = ReferenceField('Business', null=True)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
    updated_at = DateTimeField(default=lambda: datetime.now(timezone.utc))

    # Embedded settings
    settings = EmbeddedDocumentField(UserSettings, default=UserSettings)

    def get_id(self):
        return str(self.id)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)

    @property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'

    @property
    def funder_profile(self):
        from app.models.funder import FunderProfile
        return FunderProfile.objects(user=self).first()

    def __repr__(self):
        return f'<User {self.email}>'
