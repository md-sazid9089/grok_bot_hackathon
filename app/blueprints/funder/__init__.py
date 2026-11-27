from flask import Blueprint

funder_bp = Blueprint('funder', __name__, url_prefix='/funder')

from app.blueprints.funder import routes  # noqa: F401, E402
