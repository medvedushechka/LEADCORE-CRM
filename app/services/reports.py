from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func

from app.extensions import db
from app.models import Customer, Lead, LeadSource, LeadStatus, LeadTask, User


def build_reports_data(days: int = 30) -> dict:
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    period_start = today_start - timedelta(days=days - 1)

    total_leads = (
        Lead.query
        .filter(Lead.archived_at.is_(None))
        .count()
    )

    period_leads = (
        Lead.query
        .filter(
            Lead.archived_at.is_(None),
            Lead.created_at >= period_start,
        )
        .count()
    )

    open_leads = (
        Lead.query
        .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
        .filter(
            Lead.archived_at.is_(None),
            Lead.created_at >= period_start,
            db.or_(
                Lead.status_id.is_(None),
                LeadStatus.is_final.is_(False),
            ),
        )
        .count()
    )

    won_leads = count_period_status("won", period_start)
    lost_leads = count_period_status("lost", period_start)

    closed_total = won_leads + lost_leads
    conversion_rate = round((won_leads / closed_total) * 100, 1) if closed_total else 0

    total_budget = (
        db.session.query(func.coalesce(func.sum(Lead.budget_amount), 0))
        .filter(
            Lead.archived_at.is_(None),
            Lead.created_at >= period_start,
        )
        .scalar()
    )

    open_tasks = (
        LeadTask.query
        .join(Lead, LeadTask.lead_id == Lead.id)
        .filter(
            Lead.archived_at.is_(None),
            LeadTask.is_completed.is_(False),
        )
        .count()
    )

    overdue_tasks = (
        LeadTask.query
        .join(Lead, LeadTask.lead_id == Lead.id)
        .filter(
            Lead.archived_at.is_(None),
            LeadTask.is_completed.is_(False),
            LeadTask.due_at.isnot(None),
            LeadTask.due_at < now,
        )
        .count()
    )

    return {
        "period_start": period_start,
        "period_end": now,
        "days": days,
        "summary": {
            "total_leads": total_leads,
            "period_leads": period_leads,
            "open_leads": open_leads,
            "won_leads": won_leads,
            "lost_leads": lost_leads,
            "conversion_rate": conversion_rate,
            "total_budget": format_money(total_budget),
            "open_tasks": open_tasks,
            "overdue_tasks": overdue_tasks,
        },
        "daily_stats": get_daily_stats(period_start=period_start, days=days),
        "status_stats": get_status_stats(period_start=period_start),
        "source_stats": get_source_stats(period_start=period_start),
        "priority_stats": get_priority_stats(period_start=period_start),
        "manager_stats": get_manager_stats(period_start=period_start, now=now),
        "top_customers": get_top_customers(period_start=period_start),
    }


