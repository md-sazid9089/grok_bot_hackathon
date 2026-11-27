from datetime import datetime, timezone
from flask import render_template, redirect, url_for, flash, request, jsonify, current_app
from flask_login import login_required, current_user
from app.blueprints.equity import equity_bp
from app.helpers import business_only, get_business_or_404


@equity_bp.route('/<business_id>', methods=['GET'])
@login_required
@business_only
def equity_listing(business_id):
    biz = get_business_or_404(business_id, current_user)
    return render_template('businesses/equity.html', biz=biz)


@equity_bp.route('/<business_id>/save', methods=['POST'])
@login_required
@business_only
def save_equity(business_id):
    biz = get_business_or_404(business_id, current_user)

    try:
        biz.equity_pct_available = float(request.form.get('equity_pct_available') or 0) or None
        biz.equity_asking_price = float(request.form.get('equity_asking_price') or 0) or None
        biz.equity_min_price = float(request.form.get('equity_min_price') or 0) or None
    except (ValueError, TypeError):
        flash('Invalid numeric values.', 'danger')
        return redirect(url_for('equity.equity_listing', business_id=business_id))

    was_active = biz.equity_listing_active
    biz.equity_listing_active = bool(request.form.get('equity_listing_active'))

    if biz.equity_listing_active and not was_active:
        biz.equity_listed_at = datetime.now(timezone.utc)

    biz.updated_at = datetime.now(timezone.utc)
    biz.save()
    flash('Equity listing saved.', 'success')
    return redirect(url_for('equity.equity_listing', business_id=business_id))


@equity_bp.route('/<business_id>/ai-valuation', methods=['POST'])
@login_required
@business_only
def ai_valuation(business_id):
    biz = get_business_or_404(business_id, current_user)
    try:
        from app.services.equity_service import suggest_valuation
        result = suggest_valuation(biz)
        biz.equity_ai_valuation_low = result['low']
        biz.equity_ai_valuation_high = result['high']
        biz.updated_at = datetime.now(timezone.utc)
        biz.save()
        return jsonify({'ok': True, **result})
    except Exception as exc:
        current_app.logger.exception('AI valuation failed: %s', exc)
        return jsonify({'ok': False, 'error': 'Valuation failed. Try again.'}), 500
