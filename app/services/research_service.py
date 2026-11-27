"""
research_service.py — Marketing Tactics, Market Saturation, Product Suggestions,
                       and Networking Profile management.

Cache windows:
  - Marketing tactics:   indefinite per batch; cap 25 total; ai_exhausted flag stops new
  - Market saturation:   30-day per (business, location_query)
  - Product suggestions: generate up to 3 active per product; regenerate when dismissed
  - Networking profile:  user-controlled (is_visible toggle)
"""
from datetime import datetime, timezone, timedelta

from app.models.business import Business
from app.models.research import MarketingTactic, MarketSaturation
from app.models.product import Product, ProductSuggestion
from app.models.networking import NetworkingProfile
from app.services.ai_client import call_claude


_SATURATION_CACHE_DAYS = 30
_MAX_MARKETING_TACTICS = 25
_MAX_ACTIVE_SUGGESTIONS = 3


# ── MARKETING TACTICS ─────────────────────────────────────────────────────────

def get_marketing_tactics(business: Business) -> list[MarketingTactic]:
    return list(
        MarketingTactic.objects(business=business)
        .order_by('display_index', 'id')
    )


def is_ai_exhausted(business: Business) -> bool:
    """True if the ai_exhausted flag is set on any tactic for this business."""
    return MarketingTactic.objects(business=business, ai_exhausted=True).first() is not None


def generate_marketing_tactics(business: Business) -> list[MarketingTactic]:
    """
    Generate a new batch of marketing tactics via Claude.
    - Hard cap: 25 total tactics per business.
    - If Claude signals no new tactics, sets ai_exhausted=True on a sentinel row.
    - Skips generation if ai_exhausted already set.
    - Each tactic gets an impactfulness_rating (1-5) and cost_rating (1-5).
    """
    existing = get_marketing_tactics(business)

    # Check exhaustion flag
    if any(t.ai_exhausted for t in existing):
        return existing

    total = len(existing)
    if total >= _MAX_MARKETING_TACTICS:
        return existing

    batch_size = min(6, _MAX_MARKETING_TACTICS - total)
    existing_names = [t.tactic_name for t in existing]

    prompt = f"""You are a marketing strategist for a small business. Generate {batch_size} NEW and DISTINCT marketing tactics.

Business profile:
- Name: {business.name}
- Description: {business.description or 'Not provided'}
- Sector: {business.sector.name if business.sector else 'Unknown'}
- Sub-sector: {business.sub_sector or 'Not specified'}
- Location: {f"{business.city}, {business.state}" if business.city else 'Not specified'}
- Geographic scope: {business.geographic_scope or 'Not specified'}
- Target demographics: {business.target_demographics or 'Not specified'}
- Marketing channels already mentioned: {business.marketing_channels or 'Not specified'}
- Unique value proposition: {business.unique_value_proposition or 'Not specified'}
- Budget range: {business.budget_range or 'Not specified'}
- Stage: {business.status or 'idea'}

Already suggested tactics (DO NOT repeat these):
{chr(10).join(f'- {n}' for n in existing_names) if existing_names else '(none yet)'}

For each tactic provide:
- "tactic_name": short name (3-7 words)
- "description": 2-3 sentences explaining the tactic and WHY it fits this business specifically
- "impactfulness_rating": integer 1-5 (5 = very high business impact)
- "cost_rating": integer 1-5 (1 = free/almost free, 5 = expensive)
- "ai_exhausted": false

If you genuinely cannot suggest any new distinct tactics beyond what already exists, return a single-item
array with {{"tactic_name": "No more tactics", "description": "", "impactfulness_rating": 1, "cost_rating": 1, "ai_exhausted": true}}.

Return ONLY a JSON array of {batch_size} objects."""

    result = call_claude(prompt, max_tokens=1200, expect_json=True)

    if isinstance(result, list):
        max_idx = max((t.display_index or 0 for t in existing), default=0)
        for item in result[:batch_size]:
            if not isinstance(item, dict):
                continue
            name = str(item.get('tactic_name', '')).strip()
            if not name:
                continue
            exhausted = bool(item.get('ai_exhausted', False))
            if exhausted:
                if existing:
                    existing[0].ai_exhausted = True
                    existing[0].save()
                else:
                    sentinel = MarketingTactic(
                        business=business,
                        tactic_name='__exhausted__',
                        description='',
                        display_index=0,
                        ai_exhausted=True,
                    )
                    sentinel.save()
                break

            try:
                impact = max(1, min(5, int(item.get('impactfulness_rating', 3))))
            except (TypeError, ValueError):
                impact = 3
            try:
                cost = max(1, min(5, int(item.get('cost_rating', 3))))
            except (TypeError, ValueError):
                cost = 3

            max_idx += 1
            t = MarketingTactic(
                business=business,
                tactic_name=name,
                description=str(item.get('description', '')).strip() or None,
                impactfulness_rating=impact,
                cost_rating=cost,
                display_index=max_idx,
                ai_exhausted=False,
            )
            t.save()

    return get_marketing_tactics(business)


