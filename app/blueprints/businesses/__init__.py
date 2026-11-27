from flask import Blueprint

businesses_bp = Blueprint('businesses', __name__, url_prefix='/businesses')

from app.blueprints.businesses import routes  # noqa: F401, E402
