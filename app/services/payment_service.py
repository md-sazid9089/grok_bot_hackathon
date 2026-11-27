"""
payment_service.py — Stripe payment flows for LaunchPad.

Flows:
  1. Investor → Business equity purchase (via Negotiation)
  2. Investor → LaunchPad boost / exposure fee ($20/week base, scales with users)
"""
import math
from datetime import datetime, timezone, timedelta
from flask import current_app
import stripe


def _validate_sandbox_keys():
    """Enforce Stripe test/sandbox mode only; reject live-mode credentials."""
    pub_key = (current_app.config.get('STRIPE_PUBLISHABLE_KEY') or '').strip()
    sec_key = (current_app.config.get('STRIPE_SECRET_KEY') or '').strip()

    if pub_key.startswith(('pk_live_', 'rk_live_')):
        raise ValueError('Live Stripe publishable keys are disabled; use a pk_test_ sandbox key.')
    if sec_key.startswith(('sk_live_', 'rk_live_')):
        raise ValueError('Live Stripe secret keys are disabled; use an sk_test_ sandbox key.')
    if not sec_key:
        raise RuntimeError('STRIPE_SECRET_KEY is not configured (set an sk_test_ sandbox key).')
    return sec_key


def _stripe():
    stripe.api_key = _validate_sandbox_keys()
    return stripe


def _sig_verification_error():
    """Return SignatureVerificationError across stripe SDK versions."""
    return getattr(stripe, 'SignatureVerificationError', None) or stripe.error.SignatureVerificationError


def _boost_price_cents(active_users: int) -> int:
    """$20/week base, scales: $20 × ceil(active_users / 100)."""
    multiplier = math.ceil(max(active_users, 1) / 100)
    return 2000 * multiplier  # cents


# ── Investment checkout (Negotiation accepted) ────────────────────────────────

def create_investment_checkout(negotiation, success_url: str, cancel_url: str) -> str:
    """
    Create a Stripe Checkout Session for an equity investment.
    Returns the Checkout Session URL.
    """
    s = _stripe()
    amount = negotiation.counter_price or negotiation.offered_price
    price_cents = int(round(float(amount) * 100))
    biz_name = negotiation.business.name

    session = s.checkout.Session.create(
        payment_method_types=['card'],
        line_items=[{
            'price_data': {
                'currency': 'usd',
                'product_data': {
                    'name': f'{biz_name} — {negotiation.equity_pct}% equity stake',
                },
                'unit_amount': price_cents,
            },
            'quantity': 1,
        }],
        mode='payment',
        success_url=success_url + '?session_id={CHECKOUT_SESSION_ID}',
        cancel_url=cancel_url,
        metadata={
            'negotiation_id': str(negotiation.id),
            'type': 'investment',
        },
    )
    return session.url


# ── Boost checkout (Business → LaunchPad) ────────────────────────────────────

def create_boost_checkout(business, success_url: str, cancel_url: str) -> str:
    """
    Create a Stripe Checkout Session for a business visibility boost.
    Returns the Checkout Session URL.
    """
    from app.models.user import User
    active_users = User.objects.count()
    price_cents = _boost_price_cents(active_users)
    multiplier = math.ceil(max(active_users, 1) / 100)

    s = _stripe()
    session = s.checkout.Session.create(
        payment_method_types=['card'],
        line_items=[{
            'price_data': {
                'currency': 'usd',
                'product_data': {
                    'name': f'{business.name} — 7-day featured placement (tier {multiplier})',
                },
                'unit_amount': price_cents,
            },
            'quantity': 1,
        }],
        mode='payment',
        success_url=success_url + '?session_id={CHECKOUT_SESSION_ID}',
        cancel_url=cancel_url,
        metadata={
            'business_id': str(business.id),
            'type': 'boost',
        },
    )
    return session.url


def _to_dict(obj) -> dict:
    """Convert a StripeObject (stripe>=5/17) or mapping to a plain dict."""
    if obj is None:
        return {}
    if hasattr(obj, 'to_dict_recursive'):
        return obj.to_dict_recursive()
    if hasattr(obj, 'to_dict'):
        return obj.to_dict()
    return dict(obj)


