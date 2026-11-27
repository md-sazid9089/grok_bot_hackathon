"""
chatbot_service.py — Core chatbot logic for LaunchPad (MongoDB/MongoEngine).
"""
import json
import re
import time
from flask import current_app
from app.models.business import Business
from app.models.chatbot import ChatbotConversation, ChatbotMessage
from app.services.ai_client import call_claude
from app.services.business_autofill import apply_stage_numeric_autofill


# ── Field Schema ──────────────────────────────────────────────────────────────

FIELD_SCHEMA = {
    'name': {
        'label': 'Business Name', 'db_type': 'string',
        'required_format': 'Plain text string. Max 255 characters.',
        'valid_values': None, 'example': 'Sunrise Bakery', 'question_hint': None,
    },
    'tagline': {
        'label': 'Tagline / Slogan', 'db_type': 'string',
        'required_format': 'Plain text string. Max 500 characters.',
        'valid_values': None, 'example': 'Fresh baked every morning',
        'question_hint': 'A short memorable phrase that captures the brand promise.',
    },
    'description': {
        'label': 'Business Description', 'db_type': 'text',
        'required_format': 'Plain text paragraph.',
        'valid_values': None,
        'example': 'An artisan bakery specialising in sourdough and gluten-free pastries.',
        'question_hint': 'One or two sentences describing what the business does and who it serves.',
    },
    'founding_date': {
        'label': 'Founding / Launch Date', 'db_type': 'date',
        'required_format': 'ISO 8601 date: YYYY-MM-DD. If only a year was given use YYYY-01-01.',
        'valid_values': None, 'example': '2023-06-15',
        'question_hint': 'Approximate is fine — just the year is OK.',
    },
    'legal_structure': {
        'label': 'Legal Structure', 'db_type': 'enum',
        'required_format': 'Exactly one of the valid values listed below.',
        'valid_values': ['sole_proprietorship', 'partnership', 'llc', 'corporation', 'nonprofit', 'cooperative', 'other'],
        'example': 'llc',
        'question_hint': 'e.g. sole trader, LLC, corporation, non-profit.',
    },
    'status': {
        'label': 'Business Stage', 'db_type': 'enum',
        'required_format': 'Exactly one of the valid values listed below.',
        'valid_values': ['idea', 'pre_launch', 'launched', 'growing', 'paused', 'closed'],
        'example': 'pre_launch',
        'question_hint': 'idea = not started yet, pre_launch = in preparation, launched = trading, growing = expanding.',
    },
    'sub_sector': {
        'label': 'Sub-Sector / Niche', 'db_type': 'string',
        'required_format': 'Plain text string.',
        'valid_values': None, 'example': 'Gluten-free baked goods',
        'question_hint': 'The specific niche within the broader industry sector.',
    },
    'city': {
        'label': 'City', 'db_type': 'string',
        'required_format': 'City name as plain text.',
        'valid_values': None, 'example': 'Austin', 'question_hint': None,
    },
    'state': {
        'label': 'State / Province', 'db_type': 'string',
        'required_format': 'State or province name or abbreviation.',
        'valid_values': None, 'example': 'TX', 'question_hint': None,
    },
    'country': {
        'label': 'Country', 'db_type': 'string',
        'required_format': 'Country name as plain text.',
        'valid_values': None, 'example': 'United States', 'question_hint': None,
    },
    'geographic_scope': {
        'label': 'Geographic Scope', 'db_type': 'enum',
        'required_format': 'Exactly one of the valid values listed below.',
        'valid_values': ['local', 'regional', 'national', 'international', 'online_only'],
        'example': 'local',
        'question_hint': 'local = one city/town, regional = multi-state, national = country-wide.',
    },
    'target_demographics': {
        'label': 'Target Demographics', 'db_type': 'text',
        'required_format': 'Plain text describing the target customer group.',
        'valid_values': None,
        'example': 'Health-conscious adults aged 25-45 with disposable income.',
        'question_hint': 'Who is the typical customer? Include age, lifestyle, interests if relevant.',
    },
    'target_age_min': {
        'label': 'Target Age (Minimum)', 'db_type': 'integer',
        'required_format': 'Integer number only (no units, no text).',
        'valid_values': None, 'example': 25,
        'question_hint': 'The youngest age in the primary customer range.',
    },
    'target_age_max': {
        'label': 'Target Age (Maximum)', 'db_type': 'integer',
        'required_format': 'Integer number only (no units, no text).',
        'valid_values': None, 'example': 55,
        'question_hint': 'The oldest age in the primary customer range.',
    },
    'unique_value_proposition': {
        'label': 'Unique Value Proposition', 'db_type': 'text',
        'required_format': 'Plain text, 1-3 sentences.',
        'valid_values': None,
        'example': 'The only certified organic sourdough bakery in Austin that offers same-day home delivery.',
        'question_hint': 'What makes this business different from competitors?',
    },
    'startup_costs': {
        'label': 'Startup Costs', 'db_type': 'numeric',
        'required_format': 'Numeric value in USD (no $, no commas).',
        'valid_values': None, 'example': 45000,
        'question_hint': 'Total one-time investment needed to launch the business.',
    },
    'monthly_operating_expenses': {
        'label': 'Monthly Operating Expenses', 'db_type': 'numeric',
        'required_format': 'Numeric value in USD per month (no $, no commas).',
        'valid_values': None, 'example': 8500,
        'question_hint': 'Recurring monthly costs: rent, payroll, supplies, utilities, etc.',
    },
    'monthly_revenue_projection': {
        'label': 'Monthly Revenue Projection', 'db_type': 'numeric',
        'required_format': 'Numeric value in USD per month (no $, no commas).',
        'valid_values': None, 'example': 15000,
        'question_hint': 'Expected gross revenue per month once fully operating.',
    },
    'break_even_point_months': {
        'label': 'Break-Even Point (Months)', 'db_type': 'integer',
        'required_format': 'Integer number of months only.',
        'valid_values': None, 'example': 18,
        'question_hint': 'How many months until the business covers all its costs?',
    },
    'funding_needed': {
        'label': 'Funding Needed', 'db_type': 'numeric',
        'required_format': 'Numeric value in USD (no $, no commas).',
        'valid_values': None, 'example': 75000,
        'question_hint': 'Total external capital required. Enter 0 if self-funded.',
    },
    'budget_range': {
        'label': 'Overall Budget Range', 'db_type': 'enum',
        'required_format': 'Exactly one of the valid values listed below.',
        'valid_values': ['under_1k', '1k_10k', '10k_50k', '50k_100k', '100k_500k', '500k_plus'],
        'example': '10k_50k',
        'question_hint': 'The total budget bracket for the business.',
    },
    'main_competitors': {
        'label': 'Main Competitors', 'db_type': 'text',
        'required_format': 'Comma-separated list of competitor names, or a short paragraph.',
        'valid_values': None,
        'example': 'Great Harvest Bread, Whole Foods Market bakery section',
        'question_hint': 'Name the top direct competitors in the market.',
    },
    'competitive_advantage': {
        'label': 'Competitive Advantage', 'db_type': 'text',
        'required_format': 'Plain text, 1-3 sentences.',
        'valid_values': None,
        'example': 'Same-day delivery and certified organic ingredients at prices 15% below competitors.',
        'question_hint': 'What does this business do better than or differently from competitors?',
    },
    'marketing_channels': {
        'label': 'Marketing Channels', 'db_type': 'text',
        'required_format': 'Comma-separated list or short paragraph.',
        'valid_values': None,
        'example': 'Instagram, local farmers markets, email newsletter, Google My Business',
        'question_hint': 'How will the business reach customers?',
    },
    'brand_keywords': {
        'label': 'Brand Keywords', 'db_type': 'text',
        'required_format': 'Comma-separated list of words or short phrases.',
        'valid_values': None,
        'example': 'organic, artisan, healthy, community, local',
        'question_hint': '5-10 words that describe the brand personality and values.',
    },
    'num_employees': {
        'label': 'Number of Employees', 'db_type': 'integer',
        'required_format': 'Integer number only.',
        'valid_values': None, 'example': 4,
        'question_hint': 'Full-time equivalent headcount including the owner. Use 1 if solo.',
    },
    'hours_of_operation': {
        'label': 'Hours of Operation', 'db_type': 'string',
        'required_format': 'Plain text string.',
        'valid_values': None, 'example': 'Mon-Fri 7am-6pm, Sat 8am-3pm',
        'question_hint': 'When is the business open or available to customers?',
    },
    'mission_statement': {
        'label': 'Mission Statement', 'db_type': 'text',
        'required_format': 'Plain text, 1-2 sentences.',
        'valid_values': None,
        'example': 'To make nutritious, organic baked goods accessible to every household in Austin.',
        'question_hint': "The business's core purpose — why it exists beyond making money.",
    },
    'goal_year1': {
        'label': 'Year 1 Goals', 'db_type': 'text',
        'required_format': 'Plain text, 1-3 sentences or a short list.',
        'valid_values': None,
        'example': 'Reach $180K annual revenue, open second delivery zone, hire 2 full-time bakers.',
        'question_hint': 'Concrete measurable goals for the first 12 months.',
    },
    'goal_year3': {
        'label': 'Year 3 Goals', 'db_type': 'text',
        'required_format': 'Plain text, 1-3 sentences or a short list.',
        'valid_values': None, 'example': 'Open a second storefront, achieve $500K ARR.',
        'question_hint': 'Medium-term milestones 2-3 years out.',
    },
    'goal_year5': {
        'label': 'Year 5 Goals', 'db_type': 'text',
        'required_format': 'Plain text, 1-3 sentences or a short list.',
        'valid_values': None, 'example': 'Franchise model with 5 locations across Texas, $2M ARR.',
        'question_hint': 'Long-term vision for where the business will be in 5 years.',
    },
}

