from __future__ import annotations

import time

from flask import current_app, flash, redirect, render_template, session, url_for

from app.extensions import db
from app.models import Customer, Lead, LeadSource, LeadStatus
from app.services.activity import log_lead_activity
from app.services.customers import find_existing_customer, update_customer_empty_fields
from . import public_bp
from .forms import PublicLeadForm


PUBLIC_FORM_SESSION_KEY = "public_lead_submissions"


@public_bp.route("/request", methods=["GET", "POST"])
def request_form():
    form = PublicLeadForm()

    if form.validate_on_submit():
        if is_honeypot_triggered(form):
            current_app.logger.warning("Public lead form honeypot triggered.")
            return redirect(url_for("public.request_success"))

        if is_form_submitted_too_fast(form):
            flash("Форма отправлена слишком быстро. Попробуйте ещё раз через несколько секунд.", "danger")
            prepare_public_form(form)
            return render_template("public/request.html", form=form), 400

        if is_public_form_rate_limited():
            flash("Слишком много заявок за короткое время. Попробуйте отправить форму позже.", "danger")
            prepare_public_form(form)
            return render_template("public/request.html", form=form), 429

        customer_phone = form.phone.data.strip()
        customer_email = clean_optional_string(form.email.data)
        customer = find_existing_customer(
            email=customer_email,
            phone=customer_phone,
        )

        if customer:
            update_customer_empty_fields(
                customer=customer,
                full_name=form.full_name.data,
                phone=customer_phone,
                email=customer_email,
                company_name=form.company_name.data,
                position=None,
                notes=None,
            )
        else:
            customer = Customer(
                full_name=form.full_name.data.strip(),
                phone=customer_phone,
                email=customer_email,
                company_name=clean_optional_string(form.company_name.data),
            )
            db.session.add(customer)

        lead = Lead(
            title=form.title.data.strip(),
            description=clean_optional_string(form.description.data),
            priority="normal",
            customer=customer,
            status_id=get_default_status_id(),
            source_id=get_website_source_id(),
        )

        db.session.add(lead)
        db.session.flush()

        log_lead_activity(
            lead=lead,
            action="lead_created",
            message="Заявка создана через публичную форму.",
        )

        db.session.commit()

        register_public_form_submission()

        return redirect(url_for("public.request_success"))

    prepare_public_form(form)

    return render_template(
        "public/request.html",
        form=form,
    )


@public_bp.route("/request/success")
def request_success():
    return render_template("public/success.html")


def prepare_public_form(form: PublicLeadForm) -> None:
    if not form.form_started_at.data:
        form.form_started_at.data = str(int(time.time()))


def is_honeypot_triggered(form: PublicLeadForm) -> bool:
    return bool((form.bot_guard.data or "").strip())


def is_form_submitted_too_fast(form: PublicLeadForm) -> bool:
    min_seconds = int(current_app.config.get("PUBLIC_FORM_MIN_SECONDS", 3))

    try:
        started_at = int(form.form_started_at.data or 0)
    except ValueError:
        return False

    if started_at <= 0:
        return False

    return (time.time() - started_at) < min_seconds


def is_public_form_rate_limited() -> bool:
    max_submissions = int(current_app.config.get("PUBLIC_FORM_MAX_SUBMISSIONS", 3))
    window_seconds = int(current_app.config.get("PUBLIC_FORM_WINDOW_SECONDS", 600))

    submissions = get_recent_public_form_submissions(window_seconds)

    return len(submissions) >= max_submissions


def register_public_form_submission() -> None:
    window_seconds = int(current_app.config.get("PUBLIC_FORM_WINDOW_SECONDS", 600))
    submissions = get_recent_public_form_submissions(window_seconds)

    submissions.append(int(time.time()))

    session[PUBLIC_FORM_SESSION_KEY] = submissions
    session.modified = True


def get_recent_public_form_submissions(window_seconds: int) -> list[int]:
    now = int(time.time())
    raw_submissions = session.get(PUBLIC_FORM_SESSION_KEY, [])

    if not isinstance(raw_submissions, list):
        raw_submissions = []

    submissions = []

    for item in raw_submissions:
        try:
            timestamp = int(item)
        except (TypeError, ValueError):
            continue

        if now - timestamp <= window_seconds:
            submissions.append(timestamp)

    session[PUBLIC_FORM_SESSION_KEY] = submissions
    session.modified = True

    return submissions


def get_default_status_id() -> int | None:
    status = LeadStatus.query.filter_by(key="new").first()

    if status:
        return status.id

    status = LeadStatus.query.order_by(LeadStatus.sort_order.asc()).first()

    return status.id if status else None


def get_website_source_id() -> int | None:
    source = LeadSource.query.filter_by(key="website").first()

    if source:
        return source.id

    source = LeadSource.query.order_by(LeadSource.id.asc()).first()

    return source.id if source else None


def clean_optional_string(value: str | None) -> str | None:
    if value is None:
        return None

    cleaned = value.strip()

    return cleaned or None