# ── MARKET SATURATION ─────────────────────────────────────────────────────────

def get_latest_saturation(business: Business) -> MarketSaturation | None:
    return (
        MarketSaturation.objects(business=business)
        .order_by('-cached_at')
        .first()
    )


def saturation_cache_valid(record: MarketSaturation) -> bool:
    if not record:
        return False
    now = datetime.now(timezone.utc)
    return record.refresh_after.replace(tzinfo=timezone.utc) > now


def generate_market_saturation(business: Business, location_query: str | None = None) -> MarketSaturation:
    """
    Generate a market saturation analysis for the business's location via Claude.
    (Google Places integration point: competitor_data is currently AI-estimated.)
    Results are cached for 30 days per location query.
    """
    if not location_query:
        parts = [p for p in [business.city, business.state, business.country] if p]
        location_query = ', '.join(parts) if parts else 'unspecified location'

    # Check cache
    existing = (
        MarketSaturation.objects(business=business, location_query=location_query)
        .order_by('-cached_at')
        .first()
    )
    if saturation_cache_valid(existing):
        return existing

    sector_name = business.sector.name if business.sector else 'general business'

    prompt = f"""You are a market research analyst. Estimate market saturation for a {sector_name} business
in the following location: {location_query}.

Business details:
- Name: {business.name}
- Sector: {sector_name}
- Sub-sector: {business.sub_sector or 'Not specified'}
- Description: {business.description or 'Not provided'}
- Geographic scope: {business.geographic_scope or 'local'}

Provide a saturation analysis including:
1. An estimated competitor count in that area (integer, realistic estimate)
2. A saturation_score 0-100 (100 = completely saturated, 0 = no competition)
3. A narrative paragraph (3-5 sentences) explaining the competitive landscape and opportunity
4. A list of up to 5 likely competitor types (not brand names) as competitor_data

Return ONLY this JSON:
{{
  "saturation_score": 62,
  "competitor_count": 14,
  "narrative": "...",
  "competitor_data": [
    {{"type": "Independent local bakery", "estimated_count": 6, "threat_level": "high"}},
    {{"type": "Franchise chain (e.g. Panera)", "estimated_count": 3, "threat_level": "medium"}}
  ]
}}"""

    result = call_claude(prompt, max_tokens=800, expect_json=True)

    now = datetime.now(timezone.utc)
    refresh_after = now + timedelta(days=_SATURATION_CACHE_DAYS)

    def _safe_score(val):
        try:
            return round(min(100, max(0, float(val))), 2)
        except (TypeError, ValueError):
            return None

    record = MarketSaturation(
        business=business,
        location_query=location_query,
        location_normalized=location_query.strip().title(),
        sector=business.sector,
        saturation_score=_safe_score(result.get('saturation_score')),
        narrative=str(result.get('narrative', '')).strip() or None,
        competitor_count=int(result.get('competitor_count', 0)) if result.get('competitor_count') else None,
        competitor_data=result.get('competitor_data'),
        cached_at=now,
        refresh_after=refresh_after,
    )
    record.save()
    return record


# ── PRODUCT SUGGESTIONS ───────────────────────────────────────────────────────

def get_products(business: Business) -> list[Product]:
    return list(Product.objects(business=business).order_by('created_at'))


def create_product(business: Business, name: str, product_type: str,
                   category: str | None = None, description: str | None = None,
                   cost_to_produce: float | None = None, price_to_charge: float | None = None,
                   estimated_monthly_sales: int | None = None) -> Product:
    p = Product(
        business=business,
        name=name.strip(),
        type=product_type,
        category=category,
        description=description,
        cost_to_produce=cost_to_produce,
        price_to_charge=price_to_charge,
        estimated_monthly_sales=estimated_monthly_sales,
        is_active=True,
    )
    p.save()
    return p


def update_product(product: Product, **kwargs) -> Product:
    allowed = {'name', 'type', 'category', 'description', 'cost_to_produce',
               'price_to_charge', 'estimated_monthly_sales', 'is_active'}
    for key, val in kwargs.items():
        if key in allowed:
            setattr(product, key, val)
    product.save()
    return product


def delete_product(product: Product):
    ProductSuggestion.objects(product=product).delete()
    product.delete()