FIELD_LABELS  = {k: v['label']           for k, v in FIELD_SCHEMA.items()}
FIELD_TYPES   = {k: v['db_type']         for k, v in FIELD_SCHEMA.items()}
FIELD_FORMATS = {k: v['required_format'] for k, v in FIELD_SCHEMA.items()}
FIELD_ENUMS   = {k: v['valid_values']    for k, v in FIELD_SCHEMA.items() if v['valid_values']}
FIELD_EXAMPLES = {k: v['example']        for k, v in FIELD_SCHEMA.items()}


def _field_spec_block(field: str) -> str:
    s = FIELD_SCHEMA[field]
    lines = [
        f'Field name: "{field}"',
        f'Label: {s["label"]}',
        f'Format: {s["required_format"]}',
    ]
    if s['valid_values']:
        lines.append(f'Valid values: {json.dumps(s["valid_values"])}')
    lines.append(f'Example value: {json.dumps(s["example"])}')
    return '\n'.join(lines)


def _extraction_schema_block(fields: list[str]) -> str:
    parts = []
    for f in fields:
        if f not in FIELD_SCHEMA:
            continue
        s = FIELD_SCHEMA[f]
        enum_note = f' [ENUM: {", ".join(s["valid_values"])}]' if s['valid_values'] else ''
        parts.append(
            f'  "{f}": {s["db_type"]}{enum_note}  '
            f'// Format: {s["required_format"]}  Example: {json.dumps(s["example"])}'
        )
    return '{\n' + '\n'.join(parts) + '\n}'


