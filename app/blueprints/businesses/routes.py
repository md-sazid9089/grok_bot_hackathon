from datetime import datetime, timezone, timedelta
from flask import render_template, redirect, url_for, flash, request, jsonify, current_app
from flask_login import login_required, current_user
from app.blueprints.businesses import businesses_bp
from app.models.business import Business, BusinessSector, STAGE_CHOICES, STAGE_LABELS
from app.helpers import business_only, get_business_or_404
from app.services.business_autofill import (
    apply_stage_numeric_autofill,
    apply_full_ai_profile_autofill,
    can_autofill_business,
)
import json

STAGE_CHANGE_COOLDOWN_DAYS = 14


@businesses_bp.route('/list')
@login_required
@business_only
def list_businesses():
    businesses = list(Business.objects(owner=current_user).order_by('-created_at'))
    active_id = str(current_user.active_business.id) if current_user.active_business else None
    autofill_available = {str(b.id): can_autofill_business(b) for b in businesses}
    return render_template(
        'businesses/list.html',
        businesses=businesses,
        active_id=active_id,
        autofill_available=autofill_available,
    )


@businesses_bp.route('/set-active/<business_id>', methods=['POST'])
@login_required
@business_only
def set_active(business_id):
    biz = get_business_or_404(business_id, current_user)
    current_user.active_business = biz
    current_user.updated_at = datetime.now(timezone.utc)
    current_user.save()
    flash(f'"{biz.name}" is now your active business.', 'success')
    next_page = request.form.get('next') or url_for('businesses.list_businesses')
    return redirect(next_page)


@businesses_bp.route('/autofill/<business_id>', methods=['POST'])
@login_required
@business_only
def autofill_profile(business_id):
    biz = get_business_or_404(business_id, current_user)
    next_page = request.form.get('next') or request.args.get('next') or url_for('businesses.list_businesses')
    if not can_autofill_business(biz):
        flash('Autofill unavailable: add a bit more baseline profile/financial data first.', 'warning')
        return redirect(next_page)

    try:
        autofilled = apply_full_ai_profile_autofill(biz)
    except Exception as exc:
        current_app.logger.exception('AI autofill failed for business %s: %s', biz.id, exc)
        flash('AI autofill failed. Check API/fallback configuration and try again.', 'danger')
        return redirect(next_page)

    biz.profile_dirty = True
    biz.calculate_completeness()
    biz.updated_at = datetime.now(timezone.utc)
    biz.save()

    if autofilled:
        flash(f'AI auto-filled {len(autofilled)} field(s) for "{biz.name}".', 'success')
    else:
        flash(f'No empty fields were filled for "{biz.name}".', 'info')
    return redirect(next_page)


@businesses_bp.route('/create', methods=['GET', 'POST'])
@login_required
@business_only
def create():
    sectors = list(BusinessSector.objects().order_by('name'))
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        if not name:
            flash('Business name is required.', 'danger')
            return render_template('businesses/create.html', sectors=sectors)

        biz = Business(
            owner=current_user,
            name=name,
            status=request.form.get('status', 'idea'),
            is_public=True,
        )
        sector_id = request.form.get('sector_id')
        if sector_id:
            sector = BusinessSector.objects(id=sector_id).first()
            if sector:
                biz.sector = sector

        biz.save()
        biz.calculate_completeness()

        # Auto-set as active if user has no active business
        if not current_user.active_business:
            current_user.active_business = biz
            current_user.save()

        biz.updated_at = datetime.now(timezone.utc)
        biz.save()
        flash(f'"{biz.name}" created! Now fill in the details.', 'success')
        return redirect(url_for('businesses.info', business_id=str(biz.id)))

    return render_template('businesses/create.html', sectors=sectors)


@businesses_bp.route('/info/<business_id>', methods=['GET'])
@login_required
@business_only
def info(business_id):
    biz = get_business_or_404(business_id, current_user)
    sectors = list(BusinessSector.objects().order_by('name'))
    all_businesses = list(Business.objects(owner=current_user).order_by('-created_at'))
    for b in all_businesses:
        b.calculate_completeness()
        b.save()
    section_completion = _section_completion(biz)
    autofill_enabled = can_autofill_business(biz)
    return render_template(
        'businesses/info.html',
        biz=biz,
        sectors=sectors,
        all_businesses=all_businesses,
        section_completion=section_completion,
        autofill_enabled=autofill_enabled,
    )


