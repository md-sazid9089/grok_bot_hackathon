from flask import render_template, redirect, url_for, request, jsonify, flash, abort
from flask_login import login_required, current_user
from app.blueprints.research import research_bp
from app.helpers import require_active_business
from app.models.business import BusinessSector
from app.models.product import Product, ProductSuggestion
import app.services.research_service as rs


# ── MARKETING TACTICS ─────────────────────────────────────────────────────────

@research_bp.route('/marketing')
@login_required
def marketing():
    business = require_active_business()
    if not business:
        return redirect(url_for('businesses.list_businesses'))
    tactics = rs.get_marketing_tactics(business)
    exhausted = any(t.ai_exhausted for t in tactics)
    real_tactics = [t for t in tactics if not t.ai_exhausted and t.tactic_name != '__exhausted__']
    return render_template(
        'research/marketing.html',
        business=business,
        tactics=real_tactics,
        exhausted=exhausted,
        max_tactics=rs._MAX_MARKETING_TACTICS,
    )


@research_bp.route('/marketing/generate', methods=['POST'])
@login_required
def marketing_generate():
    business = require_active_business()
    if not business:
        return redirect(url_for('businesses.list_businesses'))
    try:
        rs.generate_marketing_tactics(business)
        flash('New marketing tactics generated.', 'success')
    except Exception as exc:
        flash(f'Could not generate tactics: {exc}', 'danger')
    return redirect(url_for('research.marketing'))


# ── MARKET SATURATION ─────────────────────────────────────────────────────────

@research_bp.route('/saturation')
@login_required
def saturation():
    business = require_active_business()
    if not business:
        return redirect(url_for('businesses.list_businesses'))
    record = rs.get_latest_saturation(business)
    cache_valid = rs.saturation_cache_valid(record)
    return render_template(
        'research/saturation.html',
        business=business,
        record=record,
        cache_valid=cache_valid,
    )


@research_bp.route('/saturation/generate', methods=['POST'])
@login_required
def saturation_generate():
    business = require_active_business()
    if not business:
        return redirect(url_for('businesses.list_businesses'))
    location_query = request.form.get('location_query', '').strip() or None
    try:
        rs.generate_market_saturation(business, location_query)
        flash('Market saturation analysis updated.', 'success')
    except Exception as exc:
        flash(f'Could not generate saturation analysis: {exc}', 'danger')
    return redirect(url_for('research.saturation'))


# ── PRODUCT DEVELOPMENT ────────────────────────────────────────────────────────

@research_bp.route('/products')
@login_required
def products():
    business = require_active_business()
    if not business:
        return redirect(url_for('businesses.list_businesses'))
    prods = rs.get_products(business)
    return render_template('research/products.html', business=business, products=prods)


@research_bp.route('/products/create', methods=['POST'])
@login_required
def product_create():
    business = require_active_business()
    if not business:
        return redirect(url_for('businesses.list_businesses'))
    name = request.form.get('name', '').strip()
    ptype = request.form.get('type', 'product')
    if ptype not in ('product', 'service'):
        ptype = 'product'
    if not name:
        flash('Product name is required.', 'danger')
        return redirect(url_for('research.products'))

    def _money(key):
        val = request.form.get(key, '').strip()
        try:
            return float(val.replace(',', '')) if val else None
        except ValueError:
            return None

    def _int_val(key):
        val = request.form.get(key, '').strip()
        try:
            return int(val) if val else None
        except ValueError:
            return None

    p = rs.create_product(
        business=business,
        name=name,
        product_type=ptype,
        category=request.form.get('category', '').strip() or None,
        description=request.form.get('description', '').strip() or None,
        cost_to_produce=_money('cost_to_produce'),
        price_to_charge=_money('price_to_charge'),
        estimated_monthly_sales=_int_val('estimated_monthly_sales'),
    )
    rs.ensure_product_suggestions(p, business)
    flash(f'"{p.name}" added successfully.', 'success')
    return redirect(url_for('research.products'))