# ── Conversation helpers ───────────────────────────────────────────────────────

def get_or_create_conversation(business: Business) -> ChatbotConversation:
    conv = ChatbotConversation.objects(business=business).first()
    if not conv:
        conv = ChatbotConversation(
            business=business,
            user=business.owner,
            mode='field_collection',
        )
        conv.save()
    return conv


def get_missing_fields(business: Business) -> list[str]:
    return [
        f for f in Business.TRACKED_FIELDS
        if getattr(business, f) in (None, '', 0)
    ]


def _business_full_context(business: Business) -> str:
    """Build a rich business context string for the AI advisor."""
    parts = []

    def _add(label, val):
        if val not in (None, '', 0):
            parts.append(f'{label}: {val}')

    # Core identity
    _add('Business Name', business.name)
    _add('Tagline', business.tagline)
    _add('Description', business.description)
    _add('Sector', business.sector.name if business.sector else None)
    _add('Sub-Sector', business.sub_sector)
    _add('Stage / Status', business.status)
    _add('Legal Structure', business.legal_structure)
    _add('Website', business.website_url)

    # Location
    loc = ', '.join(filter(None, [business.city, business.state, business.country]))
    _add('Location', loc)
    _add('Geographic Scope', business.geographic_scope)

    # Target market
    _add('Target Demographics', business.target_demographics)
    _add('Target Age Range', f'{business.target_age_min}–{business.target_age_max}' if business.target_age_min and business.target_age_max else None)
    _add('Unique Value Proposition', business.unique_value_proposition)

    # Financials
    _add('Startup Costs', f'${business.startup_costs:,.0f}' if business.startup_costs else None)
    _add('Monthly OpEx', f'${business.monthly_operating_expenses:,.0f}' if business.monthly_operating_expenses else None)
    _add('Monthly Revenue (proj)', f'${business.monthly_revenue_projection:,.0f}' if business.monthly_revenue_projection else None)
    _add('Year 1 Revenue (proj)', f'${business.revenue_projection_year1:,.0f}' if business.revenue_projection_year1 else None)
    _add('Year 3 Revenue (proj)', f'${business.revenue_projection_year3:,.0f}' if business.revenue_projection_year3 else None)
    _add('Year 5 Revenue (proj)', f'${business.revenue_projection_year5:,.0f}' if business.revenue_projection_year5 else None)
    _add('Break-Even (months)', business.break_even_point_months)
    _add('Funding Needed', f'${business.funding_needed:,.0f}' if business.funding_needed else None)
    _add('Funding Received', f'${business.funding_received:,.0f}' if business.funding_received else None)
    _add('Budget Range', business.budget_range)

    # Competition
    _add('Main Competitors', business.main_competitors)
    _add('Competitive Advantage', business.competitive_advantage)

    # Marketing
    _add('Marketing Channels', business.marketing_channels)
    _add('Brand Keywords', business.brand_keywords)

    # Goals
    _add('Mission Statement', business.mission_statement)
    _add('Year 1 Goals', business.goal_year1)
    _add('Year 3 Goals', business.goal_year3)
    _add('Year 5 Goals', business.goal_year5)
    _add('Exit Strategy', business.exit_strategy)

    # Operations
    _add('Employees', business.num_employees)
    _add('Hours of Operation', business.hours_of_operation)

    # Products summary
    try:
        products = business.products
        if products:
            prod_names = ', '.join(p.name for p in products[:5])
            _add('Products/Services', prod_names)
    except Exception:
        pass

    # SWOT summary
    try:
        swot = business.swot
        if swot:
            if swot.strengths:
                _add('Key Strengths', '; '.join(swot.strengths[:3]))
            if swot.opportunities:
                _add('Key Opportunities', '; '.join(swot.opportunities[:3]))
    except Exception:
        pass

    if not parts:
        return 'No profile information has been filled in yet.'
    return '\n'.join(parts)


