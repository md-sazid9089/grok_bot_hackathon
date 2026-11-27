from flask import Blueprint

profile_bp = Blueprint('profile', __name__, url_prefix='/profile')

from app.blueprints.profile import routes  # noqa: F401, E402