def count_period_status(status_key: str, period_start: datetime) -> int:
    return (
        Lead.query
        .join(LeadStatus, Lead.status_id == LeadStatus.id)
        .filter(
            Lead.archived_at.is_(None),
            Lead.closed_at.isnot(None),
            Lead.closed_at >= period_start,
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
        item["height"] = max(6, round((item["count"] / max_count) * 100)) if item["count"] else 6

    return stats


def get_status_stats(period_start: datetime) -> list[dict]:
    statuses = LeadStatus.query.order_by(LeadStatus.sort_order.asc()).all()

    period_total = max(
        Lead.query
        .filter(
            Lead.archived_at.is_(None),
            Lead.created_at >= period_start,
        )
        .count(),
        1,
    )

    stats = []

    for status in statuses:
        count = (
            Lead.query
            .filter(
                Lead.archived_at.is_(None),
                Lead.created_at >= period_start,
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
                "percent": round((count / period_total) * 100, 1),
                "is_final": status.is_final,
            }
        )

    without_status_count = (
        Lead.query
        .filter(
            Lead.archived_at.is_(None),
            Lead.created_at >= period_start,
            Lead.status_id.is_(None),
        )
        .count()
    )

    if without_status_count:
        stats.append(
            {
                "title": "Без статуса",
                "key": "without_status",
                "color": "#94a3b8",
                "count": without_status_count,
                "percent": round((without_status_count / period_total) * 100, 1),
                "is_final": False,
            }
        )

    return stats


def get_source_stats(period_start: datetime) -> list[dict]:
    sources = LeadSource.query.order_by(LeadSource.title.asc()).all()

    period_total = max(
        Lead.query
        .filter(
            Lead.archived_at.is_(None),
            Lead.created_at >= period_start,
        )
        .count(),
        1,
    )

    stats = []

    for source in sources:
        count = (
            Lead.query
            .filter(
                Lead.archived_at.is_(None),
                Lead.created_at >= period_start,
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
                "percent": round((count / period_total) * 100, 1),
            }
        )

    without_source_count = (
        Lead.query
        .filter(
            Lead.archived_at.is_(None),
            Lead.created_at >= period_start,
            Lead.source_id.is_(None),
        )
        .count()
    )

    if without_source_count:
        stats.append(
            {
                "title": "Без источника",
                "key": "without_source",
                "color": "#94a3b8",
                "count": without_source_count,
                "percent": round((without_source_count / period_total) * 100, 1),
            }
        )

    return stats


def get_priority_stats(period_start: datetime) -> list[dict]:
    priority_map = {
        "low": "Низкий",
        "normal": "Обычный",
        "high": "Высокий",
        "urgent": "Срочный",
    }

    period_total = max(
        Lead.query
        .filter(
            Lead.archived_at.is_(None),
            Lead.created_at >= period_start,
        )
        .count(),
        1,
    )

    stats = []

    for key, title in priority_map.items():
        count = (
            Lead.query
            .filter(
                Lead.archived_at.is_(None),
                Lead.created_at >= period_start,
                Lead.priority == key,
            )
            .count()
        )

        stats.append(
            {
                "key": key,
                "title": title,
                "count": count,
                "percent": round((count / period_total) * 100, 1),
            }
        )

    return stats


def get_manager_stats(period_start: datetime, now: datetime) -> list[dict]:
    users = User.query.filter_by(active=True).order_by(User.name.asc()).all()
    stats = []

    for user in users:
        assigned_leads = (
            Lead.query
            .filter(
                Lead.archived_at.is_(None),
                Lead.created_at >= period_start,
                Lead.assigned_to_id == user.id,
            )
            .count()
        )

        open_leads = (
            Lead.query
            .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
            .filter(
                Lead.archived_at.is_(None),
                Lead.assigned_to_id == user.id,
                db.or_(
                    Lead.status_id.is_(None),
                    LeadStatus.is_final.is_(False),
                ),
            )
            .count()
        )

        open_tasks = (
            LeadTask.query
            .join(Lead, LeadTask.lead_id == Lead.id)
            .filter(
                Lead.archived_at.is_(None),
                LeadTask.assigned_to_id == user.id,
                LeadTask.is_completed.is_(False),
            )
            .count()
        )

        overdue_tasks = (
            LeadTask.query
            .join(Lead, LeadTask.lead_id == Lead.id)
            .filter(
                Lead.archived_at.is_(None),
                LeadTask.assigned_to_id == user.id,
                LeadTask.is_completed.is_(False),
                LeadTask.due_at.isnot(None),
                LeadTask.due_at < now,
            )
            .count()
        )

        stats.append(
            {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": user.role,
                "assigned_leads": assigned_leads,
                "open_leads": open_leads,
                "open_tasks": open_tasks,
                "overdue_tasks": overdue_tasks,
            }
        )

    return stats


def get_top_customers(period_start: datetime) -> list[dict]:
    rows = (
        db.session.query(
            Customer,
            func.count(Lead.id).label("lead_count"),
            func.coalesce(func.sum(Lead.budget_amount), 0).label("budget_sum"),
        )
        .join(Lead, Lead.customer_id == Customer.id)
        .filter(
            Lead.archived_at.is_(None),
            Lead.created_at >= period_start,
        )
        .group_by(Customer.id)
        .order_by(func.count(Lead.id).desc())
        .limit(8)
        .all()
    )

    customers = []

    for customer, lead_count, budget_sum in rows:
        customers.append(
            {
                "id": customer.id,
                "full_name": customer.full_name,
                "company_name": customer.company_name,
                "phone": customer.phone,
                "email": customer.email,
                "lead_count": int(lead_count or 0),
                "budget_sum": format_money(budget_sum),
            }
        )

    return customers


def format_money(value) -> str:
    if value is None:
        return "0.00"

    if not isinstance(value, Decimal):
        value = Decimal(value)

    return f"{value:.2f}"