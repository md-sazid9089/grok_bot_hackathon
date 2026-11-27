"""
test_stripe_payments.py — Tests for Stripe test/sandbox checkout, webhook
verification, payment confirmation, and negotiation-to-payment workflow.
"""
import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from tests.conftest import make_business, make_user


def _login(client, email, password):
    return client.post(
        '/auth/login',
        data={'email': email, 'password': password},
        follow_redirects=True,
    )


def _make_funder(db_session, email='investor@example.com', password='Password1!'):
    from app.models.funder import FunderProfile

    user = make_user(db_session, email=email, password=password, is_funder=True)
    fp = FunderProfile(user=user, funder_type='vc', organization_name='Test Ventures')
    fp.save()
    return user, fp


def _sign_stripe_payload(payload_bytes: bytes, secret: str, timestamp: int | None = None) -> str:
    ts = timestamp or int(time.time())
    signed = f'{ts}.{payload_bytes.decode("utf-8")}'.encode('utf-8')
    sig = hmac.new(secret.encode('utf-8'), signed, hashlib.sha256).hexdigest()
    return f't={ts},v1={sig}'


class TestStripeSandboxGuards:

    def test_rejects_live_secret_key(self, app, app_ctx, monkeypatch):
        from app.services.payment_service import _validate_sandbox_keys

        monkeypatch.setitem(app.config, 'STRIPE_PUBLISHABLE_KEY', 'pk_test_123')
        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', 'sk_live_not_allowed')
        with pytest.raises(ValueError, match='Live Stripe secret keys are disabled'):
            _validate_sandbox_keys()

    def test_rejects_live_publishable_key(self, app, app_ctx, monkeypatch):
        from app.services.payment_service import _validate_sandbox_keys

        monkeypatch.setitem(app.config, 'STRIPE_PUBLISHABLE_KEY', 'pk_live_not_allowed')
        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', 'sk_test_123')
        with pytest.raises(ValueError, match='Live Stripe publishable keys are disabled'):
            _validate_sandbox_keys()

    def test_requires_secret_key(self, app, app_ctx, monkeypatch):
        from app.services.payment_service import _validate_sandbox_keys

        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', '')
        with pytest.raises(RuntimeError, match='STRIPE_SECRET_KEY'):
            _validate_sandbox_keys()

    def test_accepts_test_keys(self, app, app_ctx, monkeypatch):
        from app.services.payment_service import _validate_sandbox_keys

        monkeypatch.setitem(app.config, 'STRIPE_PUBLISHABLE_KEY', 'pk_test_valid')
        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', 'sk_test_valid')
        assert _validate_sandbox_keys() == 'sk_test_valid'


