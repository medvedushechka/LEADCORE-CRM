from __future__ import annotations

from decimal import Decimal

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.extensions import db
from app.models import Customer, Lead, LeadStatus
from app.services.export import csv_response
from . import customers_bp
from .forms import CustomerForm


@customers_bp.route("/")
@login_required
def list_customers():
    query = request.args.get("q", "").strip()

    customers_query = Customer.query

    if query:
        search_value = f"%{query}%"
        customers_query = customers_query.filter(
            db.or_(
                Customer.full_name.ilike(search_value),
                Customer.company_name.ilike(search_value),
                Customer.phone.ilike(search_value),
                Customer.email.ilike(search_value),
            )
        )

    page = request.args.get("page", 1, type=int)
    pagination = (
        customers_query
        .order_by(Customer.created_at.desc())
        .paginate(
            page=max(page, 1),
            per_page=current_app.config["LIST_PAGE_SIZE"],
            error_out=False,
        )
    )
    customers = pagination.items

    return render_template(
        "customers/list.html",
        customers=customers,
        pagination=pagination,
        search_query=query,
    )


@customers_bp.route("/export.csv")
@login_required
def export_customers_csv():
    query = request.args.get("q", "").strip()

    customers_query = Customer.query

    if query:
        search_value = f"%{query}%"
        customers_query = customers_query.filter(
            db.or_(
                Customer.full_name.ilike(search_value),
                Customer.company_name.ilike(search_value),
                Customer.phone.ilike(search_value),
                Customer.email.ilike(search_value),
            )
        )

    customers = customers_query.order_by(Customer.created_at.desc()).all()

    rows = []

    for customer in customers:
        rows.append(
            {
                "ID": customer.id,
                "Имя": customer.full_name,
                "Компания": customer.company_name or "",
                "Должность": customer.position or "",
                "Телефон": customer.phone or "",
                "Email": customer.email or "",
                "Заметки": customer.notes or "",
                "Количество заявок": customer.leads.count(),
                "Создан": customer.created_at.strftime("%d.%m.%Y %H:%M"),
                "Обновлён": customer.updated_at.strftime("%d.%m.%Y %H:%M"),
            }
        )

    return csv_response(
        filename="leadcore_customers.csv",
        rows=rows,
        fieldnames=[
            "ID",
            "Имя",
            "Компания",
            "Должность",
            "Телефон",
            "Email",
            "Заметки",
            "Количество заявок",
            "Создан",
            "Обновлён",
        ],
    )

@customers_bp.route("/<int:customer_id>")
@login_required
def detail(customer_id: int):
    customer = db.get_or_404(Customer, customer_id)

    leads = (
        customer.leads
        .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
        .order_by(Lead.created_at.desc())
        .all()
    )

    total_leads = len(leads)
    open_leads = sum(
        1
        for lead in leads
        if not lead.is_archived and (not lead.status or not lead.status.is_final)
    )
    won_leads = sum(1 for lead in leads if lead.status and lead.status.key == "won")
    lost_leads = sum(1 for lead in leads if lead.status and lead.status.key == "lost")
    total_budget = sum((lead.budget_amount or Decimal("0")) for lead in leads)

    stats = {
        "total_leads": total_leads,
        "open_leads": open_leads,
        "won_leads": won_leads,
        "lost_leads": lost_leads,
        "total_budget": f"{total_budget:.2f}",
    }

    return render_template(
        "customers/detail.html",
        customer=customer,
        leads=leads,
        stats=stats,
    )


@customers_bp.route("/<int:customer_id>/edit", methods=["GET", "POST"])
@login_required
def edit(customer_id: int):
    customer = db.get_or_404(Customer, customer_id)
    form = CustomerForm(obj=customer)

    if request.method == "POST" and not form.validate():
        flash("Клиент не обновлён. Проверь поля формы ниже.", "danger")

    if form.validate_on_submit():
        customer.full_name = form.full_name.data.strip()
        customer.phone = clean_optional_string(form.phone.data)
        customer.email = clean_optional_string(form.email.data)
        customer.company_name = clean_optional_string(form.company_name.data)
        customer.position = clean_optional_string(form.position.data)
        customer.notes = clean_optional_string(form.notes.data)

        db.session.commit()

        flash("Клиент обновлён.", "success")

        return redirect(url_for("customers.detail", customer_id=customer.id))

    return render_template(
        "customers/edit.html",
        customer=customer,
        form=form,
    )


def clean_optional_string(value: str | None) -> str | None:
    if value is None:
        return None

    cleaned = value.strip()

    return cleaned or None