from __future__ import annotations

from flask import render_template, request
from flask_login import login_required

from app.extensions import db
from app.models import Customer, Lead, LeadAttachment, LeadComment, LeadTask
from . import search_bp


@search_bp.route("/")
@login_required
def index():
    query = request.args.get("q", "").strip()

    results = {
        "leads": [],
        "customers": [],
        "tasks": [],
        "comments": [],
        "attachments": [],
    }

    if query:
        search_value = f"%{query}%"

        results["leads"] = (
            Lead.query
            .join(Customer, Lead.customer_id == Customer.id)
            .filter(
                db.or_(
                    Lead.title.ilike(search_value),
                    Lead.description.ilike(search_value),
                    Customer.full_name.ilike(search_value),
                    Customer.company_name.ilike(search_value),
                    Customer.phone.ilike(search_value),
                    Customer.email.ilike(search_value),
                ),
            )
            .order_by(Lead.created_at.desc())
            .limit(12)
            .all()
        )

        results["customers"] = (
            Customer.query
            .filter(
                db.or_(
                    Customer.full_name.ilike(search_value),
                    Customer.company_name.ilike(search_value),
                    Customer.phone.ilike(search_value),
                    Customer.email.ilike(search_value),
                    Customer.position.ilike(search_value),
                    Customer.notes.ilike(search_value),
                )
            )
            .order_by(Customer.created_at.desc())
            .limit(12)
            .all()
        )

        results["tasks"] = (
            LeadTask.query
            .join(Lead, LeadTask.lead_id == Lead.id)
            .join(Customer, Lead.customer_id == Customer.id)
            .filter(
                Lead.archived_at.is_(None),
                db.or_(
                    LeadTask.title.ilike(search_value),
                    LeadTask.description.ilike(search_value),
                    Lead.title.ilike(search_value),
                    Customer.full_name.ilike(search_value),
                    Customer.company_name.ilike(search_value),
                ),
            )
            .order_by(LeadTask.created_at.desc())
            .limit(12)
            .all()
        )

        results["comments"] = (
            LeadComment.query
            .join(Lead, LeadComment.lead_id == Lead.id)
            .join(Customer, Lead.customer_id == Customer.id)
            .filter(
                Lead.archived_at.is_(None),
                db.or_(
                    LeadComment.body.ilike(search_value),
                    Lead.title.ilike(search_value),
                    Customer.full_name.ilike(search_value),
                    Customer.company_name.ilike(search_value),
                ),
            )
            .order_by(LeadComment.created_at.desc())
            .limit(12)
            .all()
        )

        results["attachments"] = (
            LeadAttachment.query
            .join(Lead, LeadAttachment.lead_id == Lead.id)
            .join(Customer, Lead.customer_id == Customer.id)
            .filter(
                Lead.archived_at.is_(None),
                db.or_(
                    LeadAttachment.original_filename.ilike(search_value),
                    Lead.title.ilike(search_value),
                    Customer.full_name.ilike(search_value),
                    Customer.company_name.ilike(search_value),
                ),
            )
            .order_by(LeadAttachment.created_at.desc())
            .limit(12)
            .all()
        )

    total_results = sum(len(items) for items in results.values())

    return render_template(
        "search/index.html",
        query=query,
        results=results,
        total_results=total_results,
    )
