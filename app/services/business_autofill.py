"""
Stage-aware numeric autofill for business profiles.

This module fills only empty numeric fields after a minimum baseline is present.
It never overwrites user-provided values.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from flask import current_app

from app.models.business import Business, BusinessSector
from app.services.ai_client import call_claude


BUDGET_MIDPOINTS = {
    'under_1k': 750.0,
    '1k_10k': 5500.0,
    '10k_50k': 30000.0,
    '50k_100k': 75000.0,
    '100k_500k': 300000.0,
    '500k_plus': 750000.0,
}

STAGE_PROFILE = {
    'idea': {
        'rev_to_opex': 0.25,
        'growth_y3': 1.6,
        'growth_y5': 2.5,
        'break_even_months': 24,
        'default_employees': 1,
        'marketing_pct': 0.06,
        'runway_months': 9,
    },
    'pre_launch': {
        'rev_to_opex': 0.6,
        'growth_y3': 2.0,
        'growth_y5': 3.0,
        'break_even_months': 18,
        'default_employees': 2,
        'marketing_pct': 0.08,
        'runway_months': 7,
    },
    'launched': {
        'rev_to_opex': 1.2,
        'growth_y3': 2.3,
        'growth_y5': 3.6,
        'break_even_months': 12,
        'default_employees': 4,
        'marketing_pct': 0.10,
        'runway_months': 5,
    },
    'growing': {
        'rev_to_opex': 1.8,
        'growth_y3': 2.8,
        'growth_y5': 4.2,
        'break_even_months': 9,
        'default_employees': 10,
        'marketing_pct': 0.12,
        'runway_months': 4,
    },
    'paused': {
        'rev_to_opex': 0.4,
        'growth_y3': 1.2,
        'growth_y5': 1.5,
        'break_even_months': 20,
        'default_employees': 2,
        'marketing_pct': 0.04,
        'runway_months': 8,
    },
}


def _to_float(value: Any) -> float | None:
    if value in (None, ''):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _is_empty(value: Any) -> bool:
    if value in (None, ''):
        return True
    num = _to_float(value)
    return num == 0 if num is not None else False


def _set_if_empty(obj: Any, field: str, value: Any, changed: dict[str, Any]) -> None:
    if _is_empty(getattr(obj, field, None)) and value not in (None, ''):
        setattr(obj, field, value)
        changed[field] = value


def _has_baseline(business: Any) -> bool:
    status = getattr(business, 'status', None)
    if status in (None, '', 'closed'):
        return False

    anchors = (
        getattr(business, 'startup_costs', None),
        getattr(business, 'monthly_operating_expenses', None),
        getattr(business, 'monthly_revenue_projection', None),
        getattr(business, 'funding_received', None),
        getattr(business, 'funding_needed', None),
        getattr(business, 'num_employees', None),
    )
    filled_numeric = sum(1 for v in anchors if not _is_empty(v))

    non_numeric_ready = all([
        bool(business.sector),
        bool(getattr(business, 'primary_product_type', None)),
    ])
    return filled_numeric >= 2 or non_numeric_ready


def can_autofill_business(business: Any) -> bool:
    """Public eligibility check for UI/actions."""
    return _has_baseline(business)


def apply_stage_numeric_autofill(business: Any) -> dict[str, Any]:
    """
    Fill missing numeric fields with stage-aware defaults when baseline is met.

    Returns:
      dict of field -> value that was auto-filled.
    """
    if not _has_baseline(business):
        return {}

    stage = getattr(business, 'status', 'idea') or 'idea'
    if stage == 'closed':
        return {}
    profile = STAGE_PROFILE.get(stage, STAGE_PROFILE['idea'])

    changed: dict[str, Any] = {}

    budget_mid = BUDGET_MIDPOINTS.get(getattr(business, 'budget_range', None))

    startup = _to_float(getattr(business, 'startup_costs', None))
    if startup is None and budget_mid:
        startup_guess = budget_mid * (0.55 if stage in ('idea', 'pre_launch') else 0.8)
        _set_if_empty(business, 'startup_costs', round(startup_guess, 2), changed)
        startup = _to_float(getattr(business, 'startup_costs', None))

    opex = _to_float(getattr(business, 'monthly_operating_expenses', None))
    if opex is None and startup:
        opex_guess = startup * (0.07 if stage in ('idea', 'pre_launch') else 0.09)
        _set_if_empty(business, 'monthly_operating_expenses', round(opex_guess, 2), changed)
        opex = _to_float(getattr(business, 'monthly_operating_expenses', None))

    annual = _to_float(getattr(business, 'annual_revenue_projection', None))
    monthly = _to_float(getattr(business, 'monthly_revenue_projection', None))

    if monthly is None and annual:
        _set_if_empty(business, 'monthly_revenue_projection', round(annual / 12.0, 2), changed)
        monthly = _to_float(getattr(business, 'monthly_revenue_projection', None))

    if monthly is None and opex:
        monthly_guess = opex * profile['rev_to_opex']
        _set_if_empty(business, 'monthly_revenue_projection', round(monthly_guess, 2), changed)
        monthly = _to_float(getattr(business, 'monthly_revenue_projection', None))

    if annual is None and monthly:
        _set_if_empty(business, 'annual_revenue_projection', round(monthly * 12.0, 2), changed)
        annual = _to_float(getattr(business, 'annual_revenue_projection', None))

    year1 = _to_float(getattr(business, 'revenue_projection_year1', None))
    if year1 is None and annual:
        _set_if_empty(business, 'revenue_projection_year1', round(annual, 2), changed)
        year1 = _to_float(getattr(business, 'revenue_projection_year1', None))

    if year1:
        _set_if_empty(business, 'revenue_projection_year3', round(year1 * profile['growth_y3'], 2), changed)
        _set_if_empty(business, 'revenue_projection_year5', round(year1 * profile['growth_y5'], 2), changed)

    if opex:
        _set_if_empty(business, 'break_even_revenue', round(opex * 1.1, 2), changed)

    _set_if_empty(business, 'break_even_point_months', int(profile['break_even_months']), changed)

    funding_received = _to_float(getattr(business, 'funding_received', None)) or 0.0
    funding_needed = _to_float(getattr(business, 'funding_needed', None))
    if funding_needed is None and opex:
        startup_component = (startup or (budget_mid * 0.4 if budget_mid else 0.0))
        needed_guess = max((opex * profile['runway_months']) + startup_component - funding_received, 0.0)
        _set_if_empty(business, 'funding_needed', round(needed_guess, 2), changed)

    marketing_budget = _to_float(getattr(business, 'marketing_budget_monthly', None))
    if marketing_budget is None:
        base = monthly or opex
        if base:
            _set_if_empty(business, 'marketing_budget_monthly', round(base * profile['marketing_pct'], 2), changed)

    _set_if_empty(business, 'num_employees', int(profile['default_employees']), changed)

    return changed


# Fields excluded from AI autofill — internal/system fields that AI should not set
EXCLUDED_AI_FIELDS = {
    'id', 'owner', 'sector', 'data_completeness_score', 'profile_dirty', 'is_public',
    'plan_document_url', 'created_at', 'updated_at',
}


def _missing_ai_fields(business: Business) -> list[str]:
    fields = []
    for name in Business.COLUMN_TYPES:
        if name in EXCLUDED_AI_FIELDS:
            continue
        if _is_empty(getattr(business, name, None)):
            fields.append(name)
    return fields


def _schema_line(field_name: str) -> str:
    type_str = Business.COLUMN_TYPES.get(field_name, 'string')
    if type_str == 'enum':
        enums = Business.COLUMN_ENUMS.get(field_name, [])
        return f'{field_name}: enum one of {json.dumps(enums)}'
    if type_str == 'integer':
        return f'{field_name}: integer'
    if type_str in ('numeric', 'float'):
        return f'{field_name}: number'
    if type_str == 'boolean':
        return f'{field_name}: boolean'
    if type_str == 'date':
        return f'{field_name}: date YYYY-MM-DD'
    return f'{field_name}: string'


def _coerce_value(field_name: str, value, **_kwargs):
    if value in (None, '', []):
        return None

    type_str = Business.COLUMN_TYPES.get(field_name, 'string')

    try:
        if type_str == 'enum':
            allowed = set(Business.COLUMN_ENUMS.get(field_name, []))
            v = str(value).strip().lower().replace(' ', '_')
            return v if v in allowed else None
        if type_str == 'integer':
            return int(float(str(value).replace(',', '').strip()))
        if type_str in ('numeric', 'float'):
            return float(str(value).replace(',', '').replace('$', '').strip())
        if type_str == 'boolean':
            if isinstance(value, bool):
                return value
            v = str(value).strip().lower()
            return v in ('1', 'true', 'yes', 'on')
        if type_str == 'date':
            return date.fromisoformat(str(value)[:10])
        return str(value).strip()[:1000] or None
    except (TypeError, ValueError):
        return None


def _business_context_summary(business: Business) -> str:
    parts = []
    for name in Business.COLUMN_TYPES:
        if name in EXCLUDED_AI_FIELDS:
            continue
        val = getattr(business, name, None)
        if not _is_empty(val):
            parts.append(f'{name}={val}')
    return '; '.join(parts[:40]) if parts else 'No business profile fields filled yet.'


def apply_full_ai_profile_autofill(business: Business) -> dict[str, Any]:
    """
    Fill missing business profile fields using AI.
    Returns dict of changed field -> value.
    """
    if not can_autofill_business(business):
        return {}

    missing_fields = _missing_ai_fields(business)
    if not missing_fields:
        return {}

    sectors = list(BusinessSector.objects().order_by('name'))
    sector_choices = [{'id': str(s.id), 'name': s.name, 'slug': s.slug} for s in sectors]

    schema_lines = [_schema_line(name) for name in missing_fields]

    prompt = f"""You are completing a startup business profile form with realistic, coherent values.
