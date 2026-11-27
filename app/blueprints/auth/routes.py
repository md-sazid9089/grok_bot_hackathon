from flask import render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from app.blueprints.auth import auth_bp
from app.blueprints.auth.forms import LoginForm, SignupForm
from app.models.user import User, UserSettings


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('funder.dashboard') if current_user.is_funder else url_for('home.dashboard'))

    form = LoginForm()
    signup_form = SignupForm()

    if form.validate_on_submit():
        user = User.objects(email=form.email.data.lower()).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember_me.data)
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            return redirect(url_for('funder.dashboard') if user.is_funder else url_for('home.dashboard'))
        flash('Invalid email or password.', 'danger')

    return render_template('login.html', form=form, signup_form=signup_form)


@auth_bp.route('/signup', methods=['POST'])
def signup():
    form = SignupForm()
    login_form = LoginForm()

    if form.validate_on_submit():
        is_funder = form.account_type.data == 'funder'
        user = User(
            email=form.email.data.lower(),
            first_name=form.first_name.data.strip(),
            last_name=form.last_name.data.strip(),
            is_funder=is_funder,
            is_verified=True,
            settings=UserSettings(),
        )
        user.set_password(form.password.data)
        user.save()

        if is_funder:
            from app.models.funder import FunderProfile
            funder_profile = FunderProfile(user=user, funder_type='other')
            funder_profile.save()

        login_user(user)
        if is_funder:
            flash('Welcome to LaunchPad! Complete your investor profile to get started.', 'success')
            return redirect(url_for('funder.profile'))
        flash("Welcome to LaunchPad! Let's set up your first business.", 'success')
        return redirect(url_for('businesses.create'))

    return render_template('login.html', form=login_form, signup_form=form, show_signup=True)


@auth_bp.route('/onboarding', methods=['GET', 'POST'])
@login_required
def onboarding():
    if request.method == 'POST':
        account_type = request.form.get('account_type', 'business')
        is_funder = account_type == 'funder'

        if is_funder and not current_user.is_funder:
            current_user.is_funder = True
            current_user.save()
            from app.models.funder import FunderProfile
            if not current_user.funder_profile:
                FunderProfile(user=current_user, funder_type='other').save()
            flash('Welcome! Complete your investor profile to get started.', 'success')
            return redirect(url_for('funder.profile'))

        flash("Let's set up your first business.", 'success')
        return redirect(url_for('businesses.create'))

    return render_template('auth/onboarding.html')


@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    flash('You have been signed out.', 'info')
    return redirect(url_for('auth.login'))
