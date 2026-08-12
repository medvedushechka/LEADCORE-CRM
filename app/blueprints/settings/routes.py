from __future__ import annotations

import re

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import AppSettings, LeadSource, LeadStatus
from . import settings_bp
from .forms import AppSettingsForm, LeadSourceForm, LeadStatusForm


PROTECTED_STATUS_KEYS = {"new", "won", "lost"}
PROTECTED_SOURCE_KEYS = {"website", "manual"}


@settings_bp.before_request
@login_required
def require_admin_access():
    if not current_user.is_admin:
        abort(403)


@settings_bp.route("/")
@login_required
def index():
    settings = AppSettings.get_current()

    settings_form = AppSettingsForm(obj=settings)
    status_form = LeadStatusForm()
    source_form = LeadSourceForm()

    statuses = LeadStatus.query.order_by(LeadStatus.sort_order.asc()).all()
    sources = LeadSource.query.order_by(LeadSource.title.asc()).all()

    return render_template(
        "settings/index.html",
        settings=settings,
        settings_form=settings_form,
        status_form=status_form,
        source_form=source_form,
        statuses=statuses,
        sources=sources,
    )


@settings_bp.route("/app", methods=["POST"])
@login_required
def update_app_settings():
    require_admin()

    settings = AppSettings.get_current()
    form = AppSettingsForm()

    if not form.validate_on_submit():
        flash("Настройки не сохранены. Проверь поля формы.", "danger")
        return redirect(url_for("settings.index"))

    settings.crm_name = form.crm_name.data.strip()
    settings.company_name = form.company_name.data.strip()
    settings.company_tagline = clean_optional_string(form.company_tagline.data)

    db.session.commit()

    flash("Настройки CRM сохранены.", "success")
    return redirect(url_for("settings.index"))


@settings_bp.route("/statuses", methods=["POST"])
@login_required
def save_status():
    require_admin()

    form = LeadStatusForm()

    if not form.validate_on_submit():
        flash("Статус не сохранён. Проверь поля формы.", "danger")
        return redirect(url_for("settings.index"))

    key = normalize_key(form.key.data)
    status_id = parse_int(form.status_id.data)

    if status_id:
        status = db.get_or_404(LeadStatus, status_id)
        key = status.key
        duplicate = None
    else:
        status = LeadStatus()
        duplicate = LeadStatus.query.filter_by(key=key).first()

    if duplicate:
        flash("Статус с таким ключом уже существует.", "danger")
        return redirect(url_for("settings.index"))

    status.key = key
    status.title = form.title.data.strip()
    status.color = form.color.data.strip()
    status.sort_order = form.sort_order.data
    status.is_final = bool(form.is_final.data)

    db.session.add(status)
    db.session.commit()

    flash("Статус сохранён.", "success")
    return redirect(url_for("settings.index"))


@settings_bp.route("/statuses/<int:status_id>/delete", methods=["POST"])
@login_required
def delete_status(status_id: int):
    require_admin()

    status = db.get_or_404(LeadStatus, status_id)

    if status.key in PROTECTED_STATUS_KEYS:
        flash("Этот системный статус нельзя удалить: он используется логикой CRM.", "danger")
        return redirect(url_for("settings.index"))

    if status.leads.count() > 0:
        flash("Нельзя удалить статус, пока к нему привязаны заявки.", "danger")
        return redirect(url_for("settings.index"))

    db.session.delete(status)
    db.session.commit()

    flash("Статус удалён.", "success")
    return redirect(url_for("settings.index"))


@settings_bp.route("/sources", methods=["POST"])
@login_required
def save_source():
    require_admin()

    form = LeadSourceForm()

    if not form.validate_on_submit():
        flash("Источник не сохранён. Проверь поля формы.", "danger")
        return redirect(url_for("settings.index"))

    key = normalize_key(form.key.data)
    source_id = parse_int(form.source_id.data)

    if source_id:
        source = db.get_or_404(LeadSource, source_id)
        key = source.key
        duplicate = None
    else:
        source = LeadSource()
        duplicate = LeadSource.query.filter_by(key=key).first()

    if duplicate:
        flash("Источник с таким ключом уже существует.", "danger")
        return redirect(url_for("settings.index"))

    source.key = key
    source.title = form.title.data.strip()
    source.color = form.color.data.strip()

    db.session.add(source)
    db.session.commit()

    flash("Источник сохранён.", "success")
    return redirect(url_for("settings.index"))


@settings_bp.route("/sources/<int:source_id>/delete", methods=["POST"])
@login_required
def delete_source(source_id: int):
    require_admin()

    source = db.get_or_404(LeadSource, source_id)

    if source.key in PROTECTED_SOURCE_KEYS:
        flash("Этот системный источник нельзя удалить: он используется логикой CRM.", "danger")
        return redirect(url_for("settings.index"))

    if source.leads.count() > 0:
        flash("Нельзя удалить источник, пока к нему привязаны заявки.", "danger")
        return redirect(url_for("settings.index"))

    db.session.delete(source)
    db.session.commit()

    flash("Источник удалён.", "success")
    return redirect(url_for("settings.index"))


def require_admin() -> None:
    if not current_user.is_admin:
        flash("Недостаточно прав. Настройки может менять только администратор.", "danger")
        abort(403)


def clean_optional_string(value: str | None) -> str | None:
    if value is None:
        return None

    cleaned = value.strip()

    return cleaned or None


def normalize_key(value: str) -> str:
    cleaned = value.strip().lower()
    cleaned = re.sub(r"[^a-z0-9_]+", "_", cleaned)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")

    return cleaned


def parse_int(value: str | None) -> int | None:
    if not value:
        return None

    try:
        return int(value)
    except ValueError:
        return None