Return a JSON object with exactly the requested missing fields.

Business stage context:
- status: {getattr(business, 'status', None) or 'idea'}
- primary_product_type: {getattr(business, 'primary_product_type', None) or 'unknown'}
- existing profile facts: {_business_context_summary(business)}

MISSING FIELDS TO FILL:
{json.dumps(missing_fields)}

FIELD SCHEMA:
{chr(10).join(schema_lines)}

RULES:
1. Output valid JSON object only.
2. Include every missing field key exactly once.
3. Use realistic text for all text/string fields (not placeholders).
4. Keep outputs internally consistent with stage/status and existing facts.
5. For enum fields, use only allowed values.
6. For date fields, use YYYY-MM-DD.
7. For numeric fields, return numbers (not strings)."""

    max_tokens = int(current_app.config.get('CHATBOT_MAX_TOKENS_DOC_EXTRACT', 420)) + 700
    result = call_claude(prompt, max_tokens=max_tokens, expect_json=True)
    if not isinstance(result, dict):
        return {}

    changed: dict[str, Any] = {}
    for field in missing_fields:
        if field not in result:
            continue
        coerced = _coerce_value(field, result.get(field))
        if coerced in (None, ''):
            continue
        if _is_empty(getattr(business, field, None)):
            setattr(business, field, coerced)
            changed[field] = coerced

    # Ensure financial coherence for any still-empty numeric fields.
    numeric_fallback = apply_stage_numeric_autofill(business)
    for k, v in numeric_fallback.items():
        changed.setdefault(k, v)

    return changed