def _business_summary(business: Business) -> str:
    """Shorter summary used in field-collection mode (keeps tokens low)."""
    parts = []
    for field in Business.TRACKED_FIELDS:
        val = getattr(business, field)
        if val not in (None, '', 0):
            label = FIELD_LABELS.get(field, field)
            parts.append(f'{label}: {val}')
    if not parts:
        return 'No profile information has been filled in yet.'
    return '; '.join(parts[:20])


def _history_text(conversation: ChatbotConversation, limit: int = 10) -> str:
    msgs = conversation.messages[-limit:]
    lines = []
    for m in msgs:
        role = 'User' if m.role == 'user' else 'Assistant'
        lines.append(f'{role}: {m.content}')
    return '\n'.join(lines)


# ── Main entry point ───────────────────────────────────────────────────────────

def handle_message(business: Business, user_text: str) -> dict:
    conv = get_or_create_conversation(business)
    missing = get_missing_fields(business)

    switch_keywords = ['give me advice', 'suggest', 'recommendation', 'help me grow',
                       'what should i do', "i'm done", 'skip questions']
    wants_suggestions = any(kw in user_text.lower() for kw in switch_keywords)

    if wants_suggestions and conv.mode == 'field_collection':
        conv.mode = 'suggestion'

    if not missing:
        conv.mode = 'suggestion'

    user_msg = ChatbotMessage(
        conversation=conv,
        role='user',
        content=user_text,
    )
    user_msg.save()

    fields_updated = []
    had_error = False

    try:
        if conv.mode == 'field_collection':
            reply, fields_updated = _field_collection_turn(business, conv, user_text, missing)
        else:
            reply = _suggestion_turn(business, conv, user_text)
    except Exception as exc:
        current_app.logger.exception('Chatbot turn failed: %s', exc)
        had_error = True
        fields_updated = []
        reply = (
            "I hit an internal issue while generating your response. "
            "Your message was saved. Please try again in a moment."
        )

    asst_msg = ChatbotMessage(
        conversation=conv,
        role='assistant',
        content=reply,
        fields_updated=fields_updated if fields_updated else [],
    )
    asst_msg.save()

    autofilled = {}
    if fields_updated:
        autofilled = apply_stage_numeric_autofill(business)
        business.profile_dirty = True
    business.calculate_completeness()
    from datetime import datetime, timezone
    business.updated_at = datetime.now(timezone.utc)
    business.save()
    conv.updated_at = datetime.now(timezone.utc)
    conv.save()

    # ElevenLabs TTS — only for suggestion mode responses
    audio_uri = None
    if conv.mode == 'suggestion' and not had_error:
        audio_uri = _elevenlabs_tts(reply)

    return {
        'reply': reply,
        'fields_updated': fields_updated,
        'autofilled_fields': sorted(list(autofilled.keys())),
        'mode': conv.mode,
        'completeness': float(business.data_completeness_score),
        'had_error': had_error,
        'audio_uri': audio_uri,
    }


