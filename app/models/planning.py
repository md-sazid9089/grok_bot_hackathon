from datetime import datetime, timezone
from mongoengine import (
    Document, StringField, BooleanField, IntField, FloatField,
    DateTimeField, ReferenceField, ListField, DictField
)


class SwotAnalysis(Document):
    meta = {'collection': 'swot_analysis', 'indexes': ['business']}

    business = ReferenceField('Business', unique=True, required=True)
    strengths = ListField()
    weaknesses = ListField()
    opportunities = ListField()
    threats = ListField()
    ai_suggestions_generated = BooleanField(default=False)
    ai_suggestions_cache = DictField()
    ai_suggestions_at = DateTimeField()
    updated_at = DateTimeField(default=lambda: datetime.now(timezone.utc))


class RiskAnalysis(Document):
    meta = {'collection': 'risk_analysis', 'indexes': ['business']}

    business = ReferenceField('Business', required=True)
    overall_score = FloatField()
    competition_score = FloatField()
    competitor_proximity_score = FloatField()
    feasibility_score = FloatField()
    roi_progress_score = FloatField()
    competition_detail = StringField()
    proximity_detail = StringField()
    feasibility_detail = StringField()
    roi_detail = StringField()
    full_report = StringField()
    profile_snapshot = DictField()
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))


class InvestmentResource(Document):
    meta = {'collection': 'investment_resources', 'indexes': ['business', 'sector']}

    business = ReferenceField('Business', required=True)
    sector = ReferenceField('BusinessSector', required=True)
    resource_name = StringField(max_length=255, required=True)
    resource_type = StringField(
        choices=['grant', 'loan', 'accelerator', 'vc', 'angel', 'crowdfunding', 'other'],
        required=True
    )
    description = StringField()
    url = StringField(max_length=500)
    eligibility_notes = StringField()
    amount_range = StringField(max_length=255)
    cached_at = DateTimeField(required=True)
    refresh_after = DateTimeField(required=True)


class ActionItem(Document):
    meta = {'collection': 'action_items', 'indexes': ['business']}

    business = ReferenceField('Business', required=True)
    phase = StringField(choices=['pre_launch', 'growth'], required=True)
    title = StringField(max_length=255, required=True)
    description = StringField()
    priority = IntField(default=5)
    is_completed = BooleanField(default=False)
    completed_at = DateTimeField()
    generation_batch = IntField(required=True, default=1)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
