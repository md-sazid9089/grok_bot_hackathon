"""
planning_service.py — SWOT, Risk Analysis, Action Items, and Investment Resources (MongoDB).
"""
from datetime import datetime, timezone, timedelta
from flask import current_app
from app.models.planning import SwotAnalysis, RiskAnalysis, InvestmentResource, ActionItem
from app.models.business import Business
from app.services.ai_client import call_claude


# ── SWOT ──────────────────────────────────────────────────────────────────────

def get_or_create_swot(business: Business) -> SwotAnalysis:
    swot = SwotAnalysis.objects(business=business).first()
    if not swot:
        swot = SwotAnalysis(
            business=business,
            strengths=[],
            weaknesses=[],
            opportunities=[],
            threats=[],
        )
        swot.save()
    return swot


def save_swot(business: Business, strengths: list, weaknesses: list,
              opportunities: list, threats: list) -> SwotAnalysis:
    swot = get_or_create_swot(business)
    swot.strengths = strengths
    swot.weaknesses = weaknesses
    swot.opportunities = opportunities
    swot.threats = threats
    swot.updated_at = datetime.now(timezone.utc)
    swot.save()
    return swot


def generate_swot_suggestions(business: Business) -> dict:
    swot = get_or_create_swot(business)

    prompt = f"""You are a business strategist performing a SWOT analysis.

Business profile:
- Name: {business.name}
- Description: {business.description or 'Not provided'}
- Sector: {business.sector.name if business.sector else 'Unknown'}
- Location: {f"{business.city}, {business.state}" if business.city else 'Not specified'}
- Target market: {business.target_demographics or 'Not specified'}
- Competitive advantage: {business.competitive_advantage or 'Not specified'}
- Funding: {f"${business.funding_needed:,.0f} needed" if business.funding_needed else 'Not specified'}
- Stage: {business.status or 'Unknown'}

Generate a SWOT analysis with 4 items per quadrant, specific to this business.

Return ONLY a JSON object:
{{
  "strengths": ["...", "...", "...", "..."],
  "weaknesses": ["...", "...", "...", "..."],
  "opportunities": ["...", "...", "...", "..."],
  "threats": ["...", "...", "...", "..."]
}}"""

    result = call_claude(prompt, max_tokens=800, expect_json=True)

    suggestions = {
        'strengths': result.get('strengths', []),
        'weaknesses': result.get('weaknesses', []),
        'opportunities': result.get('opportunities', []),
        'threats': result.get('threats', []),
    }

    swot.ai_suggestions_cache = suggestions
    swot.ai_suggestions_generated = True
    swot.ai_suggestions_at = datetime.now(timezone.utc)
    swot.save()
    return suggestions


# ── RISK ANALYSIS ─────────────────────────────────────────────────────────────

def get_latest_risk(business: Business) -> RiskAnalysis | None:
    return RiskAnalysis.objects(business=business).order_by('-created_at').first()


