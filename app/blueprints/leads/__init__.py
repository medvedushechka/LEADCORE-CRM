from flask import Blueprint


leads_bp = Blueprint("leads", __name__, url_prefix="/leads")


from . import routes  # noqa: E402,F401