def ensure_product_suggestions(product: Product, business: Business) -> list[ProductSuggestion]:
    """
    Ensure the product has up to _MAX_ACTIVE_SUGGESTIONS active suggestions.
    Generates new ones from Claude if there are empty slots.
    """
    active = product.active_suggestions
    slots_needed = _MAX_ACTIVE_SUGGESTIONS - len(active)
    if slots_needed <= 0:
        return active

    prompt = f"""You are a product development consultant. Generate {slots_needed} specific improvement suggestion(s)
for the following product/service.

Business: {business.name}
Sector: {business.sector.name if business.sector else 'Unknown'}
Description: {business.description or 'Not provided'}

Product/Service:
- Name: {product.name}
- Type: {product.type}
- Category: {product.category or 'Not specified'}
- Description: {product.description or 'Not provided'}
- Price: {'$' + str(product.price_to_charge) if product.price_to_charge else 'Not set'}
- Cost to produce: {'$' + str(product.cost_to_produce) if product.cost_to_produce else 'Not set'}
- Estimated monthly sales: {product.estimated_monthly_sales or 'Not set'}

Already active suggestions to avoid repeating:
{chr(10).join(f'- {s.suggestion_text[:80]}' for s in active) if active else '(none)'}

For each suggestion, write 2-3 sentences of actionable advice specific to this product.
Focus on: pricing optimisation, features to add, packaging/presentation, upsell opportunities,
or reaching a wider audience.

Return ONLY a JSON array of {slots_needed} strings (each string is one suggestion)."""

    try:
        result = call_claude(prompt, max_tokens=600, expect_json=True)
    except Exception:
        return active

    if isinstance(result, list):
        for text in result[:slots_needed]:
            if not isinstance(text, str) or not text.strip():
                continue
            s = ProductSuggestion(
                product=product,
                suggestion_text=text.strip(),
                is_dismissed=False,
            )
            s.save()

    return product.active_suggestions


def dismiss_suggestion(suggestion_id: str, product_id: str) -> ProductSuggestion | None:
    """Dismiss a suggestion and auto-refill the slot."""
    s = ProductSuggestion.objects(id=suggestion_id, product=product_id).first()
    if not s:
        return None
    s.is_dismissed = True
    s.dismissed_at = datetime.now(timezone.utc)
    s.save()

    # Refill the slot
    product = Product.objects(id=product_id).first()
    if product:
        biz = product.business
        if biz:
            ensure_product_suggestions(product, biz)
    return s


# ── NETWORKING PROFILE ────────────────────────────────────────────────────────

def get_or_create_networking_profile(business: Business) -> NetworkingProfile:
    profile = NetworkingProfile.objects(business=business).first()
    if not profile:
        profile = NetworkingProfile(
            business=business,
            display_name=business.name,
            display_description=business.description,
            is_visible=False,
        )
        profile.save()
    return profile


def save_networking_profile(business: Business, display_name: str, display_description: str,
                             display_sector: bool, display_location: bool,
                             display_website: bool, is_visible: bool) -> NetworkingProfile:
    profile = get_or_create_networking_profile(business)
    profile.display_name = display_name.strip() if display_name else business.name
    profile.display_description = display_description.strip() if display_description else None
    profile.display_sector = display_sector
    profile.display_location = display_location
    profile.display_website = display_website
    profile.is_visible = is_visible
    profile.save()
    return profile


def get_visible_businesses(sector_id: str | None = None) -> list[dict]:
    """
    Return a list of public business cards for the networking directory.
    Only includes businesses with is_visible=True networking profiles.
    Respects display_* privacy flags.
    """
    from app.models.networking import NetworkingProfile
    from app.models.business import Business

    profiles = list(NetworkingProfile.objects(is_visible=True))
    if not profiles:
        return []

    business_ids = [p.business.id for p in profiles if p.business]
    profile_by_biz_id = {str(p.business.id): p for p in profiles if p.business}

    biz_query = Business.objects(id__in=business_ids)
    if sector_id:
        biz_query = biz_query.filter(sector=sector_id)

    biz_list = sorted(
        list(biz_query),
        key=lambda b: float(b.data_completeness_score or 0),
        reverse=True,
    )

    cards = []
    for biz in biz_list:
        profile = profile_by_biz_id.get(str(biz.id))
        if not profile:
            continue
        sector = biz.sector  # ReferenceField auto-dereferences
        card = {
            'id': str(biz.id),
            'display_name': profile.display_name or biz.name,
            'description': profile.display_description or '',
            'sector': sector.name if (profile.display_sector and sector) else None,
            'city': biz.city if profile.display_location else None,
            'state': biz.state if profile.display_location else None,
            'website_url': biz.website_url if profile.display_website else None,
            'status': biz.status,
            'completeness': float(biz.data_completeness_score or 0),
        }
        cards.append(card)
    return cards
