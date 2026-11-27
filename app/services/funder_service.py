"""
funder_service.py — Funder portal service layer (MongoDB/MongoEngine).

Covers:
  - Discover business query (7 filters)
  - Watchlist toggle
  - Investment CRUD
  - Sector leaders ranking + caching
  - Funder profile save

Ranking is 100% in-Python math (no API calls).
One Claude call per sector_leaders cache miss — only for the 2-sentence narrative.
"""
from datetime import datetime, timezone, timedelta

from app.models.business import Business, BusinessSector
from app.models.networking import NetworkingProfile
from app.models.funder import FunderProfile, FunderInvestment, FunderWatchlist, SectorLeadersCache
from app.services.ai_client import call_claude

_CACHE_DAYS = 7


# ── HELPERS ───────────────────────────────────────────────────────────────────

def _user_funder_profile(user):
    """Return the FunderProfile for a User, or None."""
    return FunderProfile.objects(user=user).first()


# Attach as a property to User at runtime via monkey-patch in __init__.py or here.
# Instead, routes call _get_funder_profile() which accesses current_user.funder_profile.
# We expose it on the User model via a property defined in user.py's __init__.
# For now, routes call current_user.funder_profile which is a property.


# ── DISCOVER ──────────────────────────────────────────────────────────────────

