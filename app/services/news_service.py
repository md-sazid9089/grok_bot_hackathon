"""
news_service.py - sector-aware NewsAPI fetch + DB caching for business news.

Cache policy: 24 hours per business.

Bug-fixes (2026-04-12):
  - _sector_query: graceful None-guard; BusinessSector may not have a 'slug'
    field at all — fall back to name-based lookup, then to generic keywords.
  - _cache_valid: refresh_after may already be tz-aware (MongoDB stores UTC).
    Use a safe comparison that strips/adds tzinfo only when needed.
  - Added broader sector keyword coverage.
"""

from datetime import datetime, timezone, timedelta

import requests
from flask import current_app

from app.models.news import BusinessNews

_CACHE_HOURS   = 24
_NEWS_PAGE_SIZE = 12

_SECTOR_KEYWORDS = {
    # slug-based keys
    'retail':                                    'retail ecommerce consumer spending',
    'agriculture_food':                          'agriculture food supply farming food industry',
    'construction':                              'construction real estate development building permits',
    'healthcare':                                'healthcare health tech medical industry',
    'oil_gas':                                   'oil gas energy markets',
    'real_estate':                               'real estate housing commercial property',
    'insurance':                                 'insurance underwriting insurtech risk',
    'banking':                                   'banking fintech interest rates lending',
    'chemicals':                                 'chemical industry manufacturing materials',
    'automotive':                                'automotive ev transportation supply chain',
    'manufacturing':                             'manufacturing industrial production supply chain',
    'information':                               'technology software startups innovation',
    'professional_scientific_technical_services':'consulting professional services technology services',
    'hospitality':                               'hospitality hotel restaurant tourism industry',
    'education':                                 'education edtech online learning schools',
    'finance':                                   'finance investment capital markets',
    'transportation':                            'transportation logistics shipping freight',
    'media':                                     'media entertainment streaming advertising',
    'sports':                                    'sports fitness wellness industry',
    'legal':                                     'legal law firms compliance regulation',
    'non_profit':                                'non-profit social impact charity fundraising',
    'fashion':                                   'fashion apparel retail clothing trends',
    'beauty':                                    'beauty wellness cosmetics skincare',
    'food_beverage':                             'food beverage restaurant consumer trends',
    'other':                                     'small business entrepreneurship market trends',
    # name-normalised keys (lowercase, spaces → underscores)
    'retail_and_e-commerce':                     'retail ecommerce consumer spending',
    'agriculture_and_food':                      'agriculture food supply farming food industry',
    'health_and_wellness':                       'healthcare health tech wellness industry',
    'technology_and_software':                   'technology software startups innovation SaaS',
    'professional_services':                     'consulting professional services technology services',
    'arts_and_entertainment':                    'arts entertainment events media industry',
    'hospitality_and_tourism':                   'hospitality hotel restaurant tourism industry',
}


def _safe_utc(dt):
    """Return a UTC-aware datetime regardless of whether dt is naive or aware."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_published_at(raw: str | None):
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace('Z', '+00:00'))
    except ValueError:
        return None


def _sector_query(business) -> str:
    """Return a NewsAPI query string appropriate for the business sector."""
    if not business or not business.sector:
        return _SECTOR_KEYWORDS['other']

    sector = business.sector

    # 1. Try slug attribute (may not exist on all sector objects)
    slug = getattr(sector, 'slug', None)
    if slug and slug in _SECTOR_KEYWORDS:
        return _SECTOR_KEYWORDS[slug]

    # 2. Normalise the sector name to a slug-like key and look it up
    if getattr(sector, 'name', None):
        key = (
            sector.name.lower()
            .replace('&', 'and')
            .replace('/', '_')
            .replace('-', '_')
            .replace(' ', '_')
        )
        if key in _SECTOR_KEYWORDS:
            return _SECTOR_KEYWORDS[key]
        # Partial-match fallback: check if any keyword key is a prefix
        for kw_key, query in _SECTOR_KEYWORDS.items():
            if key.startswith(kw_key) or kw_key.startswith(key):
                return query
        # Last resort: use the sector name verbatim
        return f'{sector.name} business market trends'

    return _SECTOR_KEYWORDS['other']


def _cache_valid(rows: list) -> bool:
    if not rows:
        return False
    now = datetime.now(timezone.utc)
    for r in rows:
        if not r.refresh_after:
            return False
        if _safe_utc(r.refresh_after) <= now:
            return False
    return True


def get_cached_news(business) -> list:
    rows = list(BusinessNews.objects(business=business))

    def _sort_key(r):
        if r.published_at is None:
            return (1, 0)
        ts = _safe_utc(r.published_at).timestamp()
        return (0, -ts)

    rows.sort(key=_sort_key)
    return rows


def fetch_sector_news(business, page_size: int = _NEWS_PAGE_SIZE) -> list:
    api_key = current_app.config.get('NEWS_API_KEY')
    if not api_key:
        raise RuntimeError('NEWS_API_KEY is not configured.')

    q = _sector_query(business)
    params = {
        'q':        q,
        'language': 'en',
        'sortBy':   'publishedAt',
        'pageSize': page_size,
        'apiKey':   api_key,
    }
    resp = requests.get('https://newsapi.org/v2/everything', params=params, timeout=30)
    if resp.status_code == 429:
        raise RuntimeError('NewsAPI rate limit reached. Please try again later.')
    if resp.status_code == 426:
        raise RuntimeError('NewsAPI requires a paid plan for this request.')
    resp.raise_for_status()
    data = resp.json()
    if data.get('status') != 'ok':
        raise RuntimeError(f'NewsAPI error: {data.get("message", "Unknown error")}')
    return data.get('articles') or []


def get_business_news(business, force_refresh: bool = False) -> list:
    existing = get_cached_news(business)
    if not force_refresh and _cache_valid(existing):
        return existing

    articles = fetch_sector_news(business, page_size=_NEWS_PAGE_SIZE)
    now           = datetime.now(timezone.utc)
    refresh_after = now + timedelta(hours=_CACHE_HOURS)

    BusinessNews.objects(business=business).delete()

    created = []
    for a in articles:
        headline    = (a.get('title') or '').strip()
        article_url = (a.get('url') or '').strip()
        if not headline or not article_url:
            continue
        row = BusinessNews(
            business=business,
            sector=business.sector,
            headline=headline[:500],
            summary=(a.get('description') or '').strip() or None,
            source_name=((a.get('source') or {}).get('name') or None),
            article_url=article_url[:1000],
            published_at=_parse_published_at(a.get('publishedAt')),
            cached_at=now,
            refresh_after=refresh_after,
        )
        row.save()
        created.append(row)

    return created


def get_last_news_refresh(business):
    row = BusinessNews.objects(business=business).order_by('-cached_at').first()
    return row.cached_at if row else None
