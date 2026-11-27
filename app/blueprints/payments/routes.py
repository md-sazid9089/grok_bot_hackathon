from flask import request, redirect, url_for, flash, render_template, current_app, jsonify
from flask_login import login_required, current_user
from app.blueprints.payments import payments_bp
from app.helpers import funder_required
from app.extensions import csrf
import secrets


# ── Investment checkout ───────────────────────────────────────────────────────

@payments_bp.route('/checkout/investment/<neg_id>')
@login_required
@funder_required
def checkout_investment(neg_id):
    from app.models.negotiation import Negotiation
    from app.services.payment_service import create_investment_checkout

    fp = current_user.funder_profile
    if not fp:
        flash('Investment profile not found.', 'warning')
        return redirect(url_for('funder.profile'))

    neg = Negotiation.objects(id=neg_id, funder=fp).first()
    if not neg or neg.status not in ('accepted',):
        flash('Offer not found or not in accepted state.', 'warning')
        return redirect(url_for('negotiation.my_offers'))

    try:
        success_url = url_for('payments.investment_success', neg_id=neg_id, _external=True)
        cancel_url = url_for('negotiation.my_offers', _external=True)
        checkout_url = create_investment_checkout(neg, success_url, cancel_url)
        return redirect(checkout_url)
    except Exception as exc:
        current_app.logger.exception('Stripe checkout failed: %s', exc)
        flash('Payment setup failed. Please try again.', 'danger')
        return redirect(url_for('negotiation.my_offers'))


@payments_bp.route('/success/investment/<neg_id>')
@login_required
@funder_required
def investment_success(neg_id):
    from app.models.negotiation import Negotiation
    session_id = request.args.get('session_id', '').strip()
    if session_id and current_app.config.get('STRIPE_SECRET_KEY'):
        try:
            from app.services.payment_service import verify_checkout_session
            verify_checkout_session(session_id)
        except Exception as exc:
            current_app.logger.warning('[payment] Session verification skipped: %s', exc)
    neg = Negotiation.objects(id=neg_id).first()
    return render_template('payments/investment_success.html', neg=neg)


# ── Boost checkout ────────────────────────────────────────────────────────────

@payments_bp.route('/checkout/boost/<business_id>')
@login_required
def checkout_boost(business_id):
    from app.models.business import Business
    from app.services.payment_service import create_boost_checkout

    biz = Business.objects(id=business_id, owner=current_user).first()
    if not biz:
        flash('Business not found.', 'warning')
        return redirect(url_for('businesses.list_businesses'))

    try:
        success_url = url_for('payments.boost_success', business_id=business_id, _external=True)
        cancel_url = url_for('businesses.list_businesses', _external=True)
        checkout_url = create_boost_checkout(biz, success_url, cancel_url)
        return redirect(checkout_url)
    except Exception as exc:
        current_app.logger.exception('Stripe boost checkout failed: %s', exc)
        flash('Boost payment setup failed. Please try again.', 'danger')
        return redirect(url_for('businesses.list_businesses'))


@payments_bp.route('/success/boost/<business_id>')
@login_required
def boost_success(business_id):
    from app.models.business import Business
    session_id = request.args.get('session_id', '').strip()
    if session_id and current_app.config.get('STRIPE_SECRET_KEY'):
        try:
            from app.services.payment_service import verify_checkout_session
            verify_checkout_session(session_id)
        except Exception as exc:
            current_app.logger.warning('[payment] Boost session verification skipped: %s', exc)
    biz = Business.objects(id=business_id, owner=current_user).first()
    return render_template('payments/boost_success.html', biz=biz)


# ── Admin investor bypass ─────────────────────────────────────────────────────

@payments_bp.route('/admin/investment/<neg_id>', methods=['POST'])
@login_required
@funder_required
def admin_free_investment(neg_id):
    """
    Admin investors can mark an accepted negotiation as paid without going
    through Stripe or Solana. Only available when current_user.is_admin_investor.
    """
    if not getattr(current_user, 'is_admin_investor', False):
        flash('Admin investor access required.', 'danger')
        return redirect(url_for('negotiation.my_offers'))

    from app.models.negotiation import Negotiation
    from app.models.funder import FunderInvestment
    from datetime import datetime, timezone

    fp = current_user.funder_profile
    neg = Negotiation.objects(id=neg_id, funder=fp).first()
    if not neg or neg.status not in ('accepted',):
        flash('Offer not found or not in accepted state.', 'warning')
        return redirect(url_for('negotiation.my_offers'))

    neg.status = 'paid'
    neg.stripe_payment_intent = 'admin_bypass'
    neg.save()

    inv = FunderInvestment(
        funder=fp,
        business=neg.business,
        investment_type='equity',
        investment_amount=float(neg.offered_price or neg.counter_price or 0),
        status='active',
        notes='Admin investor — payment bypassed',
    )
    inv.save()

    flash(f'Investment in {neg.business.name} confirmed (admin bypass).', 'success')
    return redirect(url_for('payments.investment_success', neg_id=neg_id))


# ── Solana Pay — Investment ───────────────────────────────────────────────────

