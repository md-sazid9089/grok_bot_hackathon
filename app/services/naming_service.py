"""
naming_service.py — Generate business name suggestions using AI.

Caching strategy: Names are grouped by generation_batch. A new batch is only
generated when the user explicitly clicks "Generate More Names".
"""
import json
import logging
import re

from app.models.branding import BusinessName
from app.models.business import Business
from app.services.ai_client import call_claude

log = logging.getLogger(__name__)

# Key aliases small/local models use instead of "name" / "rationale"
_NAME_KEYS = ('name', 'business_name', 'title', 'brand_name', 'suggestion', 'company_name', 'businessname')
_RATIONALE_KEYS = ('rationale', 'reason', 'explanation', 'description', 'why', 'meaning', 'details', 'reasoning')


def get_current_names(business: Business) -> list[BusinessName]:
    return list(
        BusinessName.objects(business=business)
        .order_by('-is_favorite', '-generation_batch', 'id')
    )


def get_latest_batch(business: Business) -> int:
    last = BusinessName.objects(business=business).order_by('-generation_batch').first()
    return last.generation_batch if last else 0


# ── Parsing helpers ────────────────────────────────────────────────────────────

def _pick(d: dict, keys: tuple) -> str:
    for k in keys:
        v = d.get(k) or d.get(k.replace('_', ''))
        if v and isinstance(v, str):
            return v.strip()
    return ''


def _parse_json_result(result) -> list[tuple[str, str]]:
    """
    Accept any JSON shape the AI returns and return [(name, rationale), …].
    Handles:
      - bare array:    [{"name":…,"rationale":…}, …]
      - wrapped array: {"names":[…]} / {"suggestions":[…]}
      - array-of-arrays: [["Name","rationale"], …]
      - dict-of-dicts: {"business1":{"name":…}, …}
    """
    items: list = []

    if isinstance(result, list):
        items = result
    elif isinstance(result, dict):
        # Check for a list value first
        for v in result.values():
            if isinstance(v, list):
                items = v
                break
        if not items:
            # dict-of-dicts: {"1": {"name":…}, …}
            items = [v for v in result.values() if isinstance(v, dict)]

    pairs: list[tuple[str, str]] = []
    for item in items:
        if isinstance(item, dict):
            name = _pick(item, _NAME_KEYS)
            rat = _pick(item, _RATIONALE_KEYS)
            if name:
                pairs.append((name, rat))
        elif isinstance(item, (list, tuple)) and len(item) >= 1:
            # [["Name", "rationale"], …]
            name = str(item[0]).strip()
            rat = str(item[1]).strip() if len(item) >= 2 else ''
            if name:
                pairs.append((name, rat))
        elif isinstance(item, str):
            name = item.strip()
            if name:
                pairs.append((name, ''))
    return pairs


def _parse_plain_text(raw: str) -> list[tuple[str, str]]:
    """
    Fallback: extract names from plain text when JSON parsing fails completely.
    Handles:
      - "1. Name — rationale"
      - "- Name: rationale"
      - "Name (rationale)"
    """
    pairs: list[tuple[str, str]] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        # Strip leading list markers
        line = re.sub(r'^[\d]+[.)]\s*', '', line)
        line = re.sub(r'^[-*•]\s*', '', line)
        # Try separators
        for sep in (' — ', ' - ', ': ', ' | '):
            if sep in line:
                parts = line.split(sep, 1)
                name = parts[0].strip().strip('"\'')
                rat = parts[1].strip()
                if name and len(name) < 80:
                    pairs.append((name, rat))
                break
        else:
            # No separator — treat whole line as name
            name = line.strip('"\'')
            if name and len(name) < 80:
                pairs.append((name, ''))
    return pairs


def _extract_pairs_from_raw(raw: str) -> list[tuple[str, str]]:
    """Try JSON first, fall back to plain text extraction."""
    # Attempt JSON parse
    try:
        from app.services.ai_client import _extract_json_object
        result = _extract_json_object(raw)
        pairs = _parse_json_result(result)
        if pairs:
            return pairs
    except Exception:
        pass

    # Try wrapping in array if it looks like multiple JSON objects
    try:
        wrapped = '[' + raw.strip().rstrip(',') + ']'
        result = json.loads(wrapped)
        pairs = _parse_json_result(result)
        if pairs:
            return pairs
    except Exception:
        pass

    # Plain-text fallback
    return _parse_plain_text(raw)


# ── Main generation function ───────────────────────────────────────────────────

def generate_names(business: Business) -> list[BusinessName]:
    """
    Generate a new batch of name suggestions via AI.
    Always creates a new batch. Returns saved BusinessName objects.
    Fails gracefully — returns [] if AI is unavailable rather than raising.
    """
    batch = get_latest_batch(business) + 1

    # Global dedup — exclude names already in DB for this business
    existing_lower = {n.name_text.lower() for n in get_current_names(business)}
    avoid_clause = (
        f'\nDo NOT reuse any of these names: {", ".join(list(existing_lower)[:20])}.'
        if existing_lower else ''
    )

    prompt = f"""You are a business naming expert. Generate 6 creative, unique business name suggestions.

Business info:
- Description: {business.description or 'Not provided'}
- Sector: {business.sector.name if business.sector else 'Unknown'}
- Target market: {business.target_demographics or 'Not provided'}
- Keywords: {business.brand_keywords or 'Not provided'}
- Tone: {business.brand_tone or 'Not provided'}
{avoid_clause}

Return ONLY a JSON array of 6 objects, each with "name" and "rationale" (max 15 words).
Format:
[
  {{"name": "Example Name", "rationale": "Short reason it fits."}},
  {{"name": "Another Name", "rationale": "Short reason it fits."}}
]"""

    # Use raw text so we can handle partial/malformed JSON ourselves
    try:
        raw = call_claude(prompt, max_tokens=1400, expect_json=False)
    except Exception as exc:
        log.error('[naming] AI call failed: %s', exc)
        raise

    pairs = _extract_pairs_from_raw(raw)
    log.debug('[naming] extracted %d pairs from AI output', len(pairs))

    names = []
    for name_text, rationale in pairs[:8]:
        # Skip if already exists in DB (global dedup)
        if name_text.lower() in existing_lower:
            log.debug('[naming] skipping duplicate: %s', name_text)
            continue
        existing_lower.add(name_text.lower())  # prevent intra-batch dupes too
        try:
            n = BusinessName(
                business=business,
                name_text=name_text,
                rationale=rationale,
                generation_batch=batch,
                is_favorite=False,
            )
            n.save()
            names.append(n)
        except Exception as exc:
            log.error('[naming] failed to save "%s": %s', name_text, exc)

    return names


def toggle_favorite(name_id, user_business_ids) -> BusinessName | None:
    name = BusinessName.objects(id=name_id).first()
    if not name or str(name.business.id) not in user_business_ids:
        return None
    name.is_favorite = not name.is_favorite
    name.save()
    return name