@businesses_bp.route('/info/<business_id>/save', methods=['POST'])
@login_required
@business_only
def save_info(business_id):
    biz = get_business_or_404(business_id, current_user)

    # ---- Section A: Core Identity ----
    for field in ['name', 'tagline', 'description', 'website_url', 'ein',
                  'legal_structure']:
        val = request.form.get(field)
        if val is not None:
            setattr(biz, field, val.strip() if val else None)

    new_status = request.form.get('status')
    if new_status and new_status != biz.status:
        if _can_change_stage(biz):
            biz.status = new_status
            biz.stage_changed_at = datetime.now(timezone.utc)
        else:
            days_left = _stage_change_days_left(biz)
            flash(f'Stage can only be changed once every {STAGE_CHANGE_COOLDOWN_DAYS} days. '
                  f'Try again in {days_left} day(s).', 'warning')
    elif new_status:
        biz.status = new_status

    founding_date_raw = request.form.get('founding_date')
    if founding_date_raw:
        from datetime import date
        try:
            biz.founding_date = date.fromisoformat(founding_date_raw)
        except ValueError:
            pass
    elif founding_date_raw == '':
        biz.founding_date = None

    # ---- Section B: Sector ----
    sector_id = request.form.get('sector_id')
    if sector_id:
        sector = BusinessSector.objects(id=sector_id).first()
        biz.sector = sector
    else:
        biz.sector = None
    biz.sub_sector = (request.form.get('sub_sector') or '').strip() or None

    # ---- Section C: Location ----
    for field in ['address_line1', 'address_line2', 'city', 'state', 'zip_code', 'country',
                  'geographic_scope']:
        val = request.form.get(field)
        if val is not None:
            setattr(biz, field, val.strip() if val else None)
    biz.operates_online = bool(request.form.get('operates_online'))
    biz.operates_physically = bool(request.form.get('operates_physically'))

    # ---- Section D: Target Market ----
    for field in ['target_demographics', 'target_psychographics', 'target_gender',
                  'target_location_description']:
        val = request.form.get(field)
        if val is not None:
            setattr(biz, field, val.strip() if val else None)
    for field in ['target_age_min', 'target_age_max', 'target_income_min', 'target_income_max']:
        val = request.form.get(field)
        setattr(biz, field, int(val) if val and val.strip().isdigit() else None)

    # ---- Section E: Products/Services ----
    biz.products_services_summary = (request.form.get('products_services_summary') or '').strip() or None
    biz.primary_product_type = request.form.get('primary_product_type') or None

    # ---- Section F: Financial ----
    _numeric_fields = [
        'startup_costs', 'monthly_operating_expenses', 'monthly_revenue_projection',
        'annual_revenue_projection', 'revenue_projection_year1', 'revenue_projection_year3',
        'revenue_projection_year5', 'break_even_revenue', 'funding_received',
        'funding_needed', 'marketing_budget_monthly',
    ]
    for field in _numeric_fields:
        val = request.form.get(field)
        try:
            setattr(biz, field, float(val) if val and val.strip() else None)
        except ValueError:
            pass

    biz.break_even_point_months = _safe_int(request.form.get('break_even_point_months'))
    biz.funding_sources = (request.form.get('funding_sources') or '').strip() or None
    biz.pricing_strategy = (request.form.get('pricing_strategy') or '').strip() or None
    biz.budget_range = request.form.get('budget_range') or None

    # ---- Section G: Competition ----
    for field in ['main_competitors', 'competitive_advantage', 'unique_value_proposition',
                  'market_share_estimate']:
        val = request.form.get(field)
        if val is not None:
            setattr(biz, field, val.strip() if val else None)

    # ---- Section H: Marketing & Brand ----
    for field in ['marketing_channels', 'brand_keywords', 'brand_colors', 'brand_tone',
                  'social_media_instagram', 'social_media_facebook', 'social_media_twitter',
                  'social_media_linkedin', 'social_media_tiktok', 'social_media_other']:
        val = request.form.get(field)
        if val is not None:
            setattr(biz, field, val.strip() if val else None)

    # ---- Section I: Operations ----
    biz.num_employees = _safe_int(request.form.get('num_employees'))
    biz.num_contractors = _safe_int(request.form.get('num_contractors'))
    for field in ['hours_of_operation', 'key_suppliers', 'production_process', 'technology_used']:
        val = request.form.get(field)
        if val is not None:
            setattr(biz, field, val.strip() if val else None)

    # ---- Section J: Goals & Vision ----
    for field in ['mission_statement', 'vision_statement', 'goal_year1', 'goal_year3',
                  'goal_year5', 'exit_strategy']:
        val = request.form.get(field)
        if val is not None:
            setattr(biz, field, val.strip() if val else None)

    autofilled = apply_stage_numeric_autofill(biz)
    biz.profile_dirty = True
    biz.calculate_completeness()
    biz.updated_at = datetime.now(timezone.utc)
    biz.save()
    if autofilled:
        flash(
            f'Auto-filled {len(autofilled)} numeric field(s) using your business stage and baseline stats.',
            'info'
        )
    flash('Business profile saved.', 'success')
    return redirect(url_for('businesses.info', business_id=str(biz.id)))