def _field_collection_turn(business, conv, user_text, missing):
    fields_updated = []

    if conv.last_category_asked and user_text.strip():
        extracted = _extract_fields_from_answer(business, conv.last_category_asked, user_text)
        for field, value in extracted.items():
            _apply_field(business, field, value)
            fields_updated.append(field)
        
        # Rate-limiting mitigation: brief pause before the next AI call (question generation)
        time.sleep(1.2)

    missing = get_missing_fields(business)

    if not missing:
        conv.mode = 'suggestion'
        reply = (
            "Great news — your business profile is now complete!\n\n"
            "I've switched to suggestion mode. Ask me anything about growing your business, "
            "marketing strategies, funding, or any other advice you need."
        )
        conv.last_category_asked = None
        return reply, fields_updated

    next_field = missing[0]
    conv.last_category_asked = next_field

    remaining = len(missing)
    schema = FIELD_SCHEMA.get(next_field, {})
    label = schema.get('label', next_field.replace('_', ' ').title())
    hint = schema.get('question_hint') or ''
    example = schema.get('example')
    valid_values = schema.get('valid_values')

    enum_note = f'\nAccepted values: {", ".join(valid_values)}' if valid_values else ''
    example_note = f'\nExample: {example}' if example is not None else ''

    prompt = f"""You are a friendly business advisor assistant helping a user build their LaunchPad business profile.

Business so far: {_business_summary(business)}

Recent conversation:
{_history_text(conv, limit=current_app.config.get('CHATBOT_HISTORY_LIMIT', 6))}

You need to ask the user about: "{label}"
{hint}
{enum_note}
{example_note}

There are {remaining} field(s) still missing from their profile.

Write a short, conversational question (1-2 sentences max) to get the user's answer for "{label}".
Be encouraging. Do NOT list all missing fields. Focus only on this one field.
Do NOT start with "Sure" or "Certainly". Respond in plain text, no markdown."""

    reply = call_claude(
        prompt,
        max_tokens=current_app.config.get('CHATBOT_MAX_TOKENS_COLLECTION', 160),
        expect_json=False
    )
    return reply, fields_updated


