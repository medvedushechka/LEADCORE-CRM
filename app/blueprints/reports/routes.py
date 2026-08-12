from __future__ import annotations

from flask import abort, render_template, request
from flask_login import current_user, login_required

from app.services.reports import build_reports_data
from . import reports_bp


@reports_bp.before_request
@login_required
def require_admin():
    if not current_user.is_admin:
        abort(403)


@reports_bp.route("/")
def index():
    days = parse_days(request.args.get("days"))

    data = build_reports_data(days=days)

    return render_template(
        "reports/index.html",
        data=data,
        selected_days=days,
        available_days=[7, 30, 90, 180, 365],
    )


def parse_days(raw_value: str | None) -> int:
    allowed_days = {7, 30, 90, 180, 365}

    try:
        days = int(raw_value or 30)
    except ValueError:
        return 30

    if days not in allowed_days:
        return 30

    return days