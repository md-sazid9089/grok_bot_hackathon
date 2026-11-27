"""
equity_service.py — AI valuation suggestion for equity listings.
"""
from flask import current_app
from app.models.business import Business
from app.services.ai_client import call_ai  # noqa: call_ai is the canonical alias


def suggest_valuation(business: Business) -> dict:
    """
    Ask AI to suggest a valuation range for the business.
    Returns {"low": int, "high": int, "reasoning": str}.
    """
    sector_name = business.sector.name if business.sector else 'Unknown'
    stage = business.status or 'idea'
    rev1 = business.revenue_projection_year1 or 0
    rev3 = business.revenue_projection_year3 or 0
    rev5 = business.revenue_projection_year5 or 0
    opex = business.monthly_operating_expenses or 0
    funding = business.funding_received or 0
    break_even = business.break_even_point_months or 'unknown'

    prompt = f"""You are a startup valuation expert. Estimate a realistic pre-money valuation range
for the following business. Base it on revenue projections, sector multiples, stage,
and comparable early-stage deals.

Business: {business.name}
Sector: {sector_name}
Stage: {stage}
Year 1 Revenue Projection: ${rev1:,.0f}
Year 3 Revenue Projection: ${rev3:,.0f}
Year 5 Revenue Projection: ${rev5:,.0f}
Monthly OpEx: ${opex:,.0f}
Funding Received: ${funding:,.0f}
Break-Even: {break_even} months
Description: {(business.description or '')[:500]}

Return a JSON object with exactly these keys:
{{
  "low": <integer USD valuation low end>,
  "high": <integer USD valuation high end>,
  "reasoning": "<2-3 sentence explanation>"
}}

Be realistic. Seed-stage companies with no revenue are typically valued $500K-$3M.
Only return valid JSON, no markdown."""

    try:
        result = call_ai(prompt, max_tokens=400, expect_json=True)
        if isinstance(result, dict) and 'low' in result and 'high' in result:
            return {
                'low': int(result.get('low', 0)),
                'high': int(result.get('high', 0)),
                'reasoning': str(result.get('reasoning', '')),
            }
    except Exception as exc:
        current_app.logger.exception('Equity valuation AI call failed: %s', exc)

    # Fallback: rough heuristic
    base = max(rev1 * 3, 500_000)
    return {
        'low': int(base * 0.8),
        'high': int(base * 2.5),
        'reasoning': 'Estimate based on revenue projections and stage (AI unavailable).',
    }
