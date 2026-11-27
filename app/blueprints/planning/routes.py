from flask import render_template, redirect, url_for, flash, request, jsonify, current_app
from flask_login import login_required, current_user
from app.blueprints.planning import planning_bp
from app.helpers import business_only, require_active_business


@planning_bp.route('/swot')
@login_required
@business_only
def swot():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))
    from app.services.planning_service import get_or_create_swot
    swot_obj = get_or_create_swot(biz)
    return render_template('planning/swot.html', biz=biz, swot=swot_obj)


@planning_bp.route('/swot/save', methods=['POST'])
@login_required
@business_only
def swot_save():
    biz = require_active_business()
    if not biz:
        return jsonify({'ok': False}), 400
    data = request.get_json(silent=True) or {}
    from app.services.planning_service import save_swot
    save_swot(
        biz,
        strengths=data.get('strengths', []),
        weaknesses=data.get('weaknesses', []),
        opportunities=data.get('opportunities', []),
        threats=data.get('threats', []),
    )
    return jsonify({'ok': True})


@planning_bp.route('/swot/suggest', methods=['POST'])
@login_required
@business_only
def swot_suggest():
    biz = require_active_business()
    if not biz:
        return jsonify({'ok': False}), 400
    try:
        from app.services.planning_service import generate_swot_suggestions
        suggestions = generate_swot_suggestions(biz)
        return jsonify({'ok': True, **suggestions})
    except Exception as e:
        current_app.logger.error(f'SWOT suggest error: {e}')
        return jsonify({'ok': False, 'error': str(e)}), 500


@planning_bp.route('/risk')
@login_required
@business_only
def risk():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))
    from app.services.planning_service import get_latest_risk
    latest = get_latest_risk(biz)
    return render_template('planning/risk.html', biz=biz, risk=latest)


@planning_bp.route('/risk/generate', methods=['POST'])
@login_required
@business_only
def risk_generate():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))
    try:
        from app.services.planning_service import generate_risk_analysis
        generate_risk_analysis(biz)
        flash('Risk analysis updated.', 'success')
    except Exception as e:
        current_app.logger.error(f'Risk analysis error: {e}')
        flash(f'Risk analysis failed: {e}', 'danger')
    return redirect(url_for('planning.risk'))


@planning_bp.route('/action-items')
@login_required
@business_only
def action_items():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))
    from app.services.planning_service import get_action_items
    items = get_action_items(biz)
    return render_template('planning/action_items.html', biz=biz, items=items)


@planning_bp.route('/action-items/generate', methods=['POST'])
@login_required
@business_only
def action_items_generate():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))
    try:
        from app.services.planning_service import generate_action_items
        new_items = generate_action_items(biz)
        flash(f'Generated {len(new_items)} action items.', 'success')
    except Exception as e:
        current_app.logger.error(f'Action items error: {e}')
        flash(f'Generation failed: {e}', 'danger')
    return redirect(url_for('planning.action_items'))


@planning_bp.route('/action-items/toggle/<item_id>', methods=['POST'])
@login_required
@business_only
def action_item_toggle(item_id):
    biz = require_active_business()
    if not biz:
        return jsonify({'ok': False}), 400
    from app.services.planning_service import toggle_action_item
    item = toggle_action_item(item_id, str(biz.id))
    if not item:
        return jsonify({'ok': False}), 404
    return jsonify({'ok': True, 'is_completed': item.is_completed})


@planning_bp.route('/investment')
@login_required
@business_only
def investment():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))
    from app.services.planning_service import get_investment_resources, is_cache_valid
    from app.models.funder import FunderProfile
    resources = get_investment_resources(biz)
    cache_ok = is_cache_valid(biz)
    tab = request.args.get('tab', 'resources')
    all_funders = list(FunderProfile.objects(is_active=True, is_public=True).order_by('organization_name'))
    if biz.sector:
        sector_id_str = str(biz.sector.id)
        # Include funders who selected this sector OR have no sector preference (invest in all)
        funders = [
            f for f in all_funders
            if not (f.sectors_of_interest or []) or sector_id_str in (f.sectors_of_interest or [])
        ]
    else:
        funders = all_funders
    return render_template(
        'planning/investment.html',
        biz=biz,
        resources=resources,
        cache_ok=cache_ok,
        funders=funders,
        tab=tab,
    )


@planning_bp.route('/investment/generate', methods=['POST'])
@login_required
@business_only
def investment_generate():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))
    if not biz.sector:
        flash('Set your business sector first to generate investment resources.', 'warning')
        return redirect(url_for('planning.investment'))
    try:
        from app.services.planning_service import generate_investment_resources
        resources = generate_investment_resources(biz)
        flash(f'Found {len(resources)} funding resources for your sector.', 'success')
    except Exception as e:
        current_app.logger.error(f'Investment resources error: {e}')
        flash(f'Generation failed: {e}', 'danger')
    return redirect(url_for('planning.investment'))
