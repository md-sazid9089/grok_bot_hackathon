"""
advertising_service.py — Generate advertising tactic suggestions using Claude.

Caching strategy: Tactics are grouped by generation_batch. Existing batch is
returned without re-calling Claude. New batch is generated only on explicit
user action ("Generate More Tactics").
"""
from app.models.branding import AdvertisingTactic
from app.models.business import Business
from app.services.ai_client import call_claude


def get_current_tactics(business: Business) -> list[AdvertisingTactic]:
    """Return all advertising tactics ordered by batch desc."""
    return list(
        AdvertisingTactic.objects(business=business)
        .order_by('-generation_batch', 'id')
    )


def get_latest_batch(business: Business) -> int:
    last = AdvertisingTactic.objects(business=business).order_by('-generation_batch').first()
    return last.generation_batch if last else 0


def generate_tactics(business: Business) -> list[AdvertisingTactic]:
    """
    Generate 6 advertising tactics via Claude.
    Always a new batch — caller decides when to call.
    Returns new AdvertisingTactic ORM objects.
    """
    batch = get_latest_batch(business) + 1

    existing_names = [t.tactic_name for t in get_current_tactics(business)]
    avoid_clause = f'\nAvoid repeating: {", ".join(existing_names[:15])}.' if existing_names else ''

    budget_label = {
        'under_1k': 'under $1,000/month',
        '1k_10k':   '$1,000–$10,000/month',
        '10k_50k':  '$10,000–$50,000/month',
        '50k_100k': '$50,000–$100,000/month',
        '100k_500k':'$100,000–$500,000/month',
        '500k_plus':'$500,000+/month',
    }.get(business.budget_range or '', 'unknown budget')

    prompt = f"""You are an expert marketing strategist.

Business: {business.name}
Description: {business.description or 'Not provided'}
Sector: {business.sector.name if business.sector else 'Unknown'}
Target market: {business.target_demographics or 'Not provided'}
Location: {f"{business.city}, {business.state}" if business.city else 'Not specified'}
Marketing budget: {budget_label}
Brand tone: {business.brand_tone or 'Not specified'}
Current marketing channels: {business.marketing_channels or 'Not specified'}
{avoid_clause}

Generate exactly 6 specific, actionable advertising tactics tailored to this business.
Each tactic should have:
- "tactic_name": short name (3-6 words)
- "description": 2-3 sentence explanation of how to execute it specifically for this business
- "estimated_cost_min": minimum monthly cost in USD (number, no $ sign)
- "estimated_cost_max": maximum monthly cost in USD (number, no $ sign)
- "expected_reach": brief description of expected reach/impact (e.g. "500-2,000 local impressions/month")

Return ONLY a JSON array of 6 objects."""

    result = call_claude(prompt, max_tokens=1500, expect_json=True)

    tactics = []
    if isinstance(result, list):
        for item in result[:6]:
            if not isinstance(item, dict):
                continue
            name = str(item.get('tactic_name', '')).strip()
            desc = str(item.get('description', '')).strip()
            if not name or not desc:
                continue
            try:
                cost_min = float(item.get('estimated_cost_min') or 0)
                cost_max = float(item.get('estimated_cost_max') or 0)
            except (ValueError, TypeError):
                cost_min = cost_max = None
            reach = str(item.get('expected_reach', '')).strip() or None
            t = AdvertisingTactic(
                business=business,
                tactic_name=name,
                description=desc,
                estimated_cost_min=cost_min,
                estimated_cost_max=cost_max,
                expected_reach=reach,
                generation_batch=batch,
            )
            t.save()
            tactics.append(t)
    return tactics
