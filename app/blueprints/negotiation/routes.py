from datetime import datetime, timezone
from flask import render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from app.blueprints.negotiation import negotiation_bp
from app.helpers import funder_required
from app.models.business import Business
from app.models.funder import FunderProfile
from app.models.negotiation import Negotiation


def _get_funder_profile():
    fp = current_user.funder_profile
    if not fp:
        flash('Investment profile not found. Please complete your profile.', 'warning')
    return fp


# ── Investor (funder) side ───────────────────────────────────────────────────

@negotiation_bp.route('/offer/<business_id>', methods=['GET'])
@login_required
@funder_required
def make_offer(business_id):
    biz = Business.objects(id=business_id).first()
    if not biz or not biz.is_public:
        flash('This business is not publicly listed.', 'warning')
        return redirect(url_for('funder.discover'))
    if str(biz.owner.id) == str(current_user.id):
        flash('You cannot make an offer on your own business.', 'warning')
        return redirect(url_for('funder.discover'))
    fp = _get_funder_profile()
    return render_template('negotiation/make_offer.html', biz=biz, fp=fp)


@negotiation_bp.route('/offer/<business_id>/submit', methods=['POST'])
@login_required
@funder_required
def submit_offer(business_id):
    biz = Business.objects(id=business_id).first()
    if not biz or not biz.is_public:
        flash('Business is not publicly listed.', 'warning')
        return redirect(url_for('funder.discover'))
    if str(biz.owner.id) == str(current_user.id):
        flash('You cannot make an offer on your own business.', 'warning')
        return redirect(url_for('funder.discover'))
    fp = _get_funder_profile()
    if not fp:
        return redirect(url_for('funder.profile'))

    try:
        equity_pct = float(request.form.get('equity_pct') or 0)
        offered_price = float(request.form.get('offered_price') or 0)
    except (ValueError, TypeError):
        flash('Invalid offer values.', 'danger')
        return redirect(url_for('negotiation.make_offer', business_id=business_id))

    if equity_pct <= 0 or offered_price <= 0:
        flash('Equity % and offer price must be positive.', 'danger')
        return redirect(url_for('negotiation.make_offer', business_id=business_id))

    neg = Negotiation(
        business=biz,
        funder=fp,
        equity_pct=equity_pct,
        offered_price=offered_price,
        status='pending',
    )
    neg.save()
    flash(f'Offer submitted to {biz.name}. The owner will review and respond.', 'success')
    return redirect(url_for('negotiation.my_offers'))


@negotiation_bp.route('/my-offers')
@login_required
@funder_required
def my_offers():
    fp = _get_funder_profile()
    if not fp:
        return redirect(url_for('funder.profile'))
    offers = list(Negotiation.objects(funder=fp).order_by('-updated_at'))
    return render_template('negotiation/offers.html', offers=offers)


@negotiation_bp.route('/offer/<neg_id>/accept', methods=['POST'])
@login_required
@funder_required
def accept_counter(neg_id):
    """Investor accepts a counter-offer from the business."""
    fp = _get_funder_profile()
    neg = Negotiation.objects(id=neg_id, funder=fp, status='countered').first()
    if not neg:
        flash('Offer not found or cannot be accepted.', 'warning')
        return redirect(url_for('negotiation.my_offers'))
    neg.status = 'accepted'
    neg.updated_at = datetime.now(timezone.utc)
    neg.save()
    flash('You accepted the counter-offer. Proceeding to payment.', 'success')
    return redirect(url_for('payments.checkout_investment', neg_id=str(neg.id)))


@negotiation_bp.route('/offer/<neg_id>/decline', methods=['POST'])
@login_required
@funder_required
def decline_counter(neg_id):
    """Investor declines a counter-offer."""
    fp = _get_funder_profile()
    neg = Negotiation.objects(id=neg_id, funder=fp, status='countered').first()
    if not neg:
        flash('Offer not found.', 'warning')
        return redirect(url_for('negotiation.my_offers'))
    neg.status = 'declined'
    neg.updated_at = datetime.now(timezone.utc)
    neg.save()
    flash('You declined the counter-offer.', 'info')
    return redirect(url_for('negotiation.my_offers'))


# ── Business owner side ──────────────────────────────────────────────────────

@negotiation_bp.route('/inbox')
@login_required
def inbox():
    """Business owner's offer inbox."""
    if current_user.is_funder:
        flash('This page is for business owners only.', 'warning')
        return redirect(url_for('home.dashboard'))
    biz_ids = [b.id for b in Business.objects(owner=current_user)]
    offers = list(Negotiation.objects(business__in=biz_ids).order_by('-updated_at'))
    return render_template('negotiation/inbox.html', offers=offers)


@negotiation_bp.route('/offer/<neg_id>/respond', methods=['POST'])
@login_required
def respond_offer(neg_id):
    """Business owner accepts, declines, or counters an offer."""
    neg = Negotiation.objects(id=neg_id).first()
    if not neg or str(neg.business.owner.id) != str(current_user.id):
        flash('Offer not found.', 'warning')
        return redirect(url_for('negotiation.inbox'))

    action = request.form.get('action')

    if action == 'accept':
        neg.status = 'accepted'
        neg.updated_at = datetime.now(timezone.utc)
        neg.save()
        flash('Offer accepted! The investor will be notified to proceed with payment.', 'success')

    elif action == 'decline':
        neg.status = 'declined'
        neg.updated_at = datetime.now(timezone.utc)
        neg.save()
        flash('Offer declined.', 'info')

    elif action == 'counter':
        try:
            counter_price = float(request.form.get('counter_price') or 0)
        except (ValueError, TypeError):
            flash('Invalid counter-offer price.', 'danger')
            return redirect(url_for('negotiation.inbox'))
        if counter_price <= 0:
            flash('Counter-offer price must be positive.', 'danger')
            return redirect(url_for('negotiation.inbox'))
        neg.counter_price = counter_price
        neg.status = 'countered'
        neg.updated_at = datetime.now(timezone.utc)
        neg.save()
        flash('Counter-offer sent.', 'success')
    else:
        flash('Invalid action.', 'danger')

    return redirect(url_for('negotiation.inbox'))