def generate_risk_analysis(business: Business) -> RiskAnalysis:
    prompt = f"""You are a business risk analyst. Score this business on 4 dimensions, 0-10 (10=highest risk).

Business: {business.name}
Sector: {business.sector.name if business.sector else 'Unknown'}
Stage: {business.status or 'idea'}
Monthly expenses: {f"${business.monthly_operating_expenses:,.0f}" if business.monthly_operating_expenses else 'Unknown'}
Monthly revenue: {f"${business.monthly_revenue_projection:,.0f}" if business.monthly_revenue_projection else 'Unknown'}
Competitors: {business.main_competitors or 'Not specified'}
Advantage: {business.competitive_advantage or 'Not specified'}

Return ONLY this JSON object:
{{"overall_score":5.5,"competition_score":6.0,"competitor_proximity_score":4.0,"feasibility_score":5.0,"roi_progress_score":7.0,"competition_detail":"one sentence","proximity_detail":"one sentence","feasibility_detail":"one sentence","roi_detail":"one sentence","full_report":"one sentence summary"}}"""

    result = call_claude(prompt, max_tokens=600, expect_json=True)

    # Unwrap if local model wraps in a list
    if isinstance(result, list):
        result = next((i for i in result if isinstance(i, dict)), {})
    if not isinstance(result, dict):
        result = {}

    def _score(val):
        try:
            return round(float(val), 2)
        except (TypeError, ValueError):
            return None

    snapshot = {
        'name': business.name,
        'sector': business.sector.name if business.sector else None,
        'status': business.status,
        'completeness': float(business.data_completeness_score or 0),
    }

    # Calculate overall from subscores if AI didn't provide it
    subscores = [
        _score(result.get('competition_score')),
        _score(result.get('competitor_proximity_score')),
        _score(result.get('feasibility_score')),
        _score(result.get('roi_progress_score')),
    ]
    filled = [s for s in subscores if s is not None]
    overall = _score(result.get('overall_score')) or (
        round(sum(filled) / len(filled), 2) if filled else None
    )

    risk = RiskAnalysis(
        business=business,
        overall_score=overall,
        competition_score=subscores[0],
        competitor_proximity_score=subscores[1],
        feasibility_score=subscores[2],
        roi_progress_score=subscores[3],
        competition_detail=result.get('competition_detail', ''),
        proximity_detail=result.get('proximity_detail', ''),
        feasibility_detail=result.get('feasibility_detail', ''),
        roi_detail=result.get('roi_detail', ''),
        full_report=result.get('full_report', ''),
        profile_snapshot=snapshot,
    )
    risk.save()

    business.profile_dirty = False
    business.updated_at = datetime.now(timezone.utc)
    business.save()
    return risk


# ── ACTION ITEMS ──────────────────────────────────────────────────────────────

def get_action_items(business: Business) -> dict:
    items = list(ActionItem.objects(business=business).order_by('is_completed', 'priority', 'id'))
    return {
        'pre_launch': [i for i in items if i.phase == 'pre_launch'],
        'growth': [i for i in items if i.phase == 'growth'],
    }


def generate_action_items(business: Business) -> list[ActionItem]:
    last = ActionItem.objects(business=business).order_by('-generation_batch').first()
    batch = (last.generation_batch + 1) if last else 1

    prompt = f"""You are a business advisor creating a prioritized action plan.

Business:
- Name: {business.name}
- Description: {business.description or 'Not provided'}
- Sector: {business.sector.name if business.sector else 'Unknown'}
- Stage: {business.status or 'idea'}
- Mission: {business.mission_statement or 'Not provided'}
- Year 1 goal: {business.goal_year1 or 'Not provided'}
- Funding needed: {f"${business.funding_needed:,.0f}" if business.funding_needed else 'Unknown'}

Generate exactly 6 pre-launch action items and 6 growth action items.
Each item has:
- "phase": "pre_launch" or "growth"
- "title": short action title (5-8 words)
- "description": 1-2 sentence explanation specific to this business
- "priority": 1–10 (1 = most urgent)

Return ONLY a JSON array of 12 objects."""

    result = call_claude(prompt, max_tokens=1200, expect_json=True)

    # Robust extraction of the list of items
    raw_items = []
    if isinstance(result, list):
        # Handle case where AI might wrap the list in another list (common with some local models)
        if len(result) == 1 and isinstance(result[0], list):
            raw_items = result[0]
        else:
            raw_items = result
    elif isinstance(result, dict):
        # Handle case where AI wraps the list in a dictionary (e.g. {"items": [...], "action_items": [...]})
        for key in ['items', 'action_items', 'tasks', 'roadmap', 'plan']:
            if isinstance(result.get(key), list):
                raw_items = result[key]
                break
        if not raw_items:
            # Maybe it returned a dictionary where one of the values is the list we want
            for val in result.values():
                if isinstance(val, list) and len(val) > 0:
                    raw_items = val
                    break

    items = []
    if raw_items:
        for item in raw_items[:20]:  # Allow a bit more than 12 just in case
            if not isinstance(item, dict):
                continue
            
            phase = str(item.get('phase', '')).strip().lower()
            if 'growth' in phase:
                phase = 'growth'
            else:
                phase = 'pre_launch'
            
            title = str(item.get('title', '')).strip()
            if not title:
                # Fallback to description if title is missing
                title = str(item.get('description', ''))[:50].strip()
            
            if not title:
                continue
                
            try:
                priority = int(item.get('priority', 5))
                priority = max(1, min(10, priority))
            except (TypeError, ValueError):
                priority = 5
            
            ai = ActionItem(
                business=business,
                phase=phase,
                title=title,
                description=str(item.get('description', '')).strip() or None,
                priority=priority,
                generation_batch=batch,
                is_completed=False,
            )
            ai.save()
            items.append(ai)
    else:
        current_app.logger.error(f"AI returned invalid format for action items: {type(result)}")

    business.profile_dirty = False
    business.updated_at = datetime.now(timezone.utc)
    business.save()
    return items