def _extract_fields_from_answer(business, asked_field: str, user_text: str) -> dict:
    asked_spec = _field_spec_block(asked_field) if asked_field in FIELD_SCHEMA else f'Field: "{asked_field}"'
    all_fields_schema = _extraction_schema_block(list(FIELD_SCHEMA.keys()))

    prompt = f"""You are a precise data-extraction assistant for a business profile form.

A business owner was asked about "{FIELD_LABELS.get(asked_field, asked_field)}" and replied:
"{user_text}"

PRIMARY FIELD TO EXTRACT:
{asked_spec}

SECONDARY: Also extract values for any of the following fields if the user clearly mentioned them.
FIELD SCHEMA:
{all_fields_schema}

RULES:
1. Return a single flat JSON object. Keys = field names from the schema above.
2. For enum fields, the value MUST be exactly one of the listed valid values.
3. For integer fields, return a JSON number.
4. For numeric/decimal fields, return a JSON number.
5. For date fields, output ISO 8601: YYYY-MM-DD.
6. For string/text fields, return a clean plain-text string.
7. If you cannot confidently extract ANY value, return an empty object {{}}.

Respond ONLY with valid JSON. No markdown, no explanation."""

    try:
        result = call_claude(
            prompt,
            max_tokens=current_app.config.get('CHATBOT_MAX_TOKENS_EXTRACT', 400),
            expect_json=True
        )
        if isinstance(result, dict):
            allowed = set(Business.TRACKED_FIELDS)
            return {k: v for k, v in result.items() if k in allowed and v not in (None, '', [], {})}
        return {}
    except Exception:
        return {}


def _current_year() -> int:
    from datetime import datetime
    return datetime.utcnow().year


def _apply_field(business, field, value):
    """Safely write a value to a business field with type coercion."""
    type_name = Business.COLUMN_TYPES.get(field)
    if type_name is None:
        return
    try:
        if type_name == 'boolean':
            value = bool(value)
        elif type_name == 'integer':
            value = int(float(str(value).replace(',', '').strip()))
        elif type_name == 'numeric':
            value = float(str(value).replace(',', '').strip())
        elif type_name == 'date':
            from datetime import date
            if isinstance(value, str):
                value = date.fromisoformat(value[:10])
        else:
            value = str(value).strip() if value else None
        setattr(business, field, value)
    except (ValueError, TypeError):
        pass


def _suggestion_turn(business, conv, user_text) -> str:
    max_words = current_app.config.get('CHATBOT_ADVISOR_MAX_WORDS', 20)
    prompt = f"""You are a sharp business advisor for LaunchPad. Here is the full business profile context:

{_business_full_context(business)}

Recent conversation:
{_history_text(conv, limit=current_app.config.get('CHATBOT_HISTORY_LIMIT', 6))}

User's question: "{user_text}"

Give specific, actionable advice in AT MOST {max_words} words. Be direct and practical.
Reference their actual business details where relevant.
Do NOT use markdown headers or bullet points. Respond in plain conversational text.
HARD LIMIT: your entire response must be {max_words} words or fewer."""

    return call_claude(
        prompt,
        max_tokens=current_app.config.get('CHATBOT_MAX_TOKENS_SUGGESTION', 220),
        expect_json=False
    )


def _elevenlabs_tts(text: str) -> str | None:
    """
    Call ElevenLabs TTS and return a base64-encoded audio data URI,
    or None if TTS is not configured or fails.
    """
    import base64
    api_key = current_app.config.get('ELEVENLABS_API_KEY')
    voice_id = current_app.config.get('ELEVENLABS_VOICE_ID')
    if not api_key or not voice_id:
        return None
    try:
        import requests as _req
        resp = _req.post(
            f'https://api.elevenlabs.io/v1/text-to-speech/{voice_id}',
            headers={
                'xi-api-key': api_key,
                'Content-Type': 'application/json',
                'Accept': 'audio/mpeg',
            },
            json={
                'text': text,
                'model_id': 'eleven_monolingual_v1',
                'voice_settings': {'stability': 0.5, 'similarity_boost': 0.75},
            },
            timeout=30,
        )
        if resp.status_code == 200:
            audio_b64 = base64.b64encode(resp.content).decode('utf-8')
            return f'data:audio/mpeg;base64,{audio_b64}'
    except Exception as exc:
        current_app.logger.warning('[TTS] ElevenLabs failed: %s', exc)
    return None


