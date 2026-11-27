from flask import render_template, redirect, url_for, flash, request, jsonify, send_file, current_app
from flask_login import login_required, current_user
from app.blueprints.branding import branding_bp
from app.helpers import business_only, require_active_business
import io


@branding_bp.route('/logo')
@login_required
@business_only
def logo():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))

    from app.services.logo_service import get_current_logo, STYLES, _get_sector_palette
    current_logo = get_current_logo(biz)
    default_palette = _get_sector_palette(biz)
    return render_template(
        'branding/logo.html',
        biz=biz,
        logo=current_logo,
        styles=STYLES,
        default_palette=default_palette,
    )


@branding_bp.route('/logo/generate', methods=['POST'])
@login_required
@business_only
def logo_generate():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))

    import re
    from app.services.logo_service import generate_logo, STYLES, _get_sector_palette

    style = request.form.get('style', 'badge')
    if style not in STYLES:
        style = 'badge'

    _hex_re = re.compile(r'^#[0-9A-Fa-f]{6}$')
    cp = request.form.get('color_primary', '').strip()
    ca = request.form.get('color_accent', '').strip()
    cb = request.form.get('color_bg', '').strip()
    palette = (cp, ca, cb) if (_hex_re.match(cp) and _hex_re.match(ca) and _hex_re.match(cb)) else None

    try:
        generate_logo(biz, style=style, palette=palette)
        flash('New logo generated!', 'success')
    except Exception as e:
        current_app.logger.error(f'Logo generation failed: {e}')
        flash(f'Logo generation failed: {e}', 'danger')

    return redirect(url_for('branding.logo'))


@branding_bp.route('/logo/download')
@login_required
@business_only
def logo_download():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))

    from app.services.logo_service import get_current_logo
    current_logo = get_current_logo(biz)
    if not current_logo:
        flash('No logo to download yet.', 'warning')
        return redirect(url_for('branding.logo'))

    import os
    safe_name = ''.join(c for c in biz.name if c.isalnum() or c in ' _-').strip().replace(' ', '_')
    file_url = current_logo.file_url

    if '/static/logos/' in file_url:
        filename = file_url.split('/static/logos/')[-1].split('?')[0]
        filepath = os.path.join(current_app.root_path, 'static', 'logos', filename)
        if os.path.exists(filepath):
            return send_file(filepath, mimetype='image/png', as_attachment=True,
                             download_name=f'{safe_name}_logo.png')
        flash('Logo file not found locally.', 'danger')
        return redirect(url_for('branding.logo'))

    import requests as req
    try:
        r = req.get(file_url, timeout=10)
        r.raise_for_status()
        buf = io.BytesIO(r.content)
        return send_file(buf, mimetype='image/png', as_attachment=True,
                         download_name=f'{safe_name}_logo.png')
    except Exception:
        flash('Could not download logo.', 'danger')
        return redirect(url_for('branding.logo'))


# ── NAMING ────────────────────────────────────────────────────────────────────

@branding_bp.route('/naming')
@login_required
@business_only
def naming():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))

    from app.services.naming_service import get_current_names
    names = get_current_names(biz)
    return render_template('branding/naming.html', biz=biz, names=names)


@branding_bp.route('/naming/generate', methods=['POST'])
@login_required
@business_only
def naming_generate():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))

    try:
        from app.services.naming_service import generate_names
        names = generate_names(biz)
        flash(f'Generated {len(names)} new name suggestions.', 'success')
    except Exception as e:
        current_app.logger.error(f'Naming generation failed: {e}')
        flash(f'Name generation failed: {e}', 'danger')

    return redirect(url_for('branding.naming'))


@branding_bp.route('/naming/favorite/<name_id>', methods=['POST'])
@login_required
@business_only
def naming_favorite(name_id):
    from app.models.business import Business
    biz_ids = [str(b.id) for b in Business.objects(owner=current_user)]
    from app.services.naming_service import toggle_favorite
    name = toggle_favorite(name_id, biz_ids)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'ok': bool(name), 'is_favorite': name.is_favorite if name else False})
    return redirect(url_for('branding.naming'))


# ── ADVERTISING ───────────────────────────────────────────────────────────────

@branding_bp.route('/advertising')
@login_required
@business_only
def advertising():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))

    from app.services.advertising_service import get_current_tactics
    tactics = get_current_tactics(biz)
    return render_template('branding/advertising.html', biz=biz, tactics=tactics)


@branding_bp.route('/advertising/generate', methods=['POST'])
@login_required
@business_only
def advertising_generate():
    biz = require_active_business()
    if not biz:
        return redirect(url_for('businesses.list_businesses'))

    try:
        from app.services.advertising_service import generate_tactics
        tactics = generate_tactics(biz)
        flash(f'Generated {len(tactics)} new advertising tactics.', 'success')
    except Exception as e:
        current_app.logger.error(f'Advertising generation failed: {e}')
        flash(f'Tactic generation failed: {e}', 'danger')

    return redirect(url_for('branding.advertising'))
