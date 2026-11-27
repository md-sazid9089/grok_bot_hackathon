from flask import Blueprint

research_bp = Blueprint('research', __name__, url_prefix='/research')

from app.blueprints.research import routes  # noqa: F401, E402
