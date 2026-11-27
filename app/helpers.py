from functools import wraps
from flask import redirect, url_for, flash, abort
from flask_login import current_user


def require_active_business():
    """
    Returns the currently active Business for the logged-in user, or None.
    Flashes a warning and returns None if no active business is set.
    """
    if not current_user.active_business:
        flash('Please create or select a business first.', 'warning')
        return None
    from app.models.business import Business
    biz = current_user.active_business
    # Dereference and verify ownership
    if str(biz.owner.id) != str(current_user.id):
        flash('Business not found.', 'danger')
        return None
    return biz


def get_business_or_404(business_id, user):
    """Fetch a business by string ID, verifying ownership, or abort 404."""
    from app.models.business import Business
    biz = Business.objects(id=business_id).first()
    if not biz or str(biz.owner.id) != str(user.id):
        abort(404)
    return biz


def funder_required(f):
    """
    Decorator for routes that require a funder account.
    Redirects non-funders to the business dashboard.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login'))
        if not current_user.is_funder:
            flash('A funder account is required to view this page.', 'danger')
            return redirect(url_for('home.dashboard'))
        return f(*args, **kwargs)
    return decorated


def business_only(f):
    """
    Decorator that prevents funders from accessing business-owner routes.
    Redirects funders to their dashboard.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        if current_user.is_authenticated and current_user.is_funder:
            return redirect(url_for('funder.dashboard'))
        return f(*args, **kwargs)
    return decorated
