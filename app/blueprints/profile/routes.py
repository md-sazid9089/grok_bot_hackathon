import os
from datetime import datetime, timezone
from flask import render_template, redirect, url_for, request, flash, current_app
from flask_login import login_required, current_user
from app.blueprints.profile import profile_bp


@profile_bp.route('/')
@login_required
def view():
    from app.models.business import Business
    businesses = []
    if not current_user.is_funder:
        businesses = list(Business.objects(owner=current_user).order_by('-updated_at'))
    return render_template('profile/profile.html', businesses=businesses)


@profile_bp.route('/edit', methods=['GET', 'POST'])
@login_required
def edit():
    if request.method == 'POST':
        first = request.form.get('first_name', '').strip()
        last = request.form.get('last_name', '').strip()
        if first:
            current_user.first_name = first
        if last:
            current_user.last_name = last

        current_user.phone = request.form.get('phone', '').strip() or None
        current_user.address_line1 = request.form.get('address_line1', '').strip() or None
        current_user.address_line2 = request.form.get('address_line2', '').strip() or None
        current_user.city = request.form.get('city', '').strip() or None
        current_user.state = request.form.get('state', '').strip() or None
        current_user.zip_code = request.form.get('zip_code', '').strip() or None
        current_user.country = request.form.get('country', '').strip() or None
        current_user.bio = request.form.get('bio', '').strip() or None

        # Social media links
        current_user.social_instagram = request.form.get('social_instagram', '').strip() or None
        current_user.social_linkedin = request.form.get('social_linkedin', '').strip() or None
        current_user.social_twitter = request.form.get('social_twitter', '').strip() or None
        current_user.social_tiktok = request.form.get('social_tiktok', '').strip() or None
        current_user.social_facebook = request.form.get('social_facebook', '').strip() or None
        current_user.social_website = request.form.get('social_website', '').strip() or None

        # Profile photo upload
        photo = request.files.get('profile_photo')
        if photo and photo.filename:
            allowed = current_app.config.get('ALLOWED_IMAGE_EXTENSIONS', {'jpg', 'jpeg', 'png', 'gif', 'webp'})
            ext = photo.filename.rsplit('.', 1)[-1].lower() if '.' in photo.filename else ''
            if ext in allowed:
                upload_folder = os.path.join(current_app.static_folder, 'profile_photos')
                os.makedirs(upload_folder, exist_ok=True)
                filename = f'user_{current_user.id}.{ext}'
                photo.save(os.path.join(upload_folder, filename))
                current_user.profile_photo_url = url_for('static', filename=f'profile_photos/{filename}')
            else:
                flash('Unsupported image format. Use JPG, PNG, GIF, or WebP.', 'warning')

        # Privacy settings — checkboxes are only present in POST when checked
        from app.models.user import UserSettings
        if not current_user.settings:
            current_user.settings = UserSettings()
        s = current_user.settings
        s.show_email_publicly = bool(request.form.get('show_email_publicly'))
        s.show_phone_publicly = bool(request.form.get('show_phone_publicly'))
        s.show_location_publicly = bool(request.form.get('show_location_publicly'))
        s.show_business_in_directory = bool(request.form.get('show_business_in_directory'))
        s.email_notifications = bool(request.form.get('email_notifications'))
        s.updated_at = datetime.now(timezone.utc)

        current_user.updated_at = datetime.now(timezone.utc)
        current_user.save()
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('profile.view'))
    return render_template('profile/edit_profile.html')