@businesses_bp.route('/info/<business_id>/inline-save', methods=['POST'])
@login_required
@business_only
def inline_save(business_id):
    """AJAX endpoint — saves a single field and returns updated completeness score."""
    biz = get_business_or_404(business_id, current_user)
    data = request.get_json(silent=True) or {}
    field = data.get('field')
    value = data.get('value')

    ALLOWED_FIELDS = set(Business.TRACKED_FIELDS + [
        'tagline', 'description', 'founding_date', 'legal_structure', 'ein', 'website_url',
        'status', 'sector_id', 'sub_sector', 'address_line1', 'address_line2', 'zip_code', 'operates_online',
        'operates_physically', 'target_psychographics', 'target_gender',
        'target_location_description', 'target_income_min', 'target_income_max',
        'products_services_summary', 'primary_product_type', 'annual_revenue_projection',
        'revenue_projection_year1', 'revenue_projection_year3', 'revenue_projection_year5',
        'break_even_revenue', 'funding_received', 'funding_sources', 'pricing_strategy',
        'budget_range', 'brand_colors', 'brand_tone', 'social_media_instagram',
        'social_media_facebook', 'social_media_twitter', 'social_media_linkedin',
        'social_media_tiktok', 'social_media_other', 'num_contractors',
        'key_suppliers', 'production_process', 'technology_used', 'vision_statement',
        'exit_strategy', 'marketing_budget_monthly',
    ])

    if not field or field not in ALLOWED_FIELDS:
        return jsonify({'ok': False, 'error': 'Invalid field'}), 400

    if field == 'sector_id':
        if value:
            sector = BusinessSector.objects(id=value).first()
            if not sector:
                return jsonify({'ok': False, 'error': 'Sector not found'}), 404
            biz.sector = sector
        else:
            biz.sector = None
    else:
        type_name = Business.COLUMN_TYPES.get(field)
        if type_name is not None:
            if type_name == 'boolean':
                value = value in (True, 'true', '1', 'yes')
            elif type_name == 'integer':
                value = int(value) if value not in (None, '') else None
            elif type_name == 'numeric':
                try:
                    value = float(value) if value not in (None, '') else None
                except (ValueError, TypeError):
                    value = None
            elif type_name == 'date':
                from datetime import date
                try:
                    value = date.fromisoformat(str(value)) if value else None
                except ValueError:
                    value = None
            else:
                value = str(value).strip() if value not in (None, '') else None

        if field == 'status' and value and value != biz.status:
            if not _can_change_stage(biz):
                days_left = _stage_change_days_left(biz)
                return jsonify({
                    'ok': False,
                    'error': f'Stage can only be changed once every {STAGE_CHANGE_COOLDOWN_DAYS} days. '
                             f'Try again in {days_left} day(s).',
                }), 429
            biz.stage_changed_at = datetime.now(timezone.utc)

        setattr(biz, field, value)
    autofilled = apply_stage_numeric_autofill(biz)
    biz.profile_dirty = True
    score = biz.calculate_completeness()
    biz.updated_at = datetime.now(timezone.utc)
    biz.save()
    return jsonify({
        'ok': True,
        'completeness': float(score),
        'autofilled_fields': sorted(list(autofilled.keys())),
    })


@businesses_bp.route('/chatbot/<business_id>')
@login_required
@business_only
def chatbot(business_id):
    biz = get_business_or_404(business_id, current_user)
    from app.services.chatbot_service import get_or_create_conversation, get_missing_fields
    conv = get_or_create_conversation(biz)
    missing_count = len(get_missing_fields(biz))
    return render_template('businesses/chatbot.html', biz=biz, conv=conv, missing_count=missing_count)


