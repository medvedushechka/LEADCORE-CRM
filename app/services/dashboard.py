from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func

from app.extensions import db
from app.models import ActivityLog, Customer, Lead, LeadSource, LeadStatus, LeadTask, User


def build_dashboard_data(current_user, days: int = 14) -> dict:
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    period_start = today_start - timedelta(days=days - 1)

    active_leads_query = Lead.query.filter(Lead.archived_at.is_(None))

    total_leads = active_leads_query.count()

    today_leads = (
        active_leads_query
        .filter(Lead.created_at >= today_start)
        .count()
    )

    open_leads = (
        active_leads_query
        .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
        .filter(
            db.or_(
                Lead.status_id.is_(None),
                LeadStatus.is_final.is_(False),
            )
        )
        .count()
    )

    won_leads = count_status("won")
    lost_leads = count_status("lost")

    closed_total = won_leads + lost_leads
    conversion_rate = round((won_leads / closed_total) * 100, 1) if closed_total else 0

    total_budget = (
        db.session.query(func.coalesce(func.sum(Lead.budget_amount), 0))
        .filter(Lead.archived_at.is_(None))
        .scalar()
    )

    my_open_tasks = (
        LeadTask.query
        .join(Lead, LeadTask.lead_id == Lead.id)
        .filter(
            Lead.archived_at.is_(None),
            LeadTask.assigned_to_id == current_user.id,
            LeadTask.is_completed.is_(False),
        )
        .count()
    )

    overdue_tasks_query = (
        LeadTask.query
        .join(Lead, LeadTask.lead_id == Lead.id)
        .filter(
            Lead.archived_at.is_(None),
            LeadTask.is_completed.is_(False),
            LeadTask.due_at.isnot(None),
            LeadTask.due_at < now,
        )
    )

    if not current_user.is_admin:
        overdue_tasks_query = overdue_tasks_query.filter(
            LeadTask.assigned_to_id == current_user.id
        )

    overdue_tasks = overdue_tasks_query.count()

    unassigned_leads = (
        active_leads_query
        .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
        .filter(
            Lead.assigned_to_id.is_(None),
            db.or_(
                Lead.status_id.is_(None),
                LeadStatus.is_final.is_(False),
            ),
        )
        .count()
    )

    return {
        "now": now,
        "days": days,
        "summary": {
            "total_leads": total_leads,
            "today_leads": today_leads,
            "open_leads": open_leads,
            "won_leads": won_leads,
            "lost_leads": lost_leads,
            "conversion_rate": conversion_rate,
            "total_budget": format_money(total_budget),
            "my_open_tasks": my_open_tasks,
            "overdue_tasks": overdue_tasks,
            "unassigned_leads": unassigned_leads,
        },
        "daily_stats": get_daily_stats(period_start=period_start, days=days),
        "status_stats": get_status_stats(),
        "source_stats": get_source_stats(),
        "attention": get_attention_items(current_user=current_user, now=now),
        "my_tasks": get_my_tasks(current_user=current_user, now=now),
        "recent_leads": get_recent_leads(),
        "urgent_leads": get_urgent_leads(),
        "recent_activity": get_recent_activity(),
    }


def count_status(status_key: str) -> int:
    return (
        Lead.query
        .join(LeadStatus, Lead.status_id == LeadStatus.id)
        .filter(
            Lead.archived_at.is_(None),
            LeadStatus.key == status_key,
        )
        .count()
    )


def get_daily_stats(period_start: datetime, days: int) -> list[dict]:
    rows = (
        db.session.query(
            func.date(Lead.created_at).label("day"),
            func.count(Lead.id).label("count"),
        )
        .filter(
            Lead.archived_at.is_(None),
            Lead.created_at >= period_start,
        )
        .group_by(func.date(Lead.created_at))
        .order_by(func.date(Lead.created_at).asc())
        .all()
    )

    counts_by_day = {
        str(row.day): int(row.count)
        for row in rows
    }

    stats = []

    for offset in range(days):
        current_day = period_start + timedelta(days=offset)
        day_key = current_day.date().isoformat()

        stats.append(
            {
                "date": day_key,
                "label": current_day.strftime("%d.%m"),
                "count": counts_by_day.get(day_key, 0),
            }
        )

    max_count = max([item["count"] for item in stats] + [1])

    for item in stats:
        item["height"] = max(8, round((item["count"] / max_count) * 100)) if item["count"] else 8

    return stats


def get_status_stats() -> list[dict]:
    statuses = LeadStatus.query.order_by(LeadStatus.sort_order.asc()).all()

    total = max(
        Lead.query
        .filter(Lead.archived_at.is_(None))
        .count(),
        1,
    )

    stats = []

    for status in statuses:
        count = (
            Lead.query
            .filter(
                Lead.archived_at.is_(None),
                Lead.status_id == status.id,
            )
            .count()
        )

        stats.append(
            {
                "title": status.title,
                "key": status.key,
                "color": status.color,
                "count": count,
                "percent": round((count / total) * 100, 1),
            }
        )

    return stats


