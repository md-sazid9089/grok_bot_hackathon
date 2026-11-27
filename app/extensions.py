import mongoengine
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect


class _MongoEngine:
    """
    Thin Flask integration shim for mongoengine.
    Replaces flask_mongoengine (which is incompatible with Flask 3.x).
    Reads MONGODB_SETTINGS from the app config and calls mongoengine.connect().
    """

    def init_app(self, app):
        settings = app.config.get('MONGODB_SETTINGS', {})
        host = settings.get('host', 'mongodb://localhost:27017/launchpad_db')
        mongoengine.connect(host=host)


db = _MongoEngine()
login_manager = LoginManager()
csrf = CSRFProtect()

login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'warning'