@businesses_bp.route('/chatbot/<business_id>/message', methods=['POST'])
@login_required
@business_only
def chatbot_message(business_id):
    """AJAX — handle one chatbot turn. Returns JSON."""
    biz = get_business_or_404(business_id, current_user)
    data = request.get_json(silent=True) or {}
    user_text = (data.get('message') or '').strip()
    if not user_text:
        return jsonify({'ok': False, 'error': 'Empty message'}), 400

    try:
        from app.services.chatbot_service import handle_message
        result = handle_message(biz, user_text)
        return jsonify({'ok': True, **result})
    except Exception as e:
        current_app.logger.error(f'Chatbot error: {e}')
        return jsonify({'ok': False, 'error': 'Something went wrong. Please try again.'}), 500


@businesses_bp.route('/chatbot/<business_id>/upload', methods=['POST'])
@login_required
@business_only
def chatbot_upload(business_id):
    """Handle document upload — extract fields via Claude and return results."""
    biz = get_business_or_404(business_id, current_user)
    f = request.files.get('document')
    if not f or not f.filename:
        return jsonify({'ok': False, 'error': 'No file provided'}), 400

    try:
        from app.services.document_parser import extract_text
        from app.services.chatbot_service import extract_fields_from_document
        text = extract_text(f.stream, f.filename)
        result = extract_fields_from_document(biz, text)
        return jsonify({'ok': True, **result})
    except ValueError as e:
        return jsonify({'ok': False, 'error': str(e)}), 400
    except Exception as e:
        current_app.logger.error(f'Document upload error: {e}')
        return jsonify({'ok': False, 'error': 'Could not process document.'}), 500


@businesses_bp.route('/chatbot/<business_id>/history')
@login_required
@business_only
def chatbot_history(business_id):
    """Return conversation history as JSON for page reload."""
    biz = get_business_or_404(business_id, current_user)
    conv = biz.chatbot_conversation
    if not conv:
        return jsonify({'messages': [], 'mode': 'field_collection'})
    messages = [
        {'role': m.role, 'content': m.content, 'fields_updated': m.fields_updated or []}
        for m in conv.messages
    ]
    return jsonify({'messages': messages, 'mode': conv.mode})


@businesses_bp.route('/news')
@login_required
@business_only
def news():
    from app.helpers import require_active_business
    from app.services.news_service import get_business_news, get_last_news_refresh, get_cached_news
    biz = require_active_business()
    if not biz:
        flash('Select an active business first to see sector news.', 'info')
        return redirect(url_for('businesses.list_businesses'))

    # Warn if no sector is set — news results will be generic
    sector_name = biz.sector.name if biz.sector else None
    if not biz.sector:
        flash('This business has no sector set. Showing general business news. '
              'Set a sector in Business Information for targeted results.', 'info')

    try:
        articles = get_business_news(biz, force_refresh=False)
    except Exception as exc:
        current_app.logger.exception('News fetch failed for business %s: %s', biz.id, exc)
        flash('Could not load latest news right now. Showing cached results if available.', 'warning')
        articles = get_cached_news(biz)

    return render_template(
        'businesses/news.html',
        biz=biz,
        sector_name=sector_name,
        articles=articles,
        last_refresh=get_last_news_refresh(biz),
    )


@businesses_bp.route('/seed-demo', methods=['GET', 'POST'])
@login_required
@business_only
def seed_demo():
    """
    Admin-only: seed a fully-populated demo business for the current user.
    This route is intentionally not linked from any page; use the CLI instead:
        python manage.py generate-demo --email user@example.com [--sector retail]
    """
    if not getattr(current_user, 'is_admin_investor', False):
        flash('Demo generation is only available via the CLI. See cli.md for usage.', 'info')
        return redirect(url_for('businesses.list_businesses'))
    from app.services.demo_seeder import seed_demo_business, list_seedable_sectors

    sectors = list_seedable_sectors()

    if request.method == 'POST':
        sector_slug = request.form.get('sector_slug') or None
        try:
            biz = seed_demo_business(owner=current_user, sector_slug=sector_slug, set_as_active=True)
            flash(f'Demo business "{biz.name}" created and set as active!', 'success')
            return redirect(url_for('businesses.info', business_id=str(biz.id)))
        except Exception as exc:
            current_app.logger.exception('Demo seeder failed: %s', exc)
            flash('Failed to create demo business. Check logs.', 'danger')
            return redirect(url_for('businesses.list_businesses'))

    return render_template('businesses/seed_demo.html', sectors=sectors)