def verify_checkout_session(session_id: str) -> dict:
    """
    Verify a completed Stripe test Checkout Session by session_id and apply
    the corresponding confirmation idempotently (fallback if webhook lags).
    """
    if not session_id:
        raise ValueError('Missing Checkout session_id')

    s = _stripe()
    session = _to_dict(s.checkout.Session.retrieve(session_id))
    if session.get('livemode') is True:
        raise ValueError('Live-mode Stripe sessions are not permitted; test/sandbox mode only.')

    if session.get('payment_status') != 'paid':
        return {'confirmed': False, 'payment_status': session.get('payment_status')}

    metadata = session.get('metadata') or {}
    payment_intent = session.get('payment_intent', '')
    if metadata.get('type') == 'investment':
        _confirm_investment(metadata.get('negotiation_id'), payment_intent)
    elif metadata.get('type') == 'boost':
        _confirm_boost(metadata.get('business_id'), payment_intent)

    return {'confirmed': True, 'payment_status': 'paid', 'type': metadata.get('type')}


# ── Webhook handler ───────────────────────────────────────────────────────────

def handle_webhook(payload: bytes, sig_header: str):
    """
    Verify and process a Stripe webhook event (sandbox/test mode only).
    Called from the payments blueprint's /webhook route (CSRF-exempt).
    """
    s = _stripe()
    webhook_secret = (current_app.config.get('STRIPE_WEBHOOK_SECRET') or '').strip()
    if not webhook_secret:
        raise RuntimeError('STRIPE_WEBHOOK_SECRET is not configured.')

    sig_err = _sig_verification_error()
    try:
        event = _to_dict(s.Webhook.construct_event(payload, sig_header, webhook_secret))
    except sig_err:
        raise ValueError('Invalid webhook signature')

    if event.get('livemode') is True:
        raise ValueError('Live-mode Stripe webhook events are not permitted; test/sandbox mode only.')

    if event.get('type') == 'checkout.session.completed':
        session = _to_dict((event.get('data') or {}).get('object'))
        if session.get('livemode') is True:
            raise ValueError('Live-mode Stripe sessions are not permitted; test/sandbox mode only.')
        metadata = session.get('metadata') or {}
        payment_intent = session.get('payment_intent', '')

        if metadata.get('type') == 'investment':
            _confirm_investment(metadata.get('negotiation_id'), payment_intent)

        elif metadata.get('type') == 'boost':
            _confirm_boost(metadata.get('business_id'), payment_intent)

    return {'status': 'ok'}


def _confirm_investment(negotiation_id: str, payment_intent: str):
    from app.models.negotiation import Negotiation
    from app.models.funder import FunderInvestment

    neg = Negotiation.objects(id=negotiation_id).first()
    if not neg:
        current_app.logger.error('[payment] Negotiation %s not found', negotiation_id)
        return

    neg.status = 'paid'
    neg.stripe_payment_intent = payment_intent
    neg.updated_at = datetime.now(timezone.utc)
    neg.save()

    # Record in FunderInvestment
    existing = FunderInvestment.objects(funder=neg.funder, business=neg.business).first()
    if not existing:
        inv = FunderInvestment(
            funder=neg.funder,
            business=neg.business,
            investment_amount=neg.counter_price or neg.offered_price,
            equity_percentage=neg.equity_pct,
            investment_date=datetime.now(timezone.utc).date(),
            investment_type='equity',
            status='active',
            stripe_payment_intent=payment_intent,
        )
        inv.save()
    current_app.logger.info('[payment] Investment confirmed for negotiation %s', negotiation_id)


def _confirm_boost(business_id: str, payment_intent: str):
    from app.models.business import Business

    biz = Business.objects(id=business_id).first()
    if not biz:
        current_app.logger.error('[payment] Business %s not found for boost', business_id)
        return

    now = datetime.now(timezone.utc)
    current_until = biz.boosted_until
    if current_until and current_until.tzinfo is None:
        current_until = current_until.replace(tzinfo=timezone.utc)
    base = max(now, current_until) if current_until and current_until > now else now
    biz.boosted_until = base + timedelta(days=7)
    biz.updated_at = now
    biz.save()
    current_app.logger.info('[payment] Boost confirmed for business %s until %s', business_id, biz.boosted_until)
