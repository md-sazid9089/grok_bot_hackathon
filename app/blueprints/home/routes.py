from flask import render_template, redirect, url_for
from flask_login import login_required, current_user
from app.blueprints.home import home_bp
from app.helpers import business_only


@home_bp.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.is_funder:
            return redirect(url_for('funder.dashboard'))
        return redirect(url_for('home.dashboard'))
    return redirect(url_for('auth.login'))


@home_bp.route('/dashboard')
@login_required
@business_only
def dashboard():
    return render_template('home/dashboard.html')
