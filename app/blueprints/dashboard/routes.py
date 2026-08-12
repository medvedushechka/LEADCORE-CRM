from __future__ import annotations

from flask import render_template
from flask_login import current_user, login_required

from app.services.dashboard import build_dashboard_data
from . import dashboard_bp


@dashboard_bp.route("/")
@login_required
def index():
    data = build_dashboard_data(current_user=current_user, days=14)

    return render_template(
        "dashboard/index.html",
        data=data,
    )