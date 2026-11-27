"""
test_unit.py — Unit tests for pure-logic functions that need no HTTP layer.

Covers:
  - Business.calculate_completeness()
  - chatbot_service: get_missing_fields(), _apply_field() type coercion
  - news_service: _cache_valid()
  - ai_client: _clean_json(), _extract_json_object()
"""
from datetime import datetime, timezone, timedelta
import pytest


# ══════════════════════════════════════════════════════════════════════════════
# 1. Business completeness score
# ══════════════════════════════════════════════════════════════════════════════

class TestCompletenessScore:

    def test_empty_business_scores_zero(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        # We need a user because owner is required, but we won't save it
        u = User(email='t@t.com')
        b = Business(name='Acme', status='idea', owner=u)
        # name + status are in TRACKED_FIELDS → 2 fields filled out of N
        score = b.calculate_completeness()
        total = len(Business.TRACKED_FIELDS) + 1 # +1 for sector
        expected = round((2 / total) * 100, 2)
        assert score == expected

    def test_full_business_scores_100(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        from app.models.business import BusinessSector
        u = User(email='t@t.com')
        s = BusinessSector(name='Tech', slug='tech')
        b = Business(owner=u, sector=s)
        # Fill every tracked field with a non-empty value
        field_values = {
            'name': 'Full Corp', 'tagline': 'Tag', 'description': 'Desc',
            'founding_date': '2020-01-01', 'legal_structure': 'llc',
            'status': 'launched', 'sub_sector': 'Tech',
            'city': 'Austin', 'state': 'TX', 'country': 'US',
            'geographic_scope': 'national', 'target_demographics': 'Adults 25-45',
            'target_age_min': 25, 'target_age_max': 45,
            'unique_value_proposition': 'UVP text',
            'startup_costs': 5000, 'monthly_operating_expenses': 1000,
            'monthly_revenue_projection': 2000, 'break_even_point_months': 6,
            'funding_needed': 10000, 'budget_range': '10k_50k',
            'main_competitors': 'CompA', 'competitive_advantage': 'Better',
            'marketing_channels': 'Social', 'brand_keywords': 'fast, cheap',
            'num_employees': 2, 'hours_of_operation': '9-5',
            'mission_statement': 'Mission', 'goal_year1': 'G1',
            'goal_year3': 'G3', 'goal_year5': 'G5',
        }
        for field, val in field_values.items():
            setattr(b, field, val)
        score = b.calculate_completeness()
        assert score == 100.0

    def test_score_updates_when_field_added(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        u = User(email='t@t.com')
        b = Business(name='Acme', owner=u)
        score_before = b.calculate_completeness()
        b.tagline = 'A tagline'
        score_after = b.calculate_completeness()
        assert score_after > score_before

    def test_zero_value_does_not_count_as_filled(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        u = User(email='t@t.com')
        b = Business(name='Acme', owner=u, num_employees=0)
        score = b.calculate_completeness()
        # num_employees=0 should NOT count as filled
        b2 = Business(name='Acme', owner=u, num_employees=5)
        score2 = b2.calculate_completeness()
        assert score2 > score

    def test_score_stored_on_model(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        u = User(email='t@t.com')
        b = Business(name='X', owner=u)
        b.calculate_completeness()
        assert b.data_completeness_score is not None
        assert float(b.data_completeness_score) >= 0


# ══════════════════════════════════════════════════════════════════════════════
# 2. Chatbot field extraction helpers
# ══════════════════════════════════════════════════════════════════════════════

class TestChatbotFieldHelpers:

    def test_get_missing_fields_all_empty(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        from app.services.chatbot_service import get_missing_fields
        u = User(email='t@t.com')
        b = Business(name='Test', owner=u)
        # name is filled, everything else is empty
        missing = get_missing_fields(b)
        assert 'name' not in missing
        assert 'tagline' in missing
        assert 'mission_statement' in missing

    def test_get_missing_fields_returns_only_empty(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        from app.services.chatbot_service import get_missing_fields
        u = User(email='t@t.com')
        b = Business(
            name='Test', tagline='Tag', owner=u,
            mission_statement='Our mission', status='launched',
        )
        missing = get_missing_fields(b)
        assert 'name' not in missing
        assert 'tagline' not in missing
        assert 'mission_statement' not in missing
        assert 'description' in missing

    def test_apply_field_string(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        from app.services.chatbot_service import _apply_field
        u = User(email='t@t.com')
        b = Business(name='Old Name', owner=u)
        _apply_field(b, 'tagline', 'New Tagline')
        assert b.tagline == 'New Tagline'

    def test_apply_field_integer(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        from app.services.chatbot_service import _apply_field
        u = User(email='t@t.com')
        b = Business(name='X', owner=u)
        _apply_field(b, 'num_employees', '5')
        assert b.num_employees == 5

    def test_apply_field_integer_with_comma(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        from app.services.chatbot_service import _apply_field
        u = User(email='t@t.com')
        b = Business(name='X', owner=u)
        _apply_field(b, 'num_employees', '1,200')
        assert b.num_employees == 1200

    def test_apply_field_numeric(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        from app.services.chatbot_service import _apply_field
        u = User(email='t@t.com')
        b = Business(name='X', owner=u)
        _apply_field(b, 'startup_costs', '45,000')
        assert float(b.startup_costs) == 45000.0

    def test_apply_field_enum_valid(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        from app.services.chatbot_service import _apply_field
        u = User(email='t@t.com')
        b = Business(name='X', owner=u)
        _apply_field(b, 'status', 'launched')
        assert b.status == 'launched'

    def test_apply_field_enum_overwrite(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        from app.services.chatbot_service import _apply_field
        u = User(email='t@t.com')
        b = Business(name='X', owner=u, status='idea')
        _apply_field(b, 'status', 'launched')
        assert b.status == 'launched'

    def test_apply_field_date_iso(self, app_ctx):
        from app.models.business import Business
        from app.models.user import User
        from app.services.chatbot_service import _apply_field
        from datetime import date
        u = User(email='t@t.com')
        b = Business(name='X', owner=u)
        _apply_field(b, 'founding_date', '2022-03-15')
        assert b.founding_date == date(2022, 3, 15)


# ══════════════════════════════════════════════════════════════════════════════
# 3. News cache validity
# ══════════════════════════════════════════════════════════════════════════════

class TestNewsCacheValidity:

    def test_empty_rows_is_invalid(self):
        from app.services.news_service import _cache_valid
        assert _cache_valid([]) is False

    def test_future_refresh_after_is_valid(self):
        from app.services.news_service import _cache_valid
        import types
        future = datetime.now(timezone.utc) + timedelta(hours=12)
        row = types.SimpleNamespace(refresh_after=future.replace(tzinfo=None))
        assert _cache_valid([row]) is True

    def test_past_refresh_after_is_invalid(self):
        from app.services.news_service import _cache_valid
        import types
        past = datetime.now(timezone.utc) - timedelta(hours=1)
        row = types.SimpleNamespace(refresh_after=past.replace(tzinfo=None))
        assert _cache_valid([row]) is False

    def test_mixed_rows_all_must_be_valid(self):
        from app.services.news_service import _cache_valid
        import types
        future = datetime.now(timezone.utc) + timedelta(hours=12)
        past = datetime.now(timezone.utc) - timedelta(hours=1)
        r1 = types.SimpleNamespace(refresh_after=future.replace(tzinfo=None))
        r2 = types.SimpleNamespace(refresh_after=past.replace(tzinfo=None))
        assert _cache_valid([r1, r2]) is False


# ══════════════════════════════════════════════════════════════════════════════
# 4. AI client JSON cleaning
# ══════════════════════════════════════════════════════════════════════════════

class TestAIClientJsonCleaning:

    def test_clean_json_strips_markdown_fence(self):
        from app.services.ai_client import _clean_json
        raw = '```json\n{"key": "value"}\n```'
        assert _clean_json(raw) == '{"key": "value"}'

    def test_clean_json_strips_plain_fence(self):
        from app.services.ai_client import _clean_json
        raw = '```\n{"key": "value"}\n```'
        assert _clean_json(raw) == '{"key": "value"}'

    def test_clean_json_passthrough_clean(self):
        from app.services.ai_client import _clean_json
        raw = '{"key": "value"}'
        assert _clean_json(raw) == '{"key": "value"}'

    def test_extract_json_object_valid(self):
        from app.services.ai_client import _extract_json_object
        result = _extract_json_object('{"name": "Acme", "score": 42}')
        assert result == {'name': 'Acme', 'score': 42}

    def test_extract_json_object_with_preamble(self):
        from app.services.ai_client import _extract_json_object
        raw = 'Here is the result: {"name": "Acme"} Hope that helps!'
        result = _extract_json_object(raw)
        assert result == {'name': 'Acme'}

    def test_extract_json_object_list(self):
        from app.services.ai_client import _extract_json_object
        result = _extract_json_object('[1, 2, 3]')
        assert result == [1, 2, 3]

    def test_extract_json_object_invalid_raises(self):
        from app.services.ai_client import _extract_json_object
        with pytest.raises(Exception):
            _extract_json_object('this is not json at all')
