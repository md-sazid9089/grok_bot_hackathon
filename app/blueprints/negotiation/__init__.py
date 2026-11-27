from flask import Blueprint

negotiation_bp = Blueprint('negotiation', __name__, url_prefix='/negotiation')

from app.blueprints.negotiation import routes  # noqa: F401, E402
