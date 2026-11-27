from datetime import datetime, timezone
from flask import Flask, redirect, url_for
from flask_login import current_user

from app.config import config_map
from app.extensions import db, login_manager, csrf


def create_app(env='default'):
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.config.from_object(config_map[env])
    app.logger.warning(
        '[AI-CONFIG] anthropic_enabled=%s fallback_enabled=%s provider=%s local_model=%s backup_base=%s backup_model=%s',
        app.config.get('ANTHROPIC_ENABLED'),
        app.config.get('AI_FALLBACK_ENABLED'),
        app.config.get('BACKUP_AI_PROVIDER'),
        app.config.get('LOCAL_AI_MODEL_ID'),
        app.config.get('BACKUP_AI_BASE_URL'),
        app.config.get('BACKUP_AI_MODEL'),
    )

    # Init extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # User loader
    from app.models.user import User

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return User.objects(id=user_id).first()
        except Exception:
            # Rejects stale session cookies that stored an old integer ID
            # from a previous SQLAlchemy-based run of the app.
            return None

    # Context processor — injects active_business into every template
    @app.context_processor
    def inject_globals():
        provider = (app.config.get('BACKUP_AI_PROVIDER') or '').lower()
        if not app.config.get('ANTHROPIC_ENABLED', True) and provider in ('local', 'library', 'transformers'):
            ai_loading_mode = 'local'
        elif provider in ('local', 'library', 'transformers'):
            ai_loading_mode = 'hybrid'
        else:
            ai_loading_mode = 'generic'

        ctx = {'active_business': None, 'ai_loading_mode': ai_loading_mode, 'now': lambda: datetime.now(timezone.utc)}
        if current_user.is_authenticated and current_user.active_business:
            from app.models.business import Business
            try:
                biz = current_user.active_business
                # Dereference if needed
                if biz and str(biz.owner.id) == str(current_user.id):
                    ctx['active_business'] = biz
            except Exception:
                pass
        return ctx

    # Register blueprints
    from app.blueprints.auth import auth_bp
    from app.blueprints.home import home_bp
    from app.blueprints.profile import profile_bp
    from app.blueprints.branding import branding_bp
    from app.blueprints.businesses import businesses_bp
    from app.blueprints.planning import planning_bp
    from app.blueprints.research import research_bp
    from app.blueprints.funder import funder_bp
    from app.blueprints.equity import equity_bp
    from app.blueprints.negotiation import negotiation_bp
    from app.blueprints.payments import payments_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(home_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(branding_bp)
    app.register_blueprint(businesses_bp)
    app.register_blueprint(planning_bp)
    app.register_blueprint(research_bp)
    app.register_blueprint(funder_bp)
    app.register_blueprint(equity_bp)
    app.register_blueprint(negotiation_bp)
    app.register_blueprint(payments_bp)

    # Error handlers
    @app.errorhandler(404)
    def not_found(e):
        from flask import render_template
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        from flask import render_template
        return render_template('errors/500.html'), 500

    # Migrate legacy business status values to new stage slugs
    with app.app_context():
        try:
            from app.models.business import Business, LEGACY_STAGE_MAP
            for old_val, new_val in LEGACY_STAGE_MAP.items():
                count = Business.objects(status=old_val).count()
                if count:
                    Business.objects(status=old_val).update(set__status=new_val)
                    app.logger.info('[MIGRATE] Updated %d businesses from status=%s to %s', count, old_val, new_val)
        except Exception as _e:
            app.logger.warning('[MIGRATE] Stage migration skipped: %s', _e)

    # Auto-seed sectors if the collection is empty
    with app.app_context():
        try:
            from app.models.business import BusinessSector
            if BusinessSector.objects.count() == 0:
                from app.services.sector_seeder import seed_sectors
                n = seed_sectors()
                app.logger.info('[SEED] Created %d business sectors.', n)
        except Exception as _e:
            app.logger.warning('[SEED] Sector seeding skipped: %s', _e)

    # Background scheduler (weekly news + monthly investment resource refresh)
    from app.services.scheduler import init_scheduler
    init_scheduler(app)

    return app
