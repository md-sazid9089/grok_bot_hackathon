from datetime import datetime, timezone
from mongoengine import (
    Document, StringField, BooleanField, IntField, FloatField,
    DateTimeField, DateField, ReferenceField, ListField, DictField
)

STAGE_CHOICES = [
    'pre_idea', 'idea', 'validation', 'pre_seed', 'seed',
    'series_a', 'series_b', 'growth', 'mature', 'exit',
    # Legacy values kept so existing DB documents pass validation
    'pre_launch', 'launched', 'growing', 'paused', 'closed',
]

STAGE_LABELS = {
    'pre_idea':   'Pre-Idea',
    'idea':       'Idea',
    'validation': 'Validation',
    'pre_seed':   'Pre-Seed',
    'seed':       'Seed',
    'series_a':   'Series A',
    'series_b':   'Series B',
    'growth':     'Growth',
    'mature':     'Mature / Scaling',
    'exit':       'Exit / Acquired',
    # Legacy display labels
    'pre_launch': 'Pre-Launch',
    'launched':   'Launched',
    'growing':    'Growing',
    'paused':     'Paused',
    'closed':     'Closed',
}

# Maps old status values → new stage slugs (used in migration)
LEGACY_STAGE_MAP = {
    'pre_launch': 'pre_seed',
    'launched':   'seed',
    'growing':    'growth',
    'paused':     'validation',
    'closed':     'exit',
}


class BusinessSector(Document):
    meta = {'collection': 'business_sectors', 'indexes': ['slug']}

    name = StringField(max_length=150, unique=True, required=True)
    slug = StringField(max_length=150, unique=True, required=True)
    description = StringField()

    def __repr__(self):
        return f'<BusinessSector {self.name}>'


