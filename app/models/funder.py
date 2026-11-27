from datetime import datetime, timezone
from mongoengine import (
    Document, StringField, BooleanField, IntField, FloatField,
    DateTimeField, DateField, ReferenceField, ListField, DictField
)


class FunderProfile(Document):
    meta = {'collection': 'funder_profiles', 'indexes': ['user']}

    user = ReferenceField('User', unique=True, required=True)
    organization_name = StringField(max_length=255)
    funder_type = StringField(
        choices=['angel', 'vc', 'accelerator', 'bank', 'grant_org', 'other'],
        required=True
    )
    sectors_of_interest = ListField()       # list of BusinessSector string IDs
    min_investment = FloatField()
    max_investment = FloatField()
    description = StringField()
    location_city = StringField(max_length=100)
    location_state = StringField(max_length=100)
    location_country = StringField(max_length=100)
    website_url = StringField(max_length=500)
    contact_email = StringField(max_length=255)
    investment_types_offered = ListField()  # list of strings: equity, loan, etc.
    is_active = BooleanField(default=True)
    is_public = BooleanField(default=True)
    # Boost / exposure
    boosted_until = DateTimeField(null=True)
    boost_tier = IntField(default=0)
    # Stripe customer ID (for recurring billing)
    stripe_customer_id = StringField(max_length=255)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
    updated_at = DateTimeField(default=lambda: datetime.now(timezone.utc))

    @property
    def investments(self):
        return list(FunderInvestment.objects(funder=self))

    @property
    def watchlist(self):
        return list(FunderWatchlist.objects(funder=self))


class FunderInvestment(Document):
    meta = {
        'collection': 'funder_investments',
        'indexes': [{'fields': ['funder', 'business'], 'unique': True}],
    }

    funder = ReferenceField(FunderProfile, required=True)
    business = ReferenceField('Business', required=True)
    investment_amount = FloatField()
    equity_percentage = FloatField()
    investment_date = DateField()
    investment_type = StringField(
        choices=['equity', 'loan', 'grant', 'convertible_note', 'revenue_share', 'other'],
        required=True
    )
    notes = StringField()
    status = StringField(
        choices=['active', 'exited', 'written_off', 'pending'],
        default='active'
    )
    stripe_payment_intent = StringField(max_length=255)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
    updated_at = DateTimeField(default=lambda: datetime.now(timezone.utc))


class FunderWatchlist(Document):
    meta = {
        'collection': 'funder_watchlist',
        'indexes': [{'fields': ['funder', 'business'], 'unique': True}],
    }

    funder = ReferenceField(FunderProfile, required=True)
    business = ReferenceField('Business', required=True)
    notes = StringField()
    added_at = DateTimeField(default=lambda: datetime.now(timezone.utc))


class SectorLeadersCache(Document):
    meta = {'collection': 'sector_leaders_cache', 'indexes': ['sector']}

    sector = ReferenceField('BusinessSector', null=True)
    area_query = StringField(max_length=500, required=True)
    area_normalized = StringField(max_length=500)
    ranked_businesses = ListField()     # ordered list of {business_id, scores}
    scoring_criteria = DictField()
    sector_summary = StringField()      # Claude-generated narrative
    cached_at = DateTimeField(required=True)
    refresh_after = DateTimeField(required=True)