def toggle_action_item(item_id: str, business_id: str) -> ActionItem | None:
    item = ActionItem.objects(id=item_id, business=business_id).first()
    if not item:
        return None
    item.is_completed = not item.is_completed
    item.completed_at = datetime.now(timezone.utc) if item.is_completed else None
    item.save()
    return item


# ── INVESTMENT RESOURCES ──────────────────────────────────────────────────────

_CACHE_DAYS = 30


def get_investment_resources(business: Business) -> list[InvestmentResource]:
    if not business.sector:
        return []
    return list(InvestmentResource.objects(business=business, sector=business.sector)
                .order_by('resource_type', 'id'))


def is_cache_valid(business: Business) -> bool:
    resources = get_investment_resources(business)
    if not resources:
        return False
    now = datetime.now(timezone.utc)
    return all(
        (r.refresh_after.replace(tzinfo=timezone.utc) if r.refresh_after.tzinfo is None
         else r.refresh_after) > now
        for r in resources
    )


def generate_investment_resources(business: Business) -> list[InvestmentResource]:
    if not business.sector:
        raise ValueError('Business must have a sector set to generate investment resources.')

    # Delete stale records
    InvestmentResource.objects(business=business, sector=business.sector).delete()

    sector_name = business.sector.name if business.sector else 'General'
    now = datetime.now(timezone.utc)
    refresh_after = now + timedelta(days=_CACHE_DAYS)

    prompt = f"""You are a business funding expert. Return a JSON array of exactly 8 funding resources for a {sector_name} business.

Business context:
- Name: {business.name}
- Stage: {business.status or 'early stage'}
- Funding needed: {f"${business.funding_needed:,.0f}" if business.funding_needed else 'unspecified'}
- Location: {f"{business.city}, {business.state}, {business.country}" if business.city else 'USA'}

Rules:
- Output ONLY a raw JSON array. No wrapper object. No "resources" key. No prose.
- Each element has exactly these 6 keys: resource_name, resource_type, description, url, eligibility_notes, amount_range
- resource_type must be one of: grant loan accelerator vc angel crowdfunding other
- Keep description under 40 words. Keep eligibility_notes under 20 words.
- Use a real, working URL or an empty string.

Example of the required format:
[
  {{"resource_name": "SBA 7(a) Loan", "resource_type": "loan", "description": "General-purpose small business loans up to $5M through SBA-approved lenders.", "url": "https://www.sba.gov/funding-programs/loans/7a-loans", "eligibility_notes": "US-based for-profit business, good credit.", "amount_range": "Up to $5,000,000"}},
  ...7 more items...
]"""

    current_app.logger.warning(f"[INV_RESOURCES] Calling AI for business='{business.name}' sector='{sector_name}'")
    result = call_claude(prompt, max_tokens=3000, expect_json=True)
    current_app.logger.warning(f"[INV_RESOURCES] AI result type: {type(result).__name__}")
    current_app.logger.warning(f"[INV_RESOURCES] AI result (raw): {repr(result)[:500]}")

    # Robust extraction of the list of resources
    raw_resources = []
    if isinstance(result, list):
        current_app.logger.warning(f"[INV_RESOURCES] Result is a list with {len(result)} items")
        if len(result) == 1 and isinstance(result[0], list):
            raw_resources = result[0]
        else:
            raw_resources = result
    elif isinstance(result, dict):
        current_app.logger.warning(f"[INV_RESOURCES] Result is a dict with keys: {list(result.keys())}")
        # Look for common list-containing keys
        for key in ['resources', 'funding_resources', 'funding', 'items', 'grants',
                    'opportunities', 'data', 'results', 'resources_list',
                    'funding_opportunities', 'programs']:
            if isinstance(result.get(key), list):
                raw_resources = result[key]
                current_app.logger.warning(f"[INV_RESOURCES] Found list under key '{key}' with {len(raw_resources)} items")
                break
        if not raw_resources:
            # Fallback: find ANY list value in the dict
            for k, val in result.items():
                if isinstance(val, list) and len(val) > 0 and isinstance(val[0], dict):
                    raw_resources = val
                    current_app.logger.warning(f"[INV_RESOURCES] Fallback: found list under key '{k}' with {len(raw_resources)} items")
                    break
        if not raw_resources:
            # Last resort: the dict itself IS a single resource (weak local model behaviour)
            if result.get('resource_name') or result.get('name'):
                raw_resources = [result]
                current_app.logger.warning(f"[INV_RESOURCES] Dict is a single resource — wrapping in list")
            else:
                current_app.logger.error(f"[INV_RESOURCES] Could not find a list in dict. Keys: {list(result.keys())}")
    else:
        current_app.logger.error(f"[INV_RESOURCES] Unexpected result type: {type(result)}")

    current_app.logger.warning(f"[INV_RESOURCES] raw_resources count: {len(raw_resources)}")

    resources = []
    if raw_resources:
        for idx, item in enumerate(raw_resources):
            if not isinstance(item, dict):
                current_app.logger.warning(f"[INV_RESOURCES] Item {idx} is not a dict: {type(item)} — {repr(item)[:100]}")
                continue

            current_app.logger.warning(f"[INV_RESOURCES] Item {idx} keys: {list(item.keys())}")

            # Check multiple possible keys for the name
            name = None
            for name_key in ['resource_name', 'name', 'title', 'organization', 'program_name']:
                if item.get(name_key):
                    name = str(item.get(name_key)).strip()
                    break

            if not name:
                current_app.logger.warning(f"[INV_RESOURCES] Item {idx} has no name field. Keys: {list(item.keys())}")
                continue

            rtype = str(item.get('resource_type', 'other')).strip().lower()
            allowed_types = ('grant', 'loan', 'accelerator', 'vc', 'angel', 'crowdfunding', 'other')
            if rtype not in allowed_types:
                # Try fuzzy match
                found = False
                for t in allowed_types:
                    if t in rtype:
                        rtype = t
                        found = True
                        break
                if not found:
                    rtype = 'other'

            try:
                r = InvestmentResource(
                    business=business,
                    sector=business.sector,
                    resource_name=name[:255],
                    resource_type=rtype,
                    description=str(item.get('description', '')).strip() or None,
                    url=(str(item.get('url', '')).strip() or None)[:500] if item.get('url') else None,
                    eligibility_notes=str(item.get('eligibility_notes', '')).strip() or None,
                    amount_range=(str(item.get('amount_range', '')).strip() or None)[:255] if item.get('amount_range') else None,
                    cached_at=now,
                    refresh_after=refresh_after,
                )
                r.save()
                resources.append(r)
                current_app.logger.warning(f"[INV_RESOURCES] Saved resource {idx}: '{name}'")
            except Exception as e:
                current_app.logger.error(f"[INV_RESOURCES] SAVE FAILED for item {idx} '{name}': {type(e).__name__}: {e}")
                continue

            if len(resources) >= 10:
                break
    else:
        current_app.logger.error(f"[INV_RESOURCES] raw_resources is empty — nothing to save")

    current_app.logger.warning(f"[INV_RESOURCES] Done. Saved {len(resources)} resources.")
    return resources