def discover_businesses(
    current_user_id: str,
    sector_id: str | None = None,
    size: str | None = None,
    revenue_band: str | None = None,
    status: str | None = None,
    geographic_scope: str | None = None,
    seeking_funding: bool = False,
    search: str | None = None,
    page: int = 1,
    per_page: int = 12,
):
    """
    Return {items, total, pages, page}.
    Only returns businesses with is_visible networking profiles.
    Never returns the current user's own businesses.
    """
    # Collect visible business IDs from two sources:
    #   1. NetworkingProfile.is_visible=True  (explicit opt-in via networking module)
    #   2. Business.is_public=True            (set directly on the business record)
    # Owners must be verified in both cases.
    from app.models.user import User
    verified_user_ids = {u.id for u in User.objects(is_verified=True)}

    visible_biz_ids_set = set()

    # Source 1 — networking profiles
    for p in NetworkingProfile.objects(is_visible=True):
        if p.business and p.business.owner and p.business.owner.id in verified_user_ids:
            visible_biz_ids_set.add(p.business.id)

    # Source 2 — is_public flag on Business
    for b in Business.objects(is_public=True):
        if b.owner and b.owner.id in verified_user_ids:
            visible_biz_ids_set.add(b.id)

    visible_biz_ids = list(visible_biz_ids_set)

    # Build the Business query
    q = Business.objects(id__in=visible_biz_ids, owner__ne=current_user_id)

    if sector_id:
        sector = BusinessSector.objects(id=sector_id).first()
        if sector:
            q = q.filter(sector=sector)

    if status:
        q = q.filter(status=status)

    if geographic_scope:
        q = q.filter(geographic_scope=geographic_scope)

    if seeking_funding:
        q = q.filter(funding_needed__gt=0)

    if size:
        size_map = {
            'solo':   (1, 1),
            'small':  (2, 10),
            'medium': (11, 50),
            'large':  (51, 999999),
        }
        if size in size_map:
            lo, hi = size_map[size]
            q = q.filter(num_employees__gte=lo, num_employees__lte=hi)

    if revenue_band:
        band_map = {
            'r0':   (0, 50_000),
            'r50':  (50_001, 200_000),
            'r200': (200_001, 500_000),
            'r500': (500_001, 1_000_000),
            'r1m':  (1_000_001, 5_000_000),
            'r5m':  (5_000_001, 999_999_999),
        }
        if revenue_band in band_map:
            lo, hi = band_map[revenue_band]
            q = q.filter(annual_revenue_projection__gte=lo,
                         annual_revenue_projection__lte=hi)

    if search:
        term = search.strip()
        q = q.filter(
            __raw__={
                '$or': [
                    {'name': {'$regex': term, '$options': 'i'}},
                    {'tagline': {'$regex': term, '$options': 'i'}},
                    {'description': {'$regex': term, '$options': 'i'}},
                ]
            }
        )

    q = q.order_by('-boosted_until', '-data_completeness_score', '-id')

    total = q.count()
    pages = max(1, (total + per_page - 1) // per_page)
    items = list(q.skip((page - 1) * per_page).limit(per_page))

    return {'items': items, 'total': total, 'pages': pages, 'page': page}


def get_business_detail(business_id: str, current_user_id: str) -> Business | None:
    """
    Return a business visible to an investor — either because it has a visible
    NetworkingProfile OR because is_public=True — as long as it belongs to
    another user.
    """
    biz = Business.objects(id=business_id).first()
    if not biz or str(biz.owner.id) == current_user_id:
        return None
    has_profile = NetworkingProfile.objects(business=biz, is_visible=True).first()
    if has_profile or biz.is_public:
        return biz
    return None


# ── WATCHLIST ─────────────────────────────────────────────────────────────────

def get_watchlist_ids(funder_profile: FunderProfile) -> set[str]:
    rows = FunderWatchlist.objects(funder=funder_profile)
    return {str(r.business.id) for r in rows}


def toggle_watchlist(funder_profile: FunderProfile, business_id: str) -> bool:
    """Add if absent, remove if present. Returns True if now in watchlist."""
    from app.models.business import Business
    biz = Business.objects(id=business_id).first()
    if not biz:
        return False
    existing = FunderWatchlist.objects(funder=funder_profile, business=biz).first()
    if existing:
        existing.delete()
        return False
    FunderWatchlist(funder=funder_profile, business=biz).save()
    return True


def get_watchlist_businesses(funder_profile: FunderProfile) -> list[Business]:
    entries = FunderWatchlist.objects(funder=funder_profile)
    return [e.business for e in entries]


# ── INVESTMENTS ───────────────────────────────────────────────────────────────

def get_investments(funder_profile: FunderProfile,
                    status_filter: str | None = None,
                    type_filter: str | None = None,
                    sort: str = 'date') -> list[FunderInvestment]:
    q = FunderInvestment.objects(funder=funder_profile)
    if status_filter and status_filter != 'all':
        q = q.filter(status=status_filter)
    if type_filter and type_filter != 'all':
        q = q.filter(investment_type=type_filter)

    results = list(q)
    # Python-level sort (MongoDB doesn't have native NULLS LAST)
    if sort == 'amount':
        results.sort(key=lambda x: (x.investment_amount is None, -(x.investment_amount or 0)))
    else:
        results.sort(key=lambda x: (
            x.investment_date is None,
            -(x.investment_date.toordinal() if x.investment_date else 0),
        ))
    return results


def get_portfolio_summary(funder_profile: FunderProfile) -> dict:
    rows = list(FunderInvestment.objects(funder=funder_profile))
    total = sum(float(r.investment_amount or 0) for r in rows)
    by_status = {}
    for r in rows:
        by_status[r.status] = by_status.get(r.status, 0) + 1
    return {
        'total_invested': total,
        'count': len(rows),
        'active': by_status.get('active', 0),
        'exited': by_status.get('exited', 0),
        'written_off': by_status.get('written_off', 0),
        'pending': by_status.get('pending', 0),
    }


def add_investment(funder_profile: FunderProfile, business_id: str,
                   investment_type: str, investment_amount: float | None = None,
                   equity_percentage: float | None = None,
                   investment_date=None, notes: str | None = None) -> FunderInvestment:
    from app.models.business import Business
    biz = Business.objects(id=business_id).first()
    if not biz:
        raise ValueError(f'Business {business_id} not found')

    existing = FunderInvestment.objects(funder=funder_profile, business=biz).first()
    if existing:
        existing.investment_type = investment_type
        existing.investment_amount = investment_amount
        existing.equity_percentage = equity_percentage
        existing.investment_date = investment_date
        existing.notes = notes
        existing.status = 'active'
        existing.updated_at = datetime.now(timezone.utc)
        existing.save()
        return existing

    inv = FunderInvestment(
        funder=funder_profile,
        business=biz,
        investment_type=investment_type,
        investment_amount=investment_amount,
        equity_percentage=equity_percentage,
        investment_date=investment_date,
        notes=notes,
        status='active',
    )
    inv.save()
    return inv


def update_investment_status(inv_id: str, funder_profile: FunderProfile,
                              new_status: str) -> FunderInvestment | None:
    inv = FunderInvestment.objects(id=inv_id, funder=funder_profile).first()
    if not inv:
        return None
    valid = {'active', 'exited', 'written_off', 'pending'}
    if new_status in valid:
        inv.status = new_status
        inv.updated_at = datetime.now(timezone.utc)
        inv.save()
    return inv


# ── SECTOR LEADERS ────────────────────────────────────────────────────────────

def _normalize_area(area: str | None) -> str:
    if not area:
        return ''
    return area.strip().lower()


def _get_cache(sector_id: str | None, area_normalized: str) -> SectorLeadersCache | None:
    if sector_id:
        sector = BusinessSector.objects(id=sector_id).first()
        if not sector:
            return None
        return SectorLeadersCache.objects(sector=sector, area_normalized=area_normalized).order_by('-cached_at').first()
    return SectorLeadersCache.objects(sector=None, area_normalized=area_normalized).order_by('-cached_at').first()


def _cache_valid(cache: SectorLeadersCache | None) -> bool:
    if not cache:
        return False
    now = datetime.now(timezone.utc)
    refresh = cache.refresh_after
    if refresh.tzinfo is None:
        refresh = refresh.replace(tzinfo=timezone.utc)
    return refresh > now


def _score_businesses(businesses: list[Business]) -> list[dict]:
    if not businesses:
        return []

    revenues = []
    for b in businesses:
        rev = (
            float(b.revenue_projection_year5 or 0) or
            float(b.annual_revenue_projection or 0) or
            (float(b.monthly_revenue_projection or 0) * 12)
        )
        revenues.append(rev)

    max_rev = max(revenues) if revenues else 1
    if max_rev == 0:
        max_rev = 1

    stage_map = {
        'idea': 10, 'pre_launch': 25, 'launched': 60,
        'growing': 100, 'paused': 30, 'closed': 0,
    }

    scored = []
    from app.models.product import Product
    for b, rev in zip(businesses, revenues):
        revenue_score = min((rev / max_rev) * 100, 100)
        completeness_score = float(b.data_completeness_score or 0)
        product_count = Product.objects(business=b, is_active=True).count()
        product_score = min((product_count / 10.0) * 100, 100)

        fn = float(b.funding_needed or 0)
        fr = float(b.funding_received or 0)
        if fn > 0 and fr > 0:
            funding_score = min((fr / fn) * 100, 100)
        elif fr > 0:
            funding_score = 100.0
        else:
            funding_score = 50.0

        stage_score = float(stage_map.get(b.status or 'idea', 10))

        composite = (
            revenue_score    * 0.35 +
            completeness_score * 0.20 +
            product_score    * 0.15 +
            funding_score    * 0.15 +
            stage_score      * 0.15
        )

        scored.append({
            'business_id': str(b.id),
            'business': b,
            'revenue_score': round(revenue_score, 1),
            'completeness_score': round(completeness_score, 1),
            'product_score': round(product_score, 1),
            'funding_score': round(funding_score, 1),
            'stage_score': round(stage_score, 1),
            'composite_score': round(composite, 1),
        })

    scored.sort(key=lambda x: x['composite_score'], reverse=True)
    return scored[:10]


def get_sector_leaders(sector_id: str | None, area_query: str | None,
                       force_refresh: bool = False) -> dict:
    area_norm = _normalize_area(area_query)
    cache = _get_cache(sector_id, area_norm)

    if not force_refresh and _cache_valid(cache):
        ranked = cache.ranked_businesses or []
        biz_ids = [r['business_id'] for r in ranked]
        biz_map = {str(b.id): b for b in Business.objects(id__in=biz_ids)}
        for r in ranked:
            r['business'] = biz_map.get(r['business_id'])
        return {
            'scored': [r for r in ranked if r.get('business')],
            'sector_summary': cache.sector_summary,
            'cached_at': cache.cached_at,
            'from_cache': True,
        }

    # Build query for visible businesses
    from app.models.user import User
    verified_user_ids = {u.id for u in User.objects(is_verified=True)}
    
    visible_biz_ids_set = set()
    for p in NetworkingProfile.objects(is_visible=True):
        if p.business and p.business.owner and p.business.owner.id in verified_user_ids:
            visible_biz_ids_set.add(p.business.id)
            
    for b in Business.objects(is_public=True):
        if b.owner and b.owner.id in verified_user_ids:
            visible_biz_ids_set.add(b.id)
            
    q = Business.objects(id__in=list(visible_biz_ids_set))

    if sector_id:
        sector = BusinessSector.objects(id=sector_id).first()
        if sector:
            q = q.filter(sector=sector)

    if area_norm:
        q = q.filter(
            __raw__={
                '$or': [
                    {'city': {'$regex': area_norm, '$options': 'i'}},
                    {'state': {'$regex': area_norm, '$options': 'i'}},
                    {'country': {'$regex': area_norm, '$options': 'i'}},
                ]
            }
        )

    businesses = list(q)
    scored = _score_businesses(businesses)

    # Attempt Claude narrative
    sector_summary = None
    if scored:
        sector_name = 'all sectors'
        sector_obj = None
        if sector_id:
            sector_obj = BusinessSector.objects(id=sector_id).first()
            sector_name = sector_obj.name if sector_obj else 'this sector'

        top3 = scored[:3]
        top3_text = '\n'.join(
            f"  {i+1}. {r['business'].name} — composite score {r['composite_score']}, "
            f"stage: {r['business'].status}, "
            f"revenue score: {r['revenue_score']}, completeness: {r['completeness_score']}"
            for i, r in enumerate(top3)
        )
        try:
            result = call_claude(
                f"""You are a concise market analyst. Write exactly 2 sentences summarising the competitive
landscape for {sector_name}{' in ' + area_query if area_query else ''}.
Top businesses by composite score:
{top3_text}
Return ONLY a JSON object: {{"sector_summary": "..."}}""",
                max_tokens=200,
                expect_json=True,
            )
            if isinstance(result, dict):
                sector_summary = result.get('sector_summary')
        except Exception:
            pass

    now = datetime.now(timezone.utc)
    storable = [{k: v for k, v in r.items() if k != 'business'} for r in scored]

    if cache:
        cache.delete()

    sector_ref = BusinessSector.objects(id=sector_id).first() if sector_id else None
    new_cache = SectorLeadersCache(
        sector=sector_ref,
        area_query=area_query or '',
        area_normalized=area_norm,
        ranked_businesses=storable,
        scoring_criteria={
            'revenue': 0.35, 'completeness': 0.20,
            'products': 0.15, 'funding': 0.15, 'stage': 0.15,
        },
        sector_summary=sector_summary,
        cached_at=now,
        refresh_after=now + timedelta(days=_CACHE_DAYS),
    )
    new_cache.save()

    return {
        'scored': scored,
        'sector_summary': sector_summary,
        'cached_at': now,
        'from_cache': False,
    }


def get_all_sector_leaders(area_query: str | None = None) -> list[dict]:
    sectors = list(BusinessSector.objects().order_by('name'))
    results = []
    for sector in sectors:
        data = get_sector_leaders(str(sector.id), area_query, force_refresh=False)
        if data['scored']:
            results.append({
                'sector': sector,
                'top3': data['scored'][:3],
                'sector_summary': data['sector_summary'],
                'cached_at': data['cached_at'],
            })
    return results


# ── FUNDER PROFILE ────────────────────────────────────────────────────────────

def save_funder_profile(funder_profile: FunderProfile,
                        organization_name: str | None,
                        funder_type: str,
                        description: str | None,
                        sectors_of_interest: list[str],
                        min_investment: float | None,
                        max_investment: float | None,
                        investment_types_offered: list[str],
                        location_city: str | None,
                        location_state: str | None,
                        location_country: str | None,
                        website_url: str | None,
                        contact_email: str | None,
                        is_public: bool) -> FunderProfile:
    valid_types = {'angel', 'vc', 'accelerator', 'bank', 'grant_org', 'other'}
    funder_profile.organization_name = organization_name or None
    funder_profile.funder_type = funder_type if funder_type in valid_types else 'other'
    funder_profile.description = description or None
    funder_profile.sectors_of_interest = sectors_of_interest or []
    funder_profile.min_investment = min_investment
    funder_profile.max_investment = max_investment
    funder_profile.investment_types_offered = investment_types_offered or []
    funder_profile.location_city = location_city or None
    funder_profile.location_state = location_state or None
    funder_profile.location_country = location_country or None
    funder_profile.website_url = website_url or None
    funder_profile.contact_email = contact_email or None
    funder_profile.is_public = is_public
    funder_profile.updated_at = datetime.now(timezone.utc)
    funder_profile.save()
    return funder_profile
