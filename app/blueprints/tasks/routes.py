from __future__ import annotations

from datetime import datetime

from flask import current_app, render_template, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Customer, Lead, LeadTask, User
from . import tasks_bp


@tasks_bp.route("/")
@login_required
def index():
    status_filter = request.args.get("status", "open").strip()
    scope_filter = request.args.get("scope", "mine").strip()
    query = request.args.get("q", "").strip()

    tasks_query = (
        LeadTask.query
        .join(Lead, LeadTask.lead_id == Lead.id)
        .join(Customer, Lead.customer_id == Customer.id)
        .outerjoin(User, LeadTask.assigned_to_id == User.id)
        .filter(Lead.archived_at.is_(None))
    )

    if status_filter == "completed":
        tasks_query = tasks_query.filter(LeadTask.is_completed.is_(True))
    elif status_filter == "all":
        pass
    else:
        status_filter = "open"
        tasks_query = tasks_query.filter(LeadTask.is_completed.is_(False))

    if current_user.is_admin:
        if scope_filter == "all":
            pass
        elif scope_filter == "unassigned":
            tasks_query = tasks_query.filter(LeadTask.assigned_to_id.is_(None))
        else:
            scope_filter = "mine"
            tasks_query = tasks_query.filter(LeadTask.assigned_to_id == current_user.id)
    else:
        scope_filter = "mine"
        tasks_query = tasks_query.filter(LeadTask.assigned_to_id == current_user.id)

    if query:
        search_value = f"%{query}%"
        tasks_query = tasks_query.filter(
            db.or_(
                LeadTask.title.ilike(search_value),
                LeadTask.description.ilike(search_value),
                Lead.title.ilike(search_value),
                Customer.full_name.ilike(search_value),
                Customer.company_name.ilike(search_value),
                Customer.phone.ilike(search_value),
                Customer.email.ilike(search_value),
            )
        )

    page = request.args.get("page", 1, type=int)
    pagination = (
        tasks_query
        .order_by(
            LeadTask.is_completed.asc(),
            LeadTask.due_at.is_(None).asc(),
            LeadTask.due_at.asc(),
            LeadTask.created_at.desc(),
        )
        .paginate(
            page=max(page, 1),
            per_page=current_app.config["LIST_PAGE_SIZE"],
            error_out=False,
        )
    )
    tasks = pagination.items

    stats = get_task_stats(scope_filter=scope_filter)

    return render_template(
        "tasks/index.html",
        tasks=tasks,
        pagination=pagination,
        stats=stats,
        status_filter=status_filter,
        scope_filter=scope_filter,
        search_query=query,
        now=datetime.now(),
    )


def get_task_stats(scope_filter: str = "mine") -> dict:
    base_query = (
        LeadTask.query
        .join(Lead, LeadTask.lead_id == Lead.id)
        .filter(Lead.archived_at.is_(None))
    )

    if current_user.is_admin:
        if scope_filter == "unassigned":
            base_query = base_query.filter(LeadTask.assigned_to_id.is_(None))
        elif scope_filter != "all":
            base_query = base_query.filter(LeadTask.assigned_to_id == current_user.id)
    else:
        base_query = base_query.filter(LeadTask.assigned_to_id == current_user.id)

    now = datetime.now()

    open_count = (
        base_query
        .filter(LeadTask.is_completed.is_(False))
        .count()
    )

    completed_count = (
        base_query
        .filter(LeadTask.is_completed.is_(True))
        .count()
    )

    overdue_count = (
        base_query
        .filter(
            LeadTask.is_completed.is_(False),
            LeadTask.due_at.isnot(None),
            LeadTask.due_at < now,
        )
        .count()
    )

    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = now.replace(hour=23, minute=59, second=59, microsecond=999999)

    today_count = (
        base_query
        .filter(
            LeadTask.is_completed.is_(False),
            LeadTask.due_at.isnot(None),
            LeadTask.due_at >= today_start,
            LeadTask.due_at <= today_end,
        )
        .count()
    )

    return {
        "open_count": open_count,
        "completed_count": completed_count,
        "overdue_count": overdue_count,
        "today_count": today_count,
    }