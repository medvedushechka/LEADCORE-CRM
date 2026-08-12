from flask import Blueprint


data_import_bp = Blueprint("data_import", __name__, url_prefix="/import")


from . import routes  # noqa: E402,F401