class TestStripeCheckoutAndWebhooks:

    def test_create_investment_checkout_uses_counter_price_when_present(
        self, app, db_session, app_ctx, monkeypatch
    ):
        import stripe
        from app.models.negotiation import Negotiation
        from app.services.payment_service import create_investment_checkout

        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', 'sk_test_sandbox')
        monkeypatch.setitem(app.config, 'STRIPE_PUBLISHABLE_KEY', 'pk_test_sandbox')

        owner = make_user(db_session, email='owner_co@example.com')
        biz = make_business(db_session, owner, name='Acme Robotics')
        _, fp = _make_funder(db_session, email='funder_co@example.com')

        neg = Negotiation(
            business=biz,
            funder=fp,
            equity_pct=10.0,
            offered_price=25000.0,
            counter_price=30000.0,
            status='accepted',
        )
        neg.save()

        captured = {}

        def fake_create(**kwargs):
            captured.update(kwargs)
            return SimpleNamespace(url='https://checkout.stripe.com/c/pay/cs_test_123')

        monkeypatch.setattr(stripe.checkout.Session, 'create', fake_create)

        url = create_investment_checkout(
            neg,
            success_url='http://localhost:5000/payments/success/investment/1',
            cancel_url='http://localhost:5000/negotiation/my-offers',
        )
        assert url == 'https://checkout.stripe.com/c/pay/cs_test_123'
        assert captured['mode'] == 'payment'
        assert captured['line_items'][0]['price_data']['unit_amount'] == 3000000
        assert captured['metadata'] == {'negotiation_id': str(neg.id), 'type': 'investment'}
        assert '{CHECKOUT_SESSION_ID}' in captured['success_url']

    def test_create_boost_checkout_scales_with_users(self, app, db_session, app_ctx, monkeypatch):
        import stripe
        from app.services.payment_service import _boost_price_cents, create_boost_checkout

        assert _boost_price_cents(1) == 2000
        assert _boost_price_cents(100) == 2000
        assert _boost_price_cents(101) == 4000

        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', 'sk_test_sandbox')
        owner = make_user(db_session, email='boost_owner@example.com')
        biz = make_business(db_session, owner, name='BoostCo')

        captured = {}

        def fake_create(**kwargs):
            captured.update(kwargs)
            return SimpleNamespace(url='https://checkout.stripe.com/c/pay/cs_test_boost')

        monkeypatch.setattr(stripe.checkout.Session, 'create', fake_create)

        url = create_boost_checkout(
            biz,
            success_url='http://localhost:5000/payments/success/boost/1',
            cancel_url='http://localhost:5000/businesses/list',
        )
        assert url.endswith('cs_test_boost')
        assert captured['line_items'][0]['price_data']['unit_amount'] == 2000
        assert captured['metadata'] == {'business_id': str(biz.id), 'type': 'boost'}

    def test_webhook_rejects_invalid_signature(self, app, client, monkeypatch):
        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', 'sk_test_sandbox')
        monkeypatch.setitem(app.config, 'STRIPE_WEBHOOK_SECRET', 'whsec_test_secret')

        resp = client.post(
            '/payments/webhook',
            data=json.dumps({'id': 'evt_test_1', 'type': 'checkout.session.completed'}),
            headers={'Stripe-Signature': 't=123,v1=bad_signature'},
            content_type='application/json',
        )
        assert resp.status_code == 400

    def test_webhook_rejects_livemode_event(self, app, client, monkeypatch):
        secret = 'whsec_test_secret'
        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', 'sk_test_sandbox')
        monkeypatch.setitem(app.config, 'STRIPE_WEBHOOK_SECRET', secret)

        payload = json.dumps({
            'id': 'evt_live_1',
            'object': 'event',
            'livemode': True,
            'type': 'checkout.session.completed',
            'data': {'object': {'id': 'cs_live_1', 'metadata': {}}},
        }).encode('utf-8')
        sig = _sign_stripe_payload(payload, secret)

        resp = client.post(
            '/payments/webhook',
            data=payload,
            headers={'Stripe-Signature': sig},
            content_type='application/json',
        )
        assert resp.status_code == 400
        assert 'Live-mode' in resp.get_json()['error']

    def test_webhook_confirms_investment_idempotently(self, app, client, db_session, monkeypatch):
        from app.models.funder import FunderInvestment
        from app.models.negotiation import Negotiation

        secret = 'whsec_test_secret'
        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', 'sk_test_sandbox')
        monkeypatch.setitem(app.config, 'STRIPE_WEBHOOK_SECRET', secret)

        owner = make_user(db_session, email='wh_owner@example.com')
        biz = make_business(db_session, owner, name='Webhook Biz')
        _, fp = _make_funder(db_session, email='wh_funder@example.com')

        neg = Negotiation(
            business=biz,
            funder=fp,
            equity_pct=12.5,
            offered_price=50000.0,
            status='accepted',
        )
        neg.save()

        payload = json.dumps({
            'id': 'evt_test_inv',
            'object': 'event',
            'livemode': False,
            'type': 'checkout.session.completed',
            'data': {
                'object': {
                    'id': 'cs_test_inv',
                    'livemode': False,
                    'payment_intent': 'pi_test_inv_123',
                    'metadata': {
                        'type': 'investment',
                        'negotiation_id': str(neg.id),
                    },
                }
            },
        }).encode('utf-8')
        sig = _sign_stripe_payload(payload, secret)

        resp1 = client.post(
            '/payments/webhook',
            data=payload,
            headers={'Stripe-Signature': sig},
            content_type='application/json',
        )
        assert resp1.status_code == 200
        assert resp1.get_json()['status'] == 'ok'

        # Replay webhook to verify idempotency
        resp2 = client.post(
            '/payments/webhook',
            data=payload,
            headers={'Stripe-Signature': sig},
            content_type='application/json',
        )
        assert resp2.status_code == 200

        updated_neg = Negotiation.objects(id=neg.id).first()
        assert updated_neg.status == 'paid'
        assert updated_neg.stripe_payment_intent == 'pi_test_inv_123'

        investments = list(FunderInvestment.objects(funder=fp, business=biz))
        assert len(investments) == 1
        assert investments[0].investment_amount == 50000.0
        assert investments[0].equity_percentage == 12.5
        assert investments[0].stripe_payment_intent == 'pi_test_inv_123'

    def test_webhook_confirms_business_boost(self, app, client, db_session, monkeypatch):
        from app.models.business import Business

        secret = 'whsec_test_secret'
        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', 'sk_test_sandbox')
        monkeypatch.setitem(app.config, 'STRIPE_WEBHOOK_SECRET', secret)

        owner = make_user(db_session, email='wh_boost_owner@example.com')
        biz = make_business(db_session, owner, name='Boost Target')

        payload = json.dumps({
            'id': 'evt_test_boost',
            'object': 'event',
            'livemode': False,
            'type': 'checkout.session.completed',
            'data': {
                'object': {
                    'id': 'cs_test_boost',
                    'livemode': False,
                    'payment_intent': 'pi_test_boost_123',
                    'metadata': {
                        'type': 'boost',
                        'business_id': str(biz.id),
                    },
                }
            },
        }).encode('utf-8')
        sig = _sign_stripe_payload(payload, secret)

        resp = client.post(
            '/payments/webhook',
            data=payload,
            headers={'Stripe-Signature': sig},
            content_type='application/json',
        )
        assert resp.status_code == 200

        refreshed = Business.objects(id=biz.id).first()
        assert refreshed.boosted_until is not None
        boosted_until = refreshed.boosted_until
        if boosted_until.tzinfo is None:
            boosted_until = boosted_until.replace(tzinfo=timezone.utc)
        assert boosted_until > datetime.now(timezone.utc) + timedelta(days=6)

    def test_verify_checkout_session_confirms_paid_test_session(
        self, app, client, db_session, monkeypatch
    ):
        import stripe
        from app.models.negotiation import Negotiation

        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', 'sk_test_sandbox')
        owner = make_user(db_session, email='ver_owner@example.com')
        biz = make_business(db_session, owner, name='Verify Biz')
        _, fp = _make_funder(db_session, email='ver_funder@example.com', password='Pass123!')

        neg = Negotiation(
            business=biz,
            funder=fp,
            equity_pct=5.0,
            offered_price=15000.0,
            status='accepted',
        )
        neg.save()

        def fake_retrieve(session_id):
            return {
                'id': session_id,
                'livemode': False,
                'payment_status': 'paid',
                'payment_intent': 'pi_test_verified',
                'metadata': {'type': 'investment', 'negotiation_id': str(neg.id)},
            }

        monkeypatch.setattr(stripe.checkout.Session, 'retrieve', fake_retrieve)

        _login(client, 'ver_funder@example.com', 'Pass123!')
        resp = client.get(f'/payments/success/investment/{neg.id}?session_id=cs_test_verified')
        assert resp.status_code == 200

        refreshed = Negotiation.objects(id=neg.id).first()
        assert refreshed.status == 'paid'
        assert refreshed.stripe_payment_intent == 'pi_test_verified'

    def test_checkout_investment_route_redirects_to_stripe(self, app, client, db_session, monkeypatch):
        import stripe
        from app.models.negotiation import Negotiation

        monkeypatch.setitem(app.config, 'STRIPE_SECRET_KEY', 'sk_test_sandbox')
        owner = make_user(db_session, email='route_owner@example.com')
        biz = make_business(db_session, owner, name='Route Biz')
        _, fp = _make_funder(db_session, email='route_funder@example.com', password='Pass123!')

        neg = Negotiation(
            business=biz,
            funder=fp,
            equity_pct=8.0,
            offered_price=20000.0,
            status='accepted',
        )
        neg.save()

        monkeypatch.setattr(
            stripe.checkout.Session,
            'create',
            lambda **kwargs: SimpleNamespace(url='https://checkout.stripe.com/c/pay/cs_test_route'),
        )

        _login(client, 'route_funder@example.com', 'Pass123!')
        resp = client.get(f'/payments/checkout/investment/{neg.id}', follow_redirects=False)
        assert resp.status_code == 302
        assert resp.headers['Location'] == 'https://checkout.stripe.com/c/pay/cs_test_route'
