from datetime import date as date_type
from flask import render_template, redirect, url_for, request, jsonify, flash
from flask_login import login_required, current_user
from app.blueprints.funder import funder_bp
from app.helpers import funder_required
from app.models.business import BusinessSector
from app.models.funder import FunderInvestment
import app.services.funder_service as fs


def _get_funder_profile():
    fp = current_user.funder_profile
    if not fp:
        flash('Investor profile not found. Please complete your profile.', 'warning')
        return None
    return fp


@funder_bp.route('/dashboard')
@login_required
@funder_required
def dashboard():
    fp = _get_funder_profile()
    summary = fs.get_portfolio_summary(fp) if fp else {}
    recent_investments = fs.get_investments(fp, sort='date')[:3] if fp else []
    recent_biz = fs.discover_businesses(current_user_id=str(current_user.id), per_page=5)
    return render_template(
        'funder/dashboard.html',
        fp=fp, summary=summary,
        recent_investments=recent_investments,
        recent_businesses=recent_biz['items'],
    )


@funder_bp.route('/discover')
@login_required
@funder_required
def discover():
    fp = _get_funder_profile()
    watchlist_ids = fs.get_watchlist_ids(fp) if fp else set()
    sector_id    = request.args.get('sector_id', '').strip() or None
    size         = request.args.get('size')
    revenue_band = request.args.get('revenue_band')
    status       = request.args.get('status')
    geo_scope    = request.args.get('geographic_scope')
    seeking      = request.args.get('seeking_funding') == '1'
    search       = request.args.get('search', '').strip() or None
    page         = request.args.get('page', 1, type=int)
    results = fs.discover_businesses(
        current_user_id=str(current_user.id),
        sector_id=sector_id, size=size, revenue_band=revenue_band,
        status=status, geographic_scope=geo_scope,
        seeking_funding=seeking, search=search, page=page,
    )
    sectors = list(BusinessSector.objects().order_by('name'))
    return render_template(
        'funder/discover.html',
        fp=fp, results=results, sectors=sectors,
        watchlist_ids=watchlist_ids,
        filters={
            'sector_id': sector_id, 'size': size, 'revenue_band': revenue_band,
            'status': status, 'geographic_scope': geo_scope,
            'seeking_funding': seeking, 'search': search or '',
        },
    )


@funder_bp.route('/business/<business_id>')
@login_required
@funder_required
def business_detail(business_id):
    fp = _get_funder_profile()
    biz = fs.get_business_detail(business_id, str(current_user.id))
    if not biz:
        flash('Business not found or not publicly visible.', 'warning')
        return redirect(url_for('funder.discover'))
    watchlist_ids = fs.get_watchlist_ids(fp) if fp else set()
    return render_template(
        'funder/business_detail.html',
        fp=fp, biz=biz, watchlist_ids=watchlist_ids,
    )


@funder_bp.route('/profile/<business_id>')
@login_required
@funder_required
def business_profile(business_id):
    """Full investor-facing business profile page."""
    fp = _get_funder_profile()
    biz = fs.get_business_detail(business_id, str(current_user.id))
    if not biz:
        flash('Business not found or not publicly visible.', 'warning')
        return redirect(url_for('funder.discover'))
    watchlist_ids = fs.get_watchlist_ids(fp) if fp else set()
    return render_template(
        'funder/business_profile.html',
        fp=fp, biz=biz, watchlist_ids=watchlist_ids,
    )


@funder_bp.route('/watchlist/toggle', methods=['POST'])
@login_required
@funder_required
def watchlist_toggle():
    fp = _get_funder_profile()
    if not fp:
        return jsonify({'error': 'No investment profile'}), 400
    business_id = request.form.get('business_id', '').strip()
    if not business_id:
        return jsonify({'error': 'Missing business_id'}), 400
    in_watchlist = fs.toggle_watchlist(fp, business_id)
    return jsonify({'in_watchlist': in_watchlist})


@funder_bp.route('/investments')
@login_required
@funder_required
def investments():
    fp = _get_funder_profile()
    status_filter = request.args.get('status', 'all')
    type_filter   = request.args.get('type', 'all')
    sort          = request.args.get('sort', 'date')
    inv_list = fs.get_investments(fp, status_filter=status_filter,
                                  type_filter=type_filter, sort=sort) if fp else []
    summary  = fs.get_portfolio_summary(fp) if fp else {}
    sectors  = list(BusinessSector.objects().order_by('name'))
    watchlist = fs.get_watchlist_businesses(fp) if fp else []
    return render_template(
        'funder/investments.html',
        fp=fp, investments=inv_list, summary=summary,
        sectors=sectors, watchlist=watchlist,
        filters={'status': status_filter, 'type': type_filter, 'sort': sort},
    )