# ── Document extraction ────────────────────────────────────────────────────────

def extract_fields_from_document(business: Business, document_text: str) -> dict:
    all_fields_schema = _extraction_schema_block(list(FIELD_SCHEMA.keys()))

    prompt = f"""You are a data-extraction assistant reading a business document to populate a profile form.

DOCUMENT (truncated to 8000 chars):
---
{document_text[:8000]}
---

Extract as many fields as you can from the document.

FIELD SCHEMA (name: type // format // example):
{all_fields_schema}

EXTRACTION RULES:
1. Only extract fields that are clearly stated or strongly implied in the document.
2. Enum fields: value must be EXACTLY one of its valid_values.
3. Integer fields: return JSON numbers.
4. Numeric/decimal fields: return JSON numbers.
5. Date fields: YYYY-MM-DD format.
6. Skip fields not mentioned. Do NOT invent values.

Return ONLY a flat JSON object."""

    conv = get_or_create_conversation(business)
    try:
        result = call_claude(
            prompt,
            max_tokens=current_app.config.get('CHATBOT_MAX_TOKENS_DOC_EXTRACT', 500),
            expect_json=True
        )
    except Exception as exc:
        current_app.logger.exception('Document extraction failed: %s', exc)
        summary_msg = ChatbotMessage(
            conversation=conv,
            role='assistant',
            content=(
                "I could not process that document right now. "
                "Please try again with a clearer PDF/DOCX or send details in chat."
            ),
            fields_updated=[],
        )
        summary_msg.save()
        return {'fields_updated': [], 'count': 0}

    if not isinstance(result, dict):
        summary_msg = ChatbotMessage(
            conversation=conv,
            role='assistant',
            content=(
                "I read the document, but I could not extract structured fields from it. "
                "Please provide clearer business details."
            ),
            fields_updated=[],
        )
        summary_msg.save()
        return {'fields_updated': [], 'count': 0}

    allowed = set(Business.TRACKED_FIELDS + [
        'tagline', 'description', 'website_url', 'ein', 'address_line1', 'city',
        'state', 'zip_code', 'country', 'sub_sector', 'products_services_summary',
        'funding_sources', 'pricing_strategy', 'mission_statement', 'vision_statement',
    ])

    fields_updated = []
    for field, value in result.items():
        if field not in allowed or value in (None, '', []):
            continue
        current = getattr(business, field, None)
        if current in (None, '', 0):
            _apply_field(business, field, value)
            fields_updated.append(field)

    if fields_updated:
        autofilled = apply_stage_numeric_autofill(business)
        all_updated = fields_updated + [f for f in autofilled.keys() if f not in fields_updated]
        business.profile_dirty = True
        business.calculate_completeness()
        from datetime import datetime, timezone
        business.updated_at = datetime.now(timezone.utc)
        business.save()
        summary_msg = ChatbotMessage(
            conversation=conv,
            role='assistant',
            content=(
                f"I read your document and filled in {len(all_updated)} field(s): "
                f"{', '.join(FIELD_LABELS.get(f, f) for f in all_updated[:8])}."
                + (' Ask me anything else or I can continue asking about missing fields.'
                   if len(all_updated) < 5 else '')
            ),
            fields_updated=all_updated,
        )
        summary_msg.save()
        fields_updated = all_updated
    else:
        summary_msg = ChatbotMessage(
            conversation=conv,
            role='assistant',
            content=(
                "I read your document but could not confidently map values into profile fields. "
                "Try a clearer plan or provide details directly in chat."
            ),
            fields_updated=[],
        )
        summary_msg.save()

    return {'fields_updated': fields_updated, 'count': len(fields_updated)}