@research_bp.route('/products/<product_id>/edit', methods=['POST'])
@login_required
def product_edit(product_id):
    business = require_active_business()
    if not business:
        return redirect(url_for('businesses.list_businesses'))
    p = Product.objects(id=product_id, business=business).first()
    if not p:
        abort(404)

    def _money(key):
        val = request.form.get(key, '').strip()
        try:
            return float(val.replace(',', '')) if val else None
        except ValueError:
            return None

    def _int_val(key):
        val = request.form.get(key, '').strip()
        try:
            return int(val) if val else None
        except ValueError:
            return None

    ptype = request.form.get('type', p.type)
    if ptype not in ('product', 'service'):
        ptype = p.type

    rs.update_product(
        p,
        name=request.form.get('name', p.name).strip() or p.name,
        type=ptype,
        category=request.form.get('category', '').strip() or None,
        description=request.form.get('description', '').strip() or None,
        cost_to_produce=_money('cost_to_produce'),
        price_to_charge=_money('price_to_charge'),
        estimated_monthly_sales=_int_val('estimated_monthly_sales'),
    )
    flash(f'"{p.name}" updated.', 'success')
    return redirect(url_for('research.products'))


@research_bp.route('/products/<product_id>/delete', methods=['POST'])
@login_required
def product_delete(product_id):
    business = require_active_business()
    if not business:
        return redirect(url_for('businesses.list_businesses'))
    p = Product.objects(id=product_id, business=business).first()
    if not p:
        abort(404)
    name = p.name
    rs.delete_product(p)
    flash(f'"{name}" deleted.', 'success')
    return redirect(url_for('research.products'))


@research_bp.route('/products/suggestions/<suggestion_id>/dismiss', methods=['POST'])
@login_required
def suggestion_dismiss(suggestion_id):
    """AJAX: dismiss a suggestion and return the refreshed list for that product."""
    business = require_active_business()
    if not business:
        return jsonify({'error': 'No active business'}), 400

    s = ProductSuggestion.objects(id=suggestion_id).first()
    if not s:
        abort(404)
    product = Product.objects(id=s.product.id, business=business).first()
    if not product:
        return jsonify({'error': 'Not found'}), 404

    rs.dismiss_suggestion(str(s.id), str(product.id))

    new_active = product.active_suggestions
    return jsonify({
        'product_id': str(product.id),
        'suggestions': [{'id': str(sg.id), 'text': sg.suggestion_text} for sg in new_active],
    })


# ── NETWORKING DIRECTORY ───────────────────────────────────────────────────────

@research_bp.route('/networking')
@login_required
def networking():
    business = require_active_business()
    if not business:
        return redirect(url_for('businesses.list_businesses'))

    sector_filter = request.args.get('sector_id', '').strip() or None
    profile = rs.get_or_create_networking_profile(business)

    sectors = list(BusinessSector.objects().order_by('name'))
    directory = rs.get_visible_businesses(sector_id=sector_filter)

    return render_template(
        'research/networking.html',
        business=business,
        profile=profile,
        sectors=sectors,
        directory=directory,
        sector_filter=sector_filter,
    )


@research_bp.route('/networking/save', methods=['POST'])
@login_required
def networking_save():
    business = require_active_business()
    if not business:
        return redirect(url_for('businesses.list_businesses'))

    def _bool(key):
        return request.form.get(key) == 'on'

    rs.save_networking_profile(
        business=business,
        display_name=request.form.get('display_name', '').strip() or business.name,
        display_description=request.form.get('display_description', '').strip() or '',
        display_sector=_bool('display_sector'),
        display_location=_bool('display_location'),
        display_website=_bool('display_website'),
        is_visible=_bool('is_visible'),
    )
    flash('Networking profile saved.', 'success')
    return redirect(url_for('research.networking'))