@payments_bp.route('/solana/investment/<neg_id>')
@login_required
@funder_required
def solana_investment(neg_id):
    """Show QR code + pay URL for a Solana Pay investment."""
    from app.models.negotiation import Negotiation
    from app.services.solana_service import generate_payment_request

    fp = current_user.funder_profile
    neg = Negotiation.objects(id=neg_id, funder=fp).first()
    if not neg or neg.status not in ('accepted',):
        flash('Offer not found or not in accepted state.', 'warning')
        return redirect(url_for('negotiation.my_offers'))

    amount_usd = float(neg.offered_price or neg.counter_price or 0)
    label = f'LaunchPad Equity — {neg.business.name if neg.business else ""}'
    message = f'Equity purchase {neg_id}'

    # Reuse stored reference if we already generated one (idempotent)
    reference = neg.solana_reference if hasattr(neg, 'solana_reference') and neg.solana_reference else None
    info = generate_payment_request(
        amount_usd=amount_usd,
        label=label,
        message=message,
        reference_key=reference,
        memo=neg_id,
    )

    # Persist the reference so we can match the on-chain tx later
    if not reference:
        try:
            neg.solana_reference = info['reference']
            neg.save()
        except Exception:
            pass

    return render_template(
        'payments/solana_investment.html',
        neg=neg,
        info=info,
        amount_usd=amount_usd,
    )


@payments_bp.route('/solana/investment/<neg_id>/poll')
@login_required
@funder_required
def solana_investment_poll(neg_id):
    """AJAX endpoint — returns {confirmed: bool, tx: str|null}."""
    from app.models.negotiation import Negotiation
    from app.services.solana_service import check_payment_confirmed_once, confirm_solana_investment

    fp = current_user.funder_profile
    neg = Negotiation.objects(id=neg_id, funder=fp).first()
    if not neg:
        return jsonify({'error': 'not found'}), 404

    if neg.status == 'paid':
        return jsonify({'confirmed': True, 'tx': neg.stripe_payment_intent})

    reference = getattr(neg, 'solana_reference', None) or ''
    amount_usd = float(neg.offered_price or neg.counter_price or 0)

    from app.services.solana_service import _usd_to_sol
    expected_sol = _usd_to_sol(amount_usd)

    tx_sig = check_payment_confirmed_once(reference, expected_sol=expected_sol)
    if tx_sig:
        try:
            confirm_solana_investment(neg_id, tx_sig)
        except Exception as exc:
            current_app.logger.exception('[solana] confirm error: %s', exc)
        return jsonify({'confirmed': True, 'tx': tx_sig})

    return jsonify({'confirmed': False, 'tx': None})


# ── Solana Pay — Boost ────────────────────────────────────────────────────────

@payments_bp.route('/solana/boost/<business_id>')
@login_required
def solana_boost(business_id):
    """Show Solana Pay QR for a business boost."""
    from app.models.business import Business
    from app.services.solana_service import generate_payment_request

    biz = Business.objects(id=business_id, owner=current_user).first()
    if not biz:
        flash('Business not found.', 'warning')
        return redirect(url_for('businesses.list_businesses'))

    info = generate_payment_request(
        amount_usd=20.0,
        label=f'LaunchPad Boost — {biz.name}',
        message='7-day visibility boost',
        memo=str(business_id),
    )

    return render_template(
        'payments/solana_boost.html',
        biz=biz,
        info=info,
    )


@payments_bp.route('/solana/boost/<business_id>/poll')
@login_required
def solana_boost_poll(business_id):
    """AJAX endpoint — returns {confirmed: bool}."""
    from app.models.business import Business
    from app.services.solana_service import check_payment_confirmed_once, confirm_solana_boost, _usd_to_sol

    biz = Business.objects(id=business_id, owner=current_user).first()
    if not biz:
        return jsonify({'error': 'not found'}), 404

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    if biz.boosted_until and biz.boosted_until > now:
        return jsonify({'confirmed': True})

    # reference = business_id used as memo in generate_payment_request
    tx_sig = check_payment_confirmed_once(str(business_id), expected_sol=_usd_to_sol(20.0))
    if tx_sig:
        try:
            confirm_solana_boost(business_id, tx_sig)
        except Exception as exc:
            current_app.logger.exception('[solana] boost confirm error: %s', exc)
        return jsonify({'confirmed': True})

    return jsonify({'confirmed': False})


# ── Stripe webhook (CSRF-exempt) ──────────────────────────────────────────────

@payments_bp.route('/webhook', methods=['POST'])
@csrf.exempt
def stripe_webhook():
    payload = request.get_data()
    sig_header = request.headers.get('Stripe-Signature', '')

    try:
        from app.services.payment_service import handle_webhook
        result = handle_webhook(payload, sig_header)
        return jsonify(result), 200
    except ValueError as exc:
        current_app.logger.warning('[webhook] Invalid signature: %s', exc)
        return jsonify({'error': str(exc)}), 400
    except Exception as exc:
        current_app.logger.exception('[webhook] Error: %s', exc)
        return jsonify({'error': 'Internal error'}), 500