@funder_bp.route('/investments/add', methods=['POST'])
@login_required
@funder_required
def add_investment():
    fp = _get_funder_profile()
    if not fp:
        return redirect(url_for('funder.profile'))
    business_id     = request.form.get('business_id', '').strip()
    investment_type = request.form.get('investment_type', 'other')
    amount_raw      = request.form.get('investment_amount', '').strip()
    equity_raw      = request.form.get('equity_percentage', '').strip()
    date_raw        = request.form.get('investment_date', '').strip()
    notes           = request.form.get('notes', '').strip() or None

    amount = float(amount_raw) if amount_raw else None
    equity = float(equity_raw) if equity_raw else None
    inv_date = None
    if date_raw:
        try:
            inv_date = date_type.fromisoformat(date_raw)
        except ValueError:
            pass

    if not business_id:
        flash('Invalid business.', 'danger')
        return redirect(url_for('funder.discover'))

    fs.add_investment(fp, business_id, investment_type, amount, equity, inv_date, notes)
    flash('Investment recorded.', 'success')
    redirect_to = request.form.get('redirect_to', 'investments')
    if redirect_to == 'business':
        return redirect(url_for('funder.business_detail', business_id=business_id))
    return redirect(url_for('funder.investments'))


@funder_bp.route('/investments/<inv_id>/status', methods=['POST'])
@login_required
@funder_required
def update_investment_status(inv_id):
    fp = _get_funder_profile()
    if not fp:
        return jsonify({'error': 'No profile'}), 400
    new_status = request.form.get('status', '')
    inv = fs.update_investment_status(inv_id, fp, new_status)
    if not inv:
        return jsonify({'error': 'Not found'}), 404
    return jsonify({'status': inv.status})


@funder_bp.route('/sector-leaders')
@login_required
@funder_required
def sector_leaders():
    sector_id  = request.args.get('sector_id', '').strip() or None
    area_query = request.args.get('area', '').strip() or None
    all_sectors_mode = not sector_id

    if all_sectors_mode:
        all_data = fs.get_all_sector_leaders(area_query=area_query)
        data = {}
    else:
        data = fs.get_sector_leaders(sector_id=sector_id, area_query=area_query)
        all_data = []

    sectors = list(BusinessSector.objects().order_by('name'))
    return render_template(
        'funder/sector_leaders.html',
        data=data, all_data=all_data,
        all_sectors_mode=all_sectors_mode,
        sectors=sectors,
        filters={'sector_id': sector_id, 'area': area_query or ''},
    )


@funder_bp.route('/sector-leaders/refresh', methods=['POST'])
@login_required
@funder_required
def refresh_sector_leaders():
    sector_id  = request.form.get('sector_id', '').strip() or None
    area_query = request.form.get('area', '').strip() or None
    fs.get_sector_leaders(sector_id=sector_id, area_query=area_query, force_refresh=True)
    flash('Sector leaders refreshed.', 'success')
    args = {}
    if sector_id:
        args['sector_id'] = sector_id
    if area_query:
        args['area'] = area_query
    return redirect(url_for('funder.sector_leaders', **args))


@funder_bp.route('/profile')
@login_required
@funder_required
def profile():
    fp = _get_funder_profile()
    sectors = list(BusinessSector.objects().order_by('name'))
    return render_template('funder/profile.html', fp=fp, sectors=sectors)


@funder_bp.route('/profile/save', methods=['POST'])
@login_required
@funder_required
def save_profile():
    fp = _get_funder_profile()
    if not fp:
        return redirect(url_for('funder.profile'))

    org       = request.form.get('organization_name', '').strip() or None
    f_type    = request.form.get('funder_type', 'other')
    desc      = request.form.get('description', '').strip() or None
    min_raw   = request.form.get('min_investment', '').strip()
    max_raw   = request.form.get('max_investment', '').strip()
    city      = request.form.get('location_city', '').strip() or None
    state     = request.form.get('location_state', '').strip() or None
    country   = request.form.get('location_country', '').strip() or None
    website   = request.form.get('website_url', '').strip() or None
    email_c   = request.form.get('contact_email', '').strip() or None
    is_public = request.form.get('is_public') == '1'

    # sector IDs are now MongoDB ObjectId strings
    sectors_raw = request.form.getlist('sectors_of_interest')
    sectors_ids = [s for s in sectors_raw if s.strip()]

    inv_types = request.form.getlist('investment_types_offered')

    min_inv = float(min_raw) if min_raw else None
    max_inv = float(max_raw) if max_raw else None

    fs.save_funder_profile(
        fp, org, f_type, desc, sectors_ids,
        min_inv, max_inv, inv_types,
        city, state, country, website, email_c, is_public,
    )
    flash('Profile saved.', 'success')
    return redirect(url_for('funder.profile'))
