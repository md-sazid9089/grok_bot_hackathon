from flask import Blueprint

equity_bp = Blueprint('equity', __name__, url_prefix='/businesses/equity')

from app.blueprints.equity import routes  # noqa: F401, E402