def get_source_stats() -> list[dict]:
    sources = LeadSource.query.order_by(LeadSource.title.asc()).all()

    total = max(
        Lead.query
        .filter(Lead.archived_at.is_(None))
        .count(),
        1,
    )

    stats = []

    for source in sources:
        count = (
            Lead.query
            .filter(
                Lead.archived_at.is_(None),
                Lead.source_id == source.id,
            )
            .count()
        )

        if count <= 0:
            continue

        stats.append(
            {
                "title": source.title,
                "key": source.key,
                "color": source.color,
                "count": count,
                "percent": round((count / total) * 100, 1),
            }
        )

    return stats[:6]


def get_attention_items(current_user, now: datetime) -> list[dict]:
    items = []

    overdue_tasks_query = (
        LeadTask.query
        .join(Lead, LeadTask.lead_id == Lead.id)
        .filter(
            Lead.archived_at.is_(None),
            LeadTask.is_completed.is_(False),
            LeadTask.due_at.isnot(None),
            LeadTask.due_at < now,
        )
    )

    if not current_user.is_admin:
        overdue_tasks_query = overdue_tasks_query.filter(
            LeadTask.assigned_to_id == current_user.id
        )

    overdue_task_count = overdue_tasks_query.count()

    if overdue_task_count:
        items.append(
            {
                "type": "danger",
                "title": "Есть просроченные задачи",
                "text": f"Просрочено задач: {overdue_task_count}. Лучше обработать их в первую очередь.",
                "url_endpoint": "tasks.index",
                "url_params": {"status": "open", "scope": "all" if current_user.is_admin else "mine"},
                "button": "Открыть задачи",
            }
        )

    urgent_count = (
        Lead.query
        .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
        .filter(
            Lead.archived_at.is_(None),
            Lead.priority.in_(["high", "urgent"]),
            db.or_(
                Lead.status_id.is_(None),
                LeadStatus.is_final.is_(False),
            ),
        )
        .count()
    )

    if urgent_count:
        items.append(
            {
                "type": "warning",
                "title": "Есть срочные заявки",
                "text": f"Срочных или высокоприоритетных заявок: {urgent_count}.",
                "url_endpoint": "leads.list_leads",
                "url_params": {"priority": "attention"},
                "button": "Посмотреть",
            }
        )

    if current_user.is_admin:
        unassigned_count = (
            Lead.query
            .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
            .filter(
                Lead.archived_at.is_(None),
                Lead.assigned_to_id.is_(None),
                db.or_(
                    Lead.status_id.is_(None),
                    LeadStatus.is_final.is_(False),
                ),
            )
            .count()
        )

        if unassigned_count:
            items.append(
                {
                    "type": "info",
                    "title": "Есть заявки без ответственного",
                    "text": f"Не назначено заявок: {unassigned_count}. Назначьте менеджера, чтобы не потерять обращение.",
                    "url_endpoint": "leads.list_leads",
                    "url_params": {},
                    "button": "Назначить",
                }
            )

    if not items:
        items.append(
            {
                "type": "success",
                "title": "Критичных задач нет",
                "text": "Нет просроченных задач и явных проблем в обработке заявок.",
                "url_endpoint": "leads.list_leads",
                "url_params": {},
                "button": "Открыть заявки",
            }
        )

    return items[:3]


def get_my_tasks(current_user, now: datetime) -> list[LeadTask]:
    return (
        LeadTask.query
        .join(Lead, LeadTask.lead_id == Lead.id)
        .filter(
            Lead.archived_at.is_(None),
            LeadTask.assigned_to_id == current_user.id,
            LeadTask.is_completed.is_(False),
        )
        .order_by(
            LeadTask.due_at.is_(None).asc(),
            LeadTask.due_at.asc(),
            LeadTask.created_at.desc(),
        )
        .limit(6)
        .all()
    )


def get_recent_leads() -> list[Lead]:
    return (
        Lead.query
        .join(Customer, Lead.customer_id == Customer.id)
        .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
        .outerjoin(LeadSource, Lead.source_id == LeadSource.id)
        .filter(Lead.archived_at.is_(None))
        .order_by(Lead.created_at.desc())
        .limit(7)
        .all()
    )


def get_urgent_leads() -> list[Lead]:
    return (
        Lead.query
        .join(Customer, Lead.customer_id == Customer.id)
        .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
        .filter(
            Lead.archived_at.is_(None),
            Lead.priority.in_(["high", "urgent"]),
            db.or_(
                Lead.status_id.is_(None),
                LeadStatus.is_final.is_(False),
            ),
        )
        .order_by(Lead.created_at.desc())
        .limit(5)
        .all()
    )


def get_recent_activity() -> list[ActivityLog]:
    return (
        ActivityLog.query
        .join(Lead, ActivityLog.lead_id == Lead.id)
        .outerjoin(User, ActivityLog.user_id == User.id)
        .filter(Lead.archived_at.is_(None))
        .order_by(ActivityLog.created_at.desc())
        .limit(8)
        .all()
    )


def format_money(value) -> str:
    if value is None:
        return "0.00"

    if not isinstance(value, Decimal):
        value = Decimal(value)

    return f"{value:.2f}"