@businesses_bp.route('/news/refresh', methods=['POST'])
@login_required
@business_only
def news_refresh():
    from app.helpers import require_active_business
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))
    from app.services.news_service import get_business_news
    try:
        articles = get_business_news(biz, force_refresh=True)
        flash(f'Refreshed news feed with {len(articles)} article(s).', 'success')
    except Exception as exc:
        current_app.logger.exception('News refresh failed for business %s: %s', biz.id, exc)
        flash('News refresh failed. Please try again later.', 'danger')
    return redirect(url_for('businesses.news'))


# --- Helpers ---
def _can_change_stage(biz: Business) -> bool:
    if not biz.stage_changed_at:
        return True
    now = datetime.now(timezone.utc)
    changed = biz.stage_changed_at
    if changed.tzinfo is None:
        changed = changed.replace(tzinfo=timezone.utc)
    return (now - changed) >= timedelta(days=STAGE_CHANGE_COOLDOWN_DAYS)


def _stage_change_days_left(biz: Business) -> int:
    if not biz.stage_changed_at:
        return 0
    now = datetime.now(timezone.utc)
    changed = biz.stage_changed_at
    if changed.tzinfo is None:
        changed = changed.replace(tzinfo=timezone.utc)
    elapsed = (now - changed).days
    return max(0, STAGE_CHANGE_COOLDOWN_DAYS - elapsed)


def _safe_int(val):
    try:
        return int(val) if val and str(val).strip().lstrip('-').isdigit() else None
    except (ValueError, TypeError):
        return None


def _value_filled(value):
    if isinstance(value, bool):
        return value
    return value not in (None, '', 0)


def _section_completion(biz: Business):
    sections = {
        'identity': [
            'name', 'tagline', 'description', 'status', 'legal_structure',
            'founding_date', 'ein', 'website_url',
        ],
        'sector': ['sub_sector'],
        'location': [
            'address_line1', 'address_line2', 'city', 'state', 'zip_code',
            'country', 'geographic_scope', 'operates_online', 'operates_physically',
        ],
        'market': [
            'target_demographics', 'target_psychographics', 'target_age_min', 'target_age_max',
            'target_income_min', 'target_income_max', 'target_gender',
            'target_location_description', 'unique_value_proposition',
        ],
        'products': ['products_services_summary', 'primary_product_type'],
        'financial': [
            'startup_costs', 'monthly_operating_expenses', 'monthly_revenue_projection',
            'annual_revenue_projection', 'revenue_projection_year1', 'revenue_projection_year3',
            'revenue_projection_year5', 'break_even_point_months', 'break_even_revenue',
            'funding_received', 'funding_needed', 'budget_range', 'funding_sources',
            'pricing_strategy',
        ],
        'competition': ['main_competitors', 'competitive_advantage', 'market_share_estimate'],
        'marketing': [
            'marketing_channels', 'marketing_budget_monthly', 'brand_keywords', 'brand_colors',
            'brand_tone', 'social_media_instagram', 'social_media_facebook', 'social_media_twitter',
            'social_media_linkedin', 'social_media_tiktok', 'social_media_other',
        ],
        'operations': [
            'num_employees', 'num_contractors', 'hours_of_operation', 'key_suppliers',
            'production_process', 'technology_used',
        ],
        'goals': ['mission_statement', 'vision_statement', 'goal_year1', 'goal_year3', 'goal_year5', 'exit_strategy'],
    }
    # Sector is a ReferenceField — check it separately
    sector_filled = 1 if biz.sector else 0
    out = {
        'sector': {'filled': sector_filled + (1 if biz.sub_sector else 0), 'total': 2, 'pct': int(round(((sector_filled + (1 if biz.sub_sector else 0)) / 2) * 100))},
    }
    sections.pop('sector', None)
    for key, fields in sections.items():
        total = len(fields)
        filled = sum(1 for f in fields if _value_filled(getattr(biz, f, None)))
        pct = int(round((filled / total) * 100)) if total else 0
        out[key] = {'filled': filled, 'total': total, 'pct': pct}
    return out
