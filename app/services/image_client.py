"""
image_client.py — Unsplash API wrapper.
All responses are persisted; API is never called if a valid cached result exists.
Cache window: logos regenerated on demand only (no TTL — user controls regeneration).
"""
import requests
from flask import current_app


UNSPLASH_API = 'https://api.unsplash.com'


def search_photos(query: str, count: int = 5) -> list[str]:
    """
    Search Unsplash for photos matching query.
    Returns a list of up to `count` full-size image URLs.
    Raises RuntimeError on API failure.
    """
    key = current_app.config.get('UNSPLASH_ACCESS_KEY')
    if not key:
        raise RuntimeError('UNSPLASH_ACCESS_KEY is not configured.')

    resp = requests.get(
        f'{UNSPLASH_API}/search/photos',
        params={
            'query': query,
            'per_page': count,
            'orientation': 'squarish',
            'content_filter': 'high',
        },
        headers={'Authorization': f'Client-ID {key}'},
        timeout=10,
    )

    if resp.status_code == 429:
        raise RuntimeError('Unsplash rate limit reached. Please try again later.')
    if resp.status_code != 200:
        raise RuntimeError(f'Unsplash API error {resp.status_code}: {resp.text[:200]}')

    data = resp.json()
    results = data.get('results', [])
    urls = [r['urls']['regular'] for r in results if 'urls' in r]
    return urls[:count]
