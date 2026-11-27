"""
Solana Pay service — full implementation with Shadow fallback.

Flow:
  1. generate_payment_request()  → builds a Solana Pay URL + QR code data URI
  2. Payer scans QR with Phantom / any Solana Pay wallet, confirms the tx on-chain
  3. poll_payment_confirmed()     → checks Solana RPC for a confirmed tx whose
                                   memo matches the reference key we embedded
  4. confirm_solana_investment()  → marks Negotiation paid and records the
                                   FunderInvestment, same as Stripe webhook does

Shadow mode: we store the reference key on the Negotiation document and the
payment route polls (or receives a callback) to confirm before unlocking.
"""

from __future__ import annotations

import base64
import io
import json
import secrets
import time
import urllib.parse
from typing import Optional

import requests
from flask import current_app


# ── Helpers ────────────────────────────────────────────────────────────────────

def _rpc_url() -> str:
    return current_app.config.get('SOLANA_RPC_URL', 'https://api.mainnet-beta.solana.com')


def _wallet() -> str:
    addr = current_app.config.get('SOLANA_WALLET_ADDRESS', '')
    if not addr:
        raise RuntimeError('SOLANA_WALLET_ADDRESS is not configured.')
    return addr


def _lamports_to_sol(lamports: int) -> float:
    return lamports / 1_000_000_000


def _sol_to_lamports(sol: float) -> int:
    return int(sol * 1_000_000_000)


def _usd_to_sol(usd: float) -> float:
    """
    Convert USD → SOL using the CoinGecko public price API.
    Falls back to a cached last-known price if the call fails.
    """
    try:
        resp = requests.get(
            'https://api.coingecko.com/api/v3/simple/price',
            params={'ids': 'solana', 'vs_currencies': 'usd'},
            timeout=5,
        )
        resp.raise_for_status()
        sol_usd = resp.json()['solana']['usd']
        return round(usd / sol_usd, 6)
    except Exception:
        # Fallback: $150/SOL (stale — acceptable for demo)
        return round(usd / 150, 6)


# ── QR code helper ─────────────────────────────────────────────────────────────

def _qr_data_uri(data: str) -> str:
    """Return a PNG data URI for *data* using the qrcode library if available,
    otherwise fall back to a URL-encoded SVG placeholder."""
    try:
        import qrcode  # type: ignore
        from qrcode.image.svg import SvgPathImage  # type: ignore

        img = qrcode.make(data)
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        b64 = base64.b64encode(buf.getvalue()).decode()
        return f'data:image/png;base64,{b64}'
    except ImportError:
        # qrcode not installed — return SVG placeholder
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            '<rect width="100" height="100" fill="#f0f0f0"/>'
            '<text x="50" y="55" text-anchor="middle" font-size="10" fill="#666">QR</text>'
            '</svg>'
        )
        b64 = base64.b64encode(svg.encode()).decode()
        return f'data:image/svg+xml;base64,{b64}'


# ── Solana Pay URL builder ─────────────────────────────────────────────────────

def generate_payment_request(
    amount_usd: float,
    label: str,
    message: str,
    reference_key: Optional[str] = None,
    memo: Optional[str] = None,
) -> dict:
    """
    Build a Solana Pay payment request.

    Returns:
        {
          'reference':  str,          # opaque key stored on Negotiation
          'sol_amount': float,        # SOL equivalent
          'pay_url':    str,          # solana:<wallet>?amount=…&reference=…
          'qr_uri':     str,          # data: URI (PNG or SVG)
        }
    """
    wallet = _wallet()
    sol_amount = _usd_to_sol(amount_usd)
    reference = reference_key or secrets.token_urlsafe(16)

    params: dict[str, str] = {
        'amount': str(sol_amount),
        'label': label,
        'message': message,
        'reference': reference,
    }
    if memo:
        params['memo'] = memo

    pay_url = f'solana:{wallet}?' + urllib.parse.urlencode(params)
    qr_uri = _qr_data_uri(pay_url)

    return {
        'reference': reference,
        'sol_amount': sol_amount,
        'pay_url': pay_url,
        'qr_uri': qr_uri,
    }


# ── Transaction verification ───────────────────────────────────────────────────

def _rpc_post(method: str, params: list) -> dict:
    payload = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}
    resp = requests.post(_rpc_url(), json=payload, timeout=10)
    resp.raise_for_status()
    return resp.json()


def get_signatures_for_address(address: str, limit: int = 20) -> list[dict]:
    """Return recent confirmed signatures for *address*."""
    result = _rpc_post(
        'getSignaturesForAddress',
        [address, {'limit': limit, 'commitment': 'confirmed'}],
    )
    return result.get('result') or []


def get_transaction(signature: str) -> Optional[dict]:
    """Fetch a full transaction by signature."""
    result = _rpc_post(
        'getTransaction',
        [signature, {'encoding': 'jsonParsed', 'commitment': 'confirmed', 'maxSupportedTransactionVersion': 0}],
    )
    return result.get('result')