class Business(Document):
    meta = {
        'collection': 'businesses',
        'indexes': ['owner', 'sector'],
    }

    owner = ReferenceField('User', required=True)

    # --- Section A: Core Identity ---
    name = StringField(max_length=255, required=True)
    tagline = StringField(max_length=500)
    description = StringField()
    founding_date = DateField()
    legal_structure = StringField(
        choices=['sole_proprietorship', 'partnership', 'llc', 'corporation',
                 'nonprofit', 'cooperative', 'other']
    )
    ein = StringField(max_length=20)
    website_url = StringField(max_length=500)
    status = StringField(
        choices=STAGE_CHOICES,
        default='idea'
    )
    stage_changed_at = DateTimeField(null=True)

    # --- Section B: Sector ---
    sector = ReferenceField(BusinessSector, null=True)
    sub_sector = StringField(max_length=255)

    # --- Section C: Location ---
    address_line1 = StringField(max_length=255)
    address_line2 = StringField(max_length=255)
    city = StringField(max_length=100)
    state = StringField(max_length=100)
    zip_code = StringField(max_length=20)
    country = StringField(max_length=100)
    geographic_scope = StringField(
        choices=['local', 'regional', 'national', 'international', 'online_only']
    )
    operates_online = BooleanField(default=False)
    operates_physically = BooleanField(default=False)

    # --- Section D: Target Market ---
    target_demographics = StringField()
    target_psychographics = StringField()
    target_age_min = IntField()
    target_age_max = IntField()
    target_income_min = IntField()
    target_income_max = IntField()
    target_gender = StringField(max_length=100)
    target_location_description = StringField()

    # --- Section E: Products/Services Summary ---
    products_services_summary = StringField()
    primary_product_type = StringField(choices=['product', 'service', 'both'])

    # --- Section F: Financial ---
    startup_costs = FloatField()
    monthly_operating_expenses = FloatField()
    monthly_revenue_projection = FloatField()
    annual_revenue_projection = FloatField()
    revenue_projection_year1 = FloatField()
    revenue_projection_year3 = FloatField()
    revenue_projection_year5 = FloatField()
    break_even_point_months = IntField()
    break_even_revenue = FloatField()
    funding_received = FloatField()
    funding_needed = FloatField()
    funding_sources = StringField()
    pricing_strategy = StringField(max_length=255)
    budget_range = StringField(
        choices=['under_1k', '1k_10k', '10k_50k', '50k_100k', '100k_500k', '500k_plus']
    )

    # --- Section G: Competition ---
    main_competitors = StringField()
    competitive_advantage = StringField()
    unique_value_proposition = StringField()
    market_share_estimate = StringField(max_length=255)

    # --- Section H: Marketing & Brand ---
    marketing_channels = StringField()
    marketing_budget_monthly = FloatField()
    brand_keywords = StringField()
    brand_colors = StringField(max_length=255)
    brand_tone = StringField(max_length=255)
    social_media_instagram = StringField(max_length=255)
    social_media_facebook = StringField(max_length=255)
    social_media_twitter = StringField(max_length=255)
    social_media_linkedin = StringField(max_length=255)
    social_media_tiktok = StringField(max_length=255)
    social_media_other = StringField()

    # --- Section I: Operations ---
    num_employees = IntField()
    num_contractors = IntField()
    hours_of_operation = StringField(max_length=255)
    key_suppliers = StringField()
    production_process = StringField()
    technology_used = StringField()

    # --- Section J: Goals & Vision ---
    mission_statement = StringField()
    vision_statement = StringField()
    goal_year1 = StringField()
    goal_year3 = StringField()
    goal_year5 = StringField()
    exit_strategy = StringField(max_length=255)

    # --- Section L: Equity Listing ---
    equity_pct_available = FloatField()
    equity_asking_price = FloatField()
    equity_min_price = FloatField()
    equity_listing_active = BooleanField(default=False)
    equity_ai_valuation_low = FloatField()
    equity_ai_valuation_high = FloatField()
    equity_listed_at = DateTimeField(null=True)

    # --- Section K: Metadata ---
    boosted_until = DateTimeField(null=True)
    data_completeness_score = FloatField(default=0.0)
    profile_dirty = BooleanField(default=False)
    is_public = BooleanField(default=False)
    plan_document_url = StringField(max_length=1000)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
    updated_at = DateTimeField(default=lambda: datetime.now(timezone.utc))

    # ── Back-reference properties ──────────────────────────────────────────────

    @property
    def user_id(self):
        """Backward compat — returns the owner's string ID."""
        return str(self.owner.id) if self.owner else None

    @property
    def sector_id(self):
        """Backward compat — returns the sector's string ID."""
        return str(self.sector.id) if self.sector else None

    @property
    def products(self):
        from app.models.product import Product
        return list(Product.objects(business=self, is_active=True))

    @property
    def logos(self):
        from app.models.branding import Logo
        return list(Logo.objects(business=self))

    @property
    def names(self):
        from app.models.branding import BusinessName
        return list(BusinessName.objects(business=self))

    @property
    def advertising_tactics(self):
        from app.models.branding import AdvertisingTactic
        return list(AdvertisingTactic.objects(business=self))

    @property
    def swot(self):
        from app.models.planning import SwotAnalysis
        return SwotAnalysis.objects(business=self).first()

    @property
    def risk_analyses(self):
        from app.models.planning import RiskAnalysis
        return list(RiskAnalysis.objects(business=self))

    @property
    def investment_resources(self):
        from app.models.planning import InvestmentResource
        return list(InvestmentResource.objects(business=self))

    @property
    def action_items(self):
        from app.models.planning import ActionItem
        return list(ActionItem.objects(business=self))

    @property
    def marketing_tactics(self):
        from app.models.research import MarketingTactic
        return list(MarketingTactic.objects(business=self))

    @property
    def saturation_analyses(self):
        from app.models.research import MarketSaturation
        return list(MarketSaturation.objects(business=self))

    @property
    def news_articles(self):
        from app.models.news import BusinessNews
        return list(BusinessNews.objects(business=self))

    @property
    def chatbot_conversation(self):
        from app.models.chatbot import ChatbotConversation
        return ChatbotConversation.objects(business=self).first()

    @property
    def networking_profile(self):
        from app.models.networking import NetworkingProfile
        return NetworkingProfile.objects(business=self).first()

    # ── Field metadata for type coercion (replaces SQLAlchemy __table__ introspection) ──

    COLUMN_TYPES = {
        'name': 'string', 'tagline': 'string', 'description': 'text',
        'founding_date': 'date', 'legal_structure': 'enum', 'ein': 'string',
        'website_url': 'string', 'status': 'enum', 'sub_sector': 'string',
        'address_line1': 'string', 'address_line2': 'string', 'city': 'string',
        'state': 'string', 'zip_code': 'string', 'country': 'string',
        'geographic_scope': 'enum', 'operates_online': 'boolean',
        'operates_physically': 'boolean',
        'target_demographics': 'text', 'target_psychographics': 'text',
        'target_age_min': 'integer', 'target_age_max': 'integer',
        'target_income_min': 'integer', 'target_income_max': 'integer',
        'target_gender': 'string', 'target_location_description': 'text',
        'products_services_summary': 'text', 'primary_product_type': 'enum',
        'startup_costs': 'numeric', 'monthly_operating_expenses': 'numeric',
        'monthly_revenue_projection': 'numeric', 'annual_revenue_projection': 'numeric',
        'revenue_projection_year1': 'numeric', 'revenue_projection_year3': 'numeric',
        'revenue_projection_year5': 'numeric', 'break_even_point_months': 'integer',
        'break_even_revenue': 'numeric', 'funding_received': 'numeric',
        'funding_needed': 'numeric', 'funding_sources': 'text',
        'pricing_strategy': 'string', 'budget_range': 'enum',
        'main_competitors': 'text', 'competitive_advantage': 'text',
        'unique_value_proposition': 'text', 'market_share_estimate': 'string',
        'marketing_channels': 'text', 'marketing_budget_monthly': 'numeric',
        'brand_keywords': 'text', 'brand_colors': 'string', 'brand_tone': 'string',
        'social_media_instagram': 'string', 'social_media_facebook': 'string',
        'social_media_twitter': 'string', 'social_media_linkedin': 'string',
        'social_media_tiktok': 'string', 'social_media_other': 'text',
        'num_employees': 'integer', 'num_contractors': 'integer',
        'hours_of_operation': 'string', 'key_suppliers': 'text',
        'production_process': 'text', 'technology_used': 'text',
        'mission_statement': 'text', 'vision_statement': 'text',
        'goal_year1': 'text', 'goal_year3': 'text', 'goal_year5': 'text',
        'exit_strategy': 'string',
        'data_completeness_score': 'numeric', 'profile_dirty': 'boolean',
        'is_public': 'boolean', 'plan_document_url': 'string',
    }

    COLUMN_ENUMS = {
        'legal_structure': ['sole_proprietorship', 'partnership', 'llc', 'corporation',
                            'nonprofit', 'cooperative', 'other'],
        'status': STAGE_CHOICES,
        'geographic_scope': ['local', 'regional', 'national', 'international', 'online_only'],
        'primary_product_type': ['product', 'service', 'both'],
        'budget_range': ['under_1k', '1k_10k', '10k_50k', '50k_100k', '100k_500k', '500k_plus'],
    }

    # Tracked fields for completeness calculation
    TRACKED_FIELDS = [
        'name', 'tagline', 'description', 'founding_date', 'legal_structure', 'status',
        'sub_sector',
        'city', 'state', 'country', 'geographic_scope',
        'target_demographics', 'target_age_min', 'target_age_max', 'unique_value_proposition',
        'startup_costs', 'monthly_operating_expenses', 'monthly_revenue_projection',
        'break_even_point_months', 'funding_needed', 'budget_range',
        'main_competitors', 'competitive_advantage',
        'marketing_channels', 'brand_keywords',
        'num_employees', 'hours_of_operation',
        'mission_statement', 'goal_year1', 'goal_year3', 'goal_year5',
    ]

    # Sector_id is tracked separately (it's a ReferenceField)
    SECTOR_TRACKED = True  # means sector is part of completeness

    def calculate_completeness(self):
        filled = sum(1 for f in self.TRACKED_FIELDS if getattr(self, f) not in (None, '', 0))
        # Count sector separately
        total = len(self.TRACKED_FIELDS) + 1  # +1 for sector
        if self.sector:
            filled += 1
        score = round((filled / total) * 100, 2)
        self.data_completeness_score = score
        return score

    @property
    def projected_5yr_revenue(self):
        if self.revenue_projection_year5:
            return float(self.revenue_projection_year5)
        if self.monthly_revenue_projection:
            return float(self.monthly_revenue_projection) * 60
        # Sum from products
        from app.models.product import Product
        total = sum(
            float(p.price_to_charge or 0) * (p.estimated_monthly_sales or 0)
            for p in Product.objects(business=self, is_active=True)
        ) * 60
        return total if total > 0 else None

    def __repr__(self):
        return f'<Business {self.name}>'