def poll_payment_confirmed(
    reference: str,
    recipient_wallet: Optional[str] = None,
    expected_sol: Optional[float] = None,
    timeout_seconds: int = 300,
    poll_interval: int = 5,
) -> Optional[str]:
    """
    Poll the Solana RPC until a confirmed transaction is found that:
      - has *reference* in its memo field, OR
      - transfers *expected_sol* to *recipient_wallet*

    Returns the transaction signature string on success, None on timeout.

    NOTE: In production call this in a background worker, not in a request
    thread, to avoid holding a connection open.
    """
    wallet = recipient_wallet or _wallet()
    deadline = time.time() + timeout_seconds

    while time.time() < deadline:
        try:
            sigs = get_signatures_for_address(wallet, limit=10)
            for sig_info in sigs:
                if sig_info.get('err'):
                    continue
                sig = sig_info['signature']
                tx = get_transaction(sig)
                if tx and _tx_matches(tx, reference, wallet, expected_sol):
                    return sig
        except Exception as exc:
            current_app.logger.warning('[solana] poll error: %s', exc)

        time.sleep(poll_interval)

    return None


def _tx_matches(tx: dict, reference: str, wallet: str, expected_sol: Optional[float]) -> bool:
    """Return True if *tx* looks like the payment we're waiting for."""
    try:
        meta = tx.get('meta') or {}
        if meta.get('err'):
            return False

        # Check memo program logs for our reference key
        log_messages: list[str] = meta.get('logMessages') or []
        for log in log_messages:
            if reference in log:
                return True

        # Also check inner instructions for Memo program output
        msg = (tx.get('transaction') or {}).get('message') or {}
        for instr in (msg.get('instructions') or []):
            parsed = instr.get('parsed')
            if isinstance(parsed, str) and reference in parsed:
                return True

        # Fallback: check SOL balance change for recipient wallet
        if expected_sol is not None:
            accounts = msg.get('accountKeys') or []
            wallet_idx = next(
                (i for i, a in enumerate(accounts) if (a.get('pubkey') if isinstance(a, dict) else a) == wallet),
                None,
            )
            if wallet_idx is not None:
                pre = (meta.get('preBalances') or [])[wallet_idx] if wallet_idx < len(meta.get('preBalances') or []) else 0
                post = (meta.get('postBalances') or [])[wallet_idx] if wallet_idx < len(meta.get('postBalances') or []) else 0
                received_sol = _lamports_to_sol(post - pre)
                # Allow 1% tolerance for fees
                if received_sol >= expected_sol * 0.99:
                    return True
    except Exception:
        pass
    return False


def check_payment_confirmed_once(reference: str, recipient_wallet: Optional[str] = None, expected_sol: Optional[float] = None) -> Optional[str]:
    """
    Single (non-blocking) check — use this in a polling AJAX route.
    Returns tx signature if found, else None.
    """
    wallet = recipient_wallet or _wallet()
    try:
        sigs = get_signatures_for_address(wallet, limit=20)
        for sig_info in sigs:
            if sig_info.get('err'):
                continue
            sig = sig_info['signature']
            tx = get_transaction(sig)
            if tx and _tx_matches(tx, reference, wallet, expected_sol):
                return sig
    except Exception as exc:
        current_app.logger.warning('[solana] check error: %s', exc)
    return None


# ── Business logic helpers ─────────────────────────────────────────────────────

def confirm_solana_investment(neg_id: str, tx_signature: str) -> None:
    """
    Mark a Negotiation as paid via Solana and create a FunderInvestment record.
    Mirrors payment_service._confirm_investment() for Stripe.
    """
    from datetime import datetime, timezone
    from app.models.negotiation import Negotiation
    from app.models.funder import FunderInvestment

    neg = Negotiation.objects(id=neg_id).first()
    if not neg:
        raise ValueError(f'Negotiation {neg_id} not found')
    if neg.status == 'paid':
        return  # idempotent

    neg.status = 'paid'
    neg.stripe_payment_intent = f'solana:{tx_signature}'  # reuse field for tx id
    neg.save()

    inv = FunderInvestment(
        funder=neg.funder,
        business=neg.business,
        investment_type='equity',
        investment_amount=float(neg.offered_price or neg.counter_price or 0),
        status='active',
        notes=f'Solana Pay — tx {tx_signature}',
    )
    inv.save()


def confirm_solana_boost(business_id: str, tx_signature: str) -> None:
    """
    Extend/set Business.boosted_until by 7 days for a Solana-paid boost.
    Mirrors payment_service._confirm_boost() for Stripe.
    """
    from datetime import datetime, timezone, timedelta
    from app.models.business import Business

    biz = Business.objects(id=business_id).first()
    if not biz:
        raise ValueError(f'Business {business_id} not found')

    now = datetime.now(timezone.utc)
    base = biz.boosted_until if (biz.boosted_until and biz.boosted_until > now) else now
    biz.boosted_until = base + timedelta(days=7)
    biz.save()
