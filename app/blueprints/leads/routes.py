from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from flask import (
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required

from app.extensions import db
from app.models import (
    Customer,
    Lead,
    LeadAttachment,
    LeadComment,
    LeadSource,
    LeadStatus,
    LeadTask,
    User,
)
from app.services.activity import log_lead_activity
from app.services.customers import find_existing_customer, update_customer_empty_fields
from app.services.export import csv_response
from app.services.files import (
    delete_upload_file,
    resolve_upload_path,
    save_lead_attachment_file,
)
from . import leads_bp
from .forms import (
    LeadAttachmentForm,
    LeadCommentForm,
    LeadForm,
    LeadQuickUpdateForm,
    LeadTaskForm,
)


@leads_bp.route("/")
@login_required
def list_leads():
    status_key = request.args.get("status", "").strip()
    priority = request.args.get("priority", "").strip()
    query = request.args.get("q", "").strip()

    leads_query = (
        Lead.query
        .join(Customer, Lead.customer_id == Customer.id)
        .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
        .outerjoin(LeadSource, Lead.source_id == LeadSource.id)
        .filter(Lead.archived_at.is_(None))
        .order_by(Lead.created_at.desc())
    )

    if status_key:
        leads_query = leads_query.filter(LeadStatus.key == status_key)

    if priority == "attention":
        leads_query = leads_query.filter(Lead.priority.in_(["high", "urgent"]))
    elif priority in {"low", "normal", "high", "urgent"}:
        leads_query = leads_query.filter(Lead.priority == priority)
    else:
        priority = ""

    if query:
        search_value = f"%{query}%"
        leads_query = leads_query.filter(
            db.or_(
                Lead.title.ilike(search_value),
                Customer.full_name.ilike(search_value),
                Customer.company_name.ilike(search_value),
                Customer.phone.ilike(search_value),
                Customer.email.ilike(search_value),
            )
        )

    page = request.args.get("page", 1, type=int)
    pagination = leads_query.paginate(
        page=max(page, 1),
        per_page=current_app.config["LIST_PAGE_SIZE"],
        error_out=False,
    )
    leads = pagination.items
    statuses = LeadStatus.query.order_by(LeadStatus.sort_order.asc()).all()

    return render_template(
        "leads/list.html",
        leads=leads,
        pagination=pagination,
        statuses=statuses,
        selected_status=status_key,
        selected_priority=priority,
        search_query=query,
    )


@leads_bp.route("/export.csv")
@login_required
def export_leads_csv():
    status_key = request.args.get("status", "").strip()
    priority = request.args.get("priority", "").strip()
    query = request.args.get("q", "").strip()

    leads_query = (
        Lead.query
        .join(Customer, Lead.customer_id == Customer.id)
        .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
        .outerjoin(LeadSource, Lead.source_id == LeadSource.id)
        .filter(Lead.archived_at.is_(None))
        .order_by(Lead.created_at.desc())
    )

    if status_key:
        leads_query = leads_query.filter(LeadStatus.key == status_key)

    if priority == "attention":
        leads_query = leads_query.filter(Lead.priority.in_(["high", "urgent"]))
    elif priority in {"low", "normal", "high", "urgent"}:
        leads_query = leads_query.filter(Lead.priority == priority)
    else:
        priority = ""

    if query:
        search_value = f"%{query}%"
        leads_query = leads_query.filter(
            db.or_(
                Lead.title.ilike(search_value),
                Customer.full_name.ilike(search_value),
                Customer.company_name.ilike(search_value),
                Customer.phone.ilike(search_value),
                Customer.email.ilike(search_value),
            )
        )

    leads = leads_query.all()
    rows = []

    for lead in leads:
        rows.append(
            {
                "ID": lead.id,
                "Название заявки": lead.title,
                "Описание": lead.description or "",
                "Приоритет": priority_label(lead.priority),
                "Бюджет": str(lead.budget_amount or ""),
                "Статус": lead.status.title if lead.status else "",
                "Источник": lead.source.title if lead.source else "",
                "Клиент": lead.customer.full_name,
                "Компания": lead.customer.company_name or "",
                "Телефон": lead.customer.phone or "",
                "Email": lead.customer.email or "",
                "Ответственный": lead.assigned_to.name if lead.assigned_to else "",
                "Создана": lead.created_at.strftime("%d.%m.%Y %H:%M"),
                "Обновлена": lead.updated_at.strftime("%d.%m.%Y %H:%M"),
                "Закрыта": lead.closed_at.strftime("%d.%m.%Y %H:%M") if lead.closed_at else "",
            }
        )

    return csv_response(
        filename="leadcore_leads.csv",
        rows=rows,
        fieldnames=[
            "ID",
            "Название заявки",
            "Описание",
            "Приоритет",
            "Бюджет",
            "Статус",
            "Источник",
            "Клиент",
            "Компания",
            "Телефон",
            "Email",
            "Ответственный",
            "Создана",
            "Обновлена",
            "Закрыта",
        ],
    )


@leads_bp.route("/kanban")
@login_required
def kanban():
    statuses = LeadStatus.query.order_by(LeadStatus.sort_order.asc()).all()

    leads_by_status = {}

    for status in statuses:
        leads_by_status[status.id] = (
            Lead.query
            .filter(
                Lead.status_id == status.id,
                Lead.archived_at.is_(None),
            )
            .order_by(Lead.created_at.desc())
            .all()
        )

    leads_without_status = (
        Lead.query
        .filter(
            Lead.status_id.is_(None),
            Lead.archived_at.is_(None),
        )
        .order_by(Lead.created_at.desc())
        .all()
    )

    return render_template(
        "leads/kanban.html",
        statuses=statuses,
        leads_by_status=leads_by_status,
        leads_without_status=leads_without_status,
    )


@leads_bp.route("/archive")
@login_required
def archive():
    query = request.args.get("q", "").strip()

    leads_query = (
        Lead.query
        .join(Customer, Lead.customer_id == Customer.id)
        .outerjoin(LeadStatus, Lead.status_id == LeadStatus.id)
        .outerjoin(LeadSource, Lead.source_id == LeadSource.id)
        .filter(Lead.archived_at.isnot(None))
        .order_by(Lead.archived_at.desc())
    )

    if query:
        search_value = f"%{query}%"
        leads_query = leads_query.filter(
            db.or_(
                Lead.title.ilike(search_value),
                Customer.full_name.ilike(search_value),
                Customer.company_name.ilike(search_value),
                Customer.phone.ilike(search_value),
                Customer.email.ilike(search_value),
            )
        )

    page = request.args.get("page", 1, type=int)
    pagination = leads_query.paginate(
        page=max(page, 1),
        per_page=current_app.config["LIST_PAGE_SIZE"],
        error_out=False,
    )
    leads = pagination.items

    return render_template(
        "leads/archive.html",
        leads=leads,
        pagination=pagination,
        search_query=query,
    )


@leads_bp.route("/new", methods=["GET", "POST"])
@login_required
def create_lead():
    form = LeadForm()
    fill_lead_form_choices(form)

    if request.method == "GET":
        customer_id = request.args.get("customer_id", type=int)
        customer = db.session.get(Customer, customer_id) if customer_id else None

        if customer:
            form.customer_full_name.data = customer.full_name
            form.customer_phone.data = customer.phone or ""
            form.customer_email.data = customer.email or ""
            form.customer_company_name.data = customer.company_name or ""
            form.customer_position.data = customer.position or ""
            form.customer_notes.data = customer.notes or ""

    if request.method == "POST" and not form.validate():
        flash("Заявка не создана. Проверь поля формы ниже.", "danger")

    if form.validate_on_submit():
        customer_phone = clean_optional_string(form.customer_phone.data)
        customer_email = clean_optional_string(form.customer_email.data)
        customer = find_existing_customer(
            email=customer_email,
            phone=customer_phone,
        )

        if customer:
            update_customer_empty_fields(
                customer=customer,
                full_name=form.customer_full_name.data,
                phone=customer_phone,
                email=customer_email,
                company_name=form.customer_company_name.data,
                position=form.customer_position.data,
                notes=form.customer_notes.data,
            )
        else:
            customer = Customer(
                full_name=form.customer_full_name.data.strip(),
                phone=customer_phone,
                email=customer_email,
                company_name=clean_optional_string(form.customer_company_name.data),
                position=clean_optional_string(form.customer_position.data),
                notes=clean_optional_string(form.customer_notes.data),
            )
            db.session.add(customer)

        assigned_to_id = form.assigned_to_id.data or None

        lead = Lead(
            title=form.title.data.strip(),
            description=clean_optional_string(form.description.data),
            priority=form.priority.data,
            budget_amount=parse_budget(form.budget_amount.data),
            customer=customer,
            status_id=form.status_id.data,
            source_id=form.source_id.data,
            assigned_to_id=assigned_to_id,
            created_by_id=current_user.id,
        )

        initial_status = db.session.get(LeadStatus, form.status_id.data)
        lead.sync_closed_state(bool(initial_status and initial_status.is_final))

        db.session.add(lead)
        db.session.flush()

        log_lead_activity(
            lead=lead,
            action="lead_created",
            message="Заявка создана вручную.",
        )

        db.session.commit()

        flash("Заявка создана.", "success")

        return redirect(url_for("leads.detail", lead_id=lead.id))

    return render_template("leads/form.html", form=form)


@leads_bp.route("/<int:lead_id>")
@login_required
def detail(lead_id: int):
    lead = db.get_or_404(Lead, lead_id)

    quick_form = LeadQuickUpdateForm()
    fill_quick_update_form_choices(quick_form)
    quick_form.status_id.data = lead.status_id or 0
    quick_form.priority.data = lead.priority
    quick_form.assigned_to_id.data = lead.assigned_to_id or 0

    comment_form = LeadCommentForm()

    task_form = LeadTaskForm()
    fill_task_form_choices(task_form)
    task_form.assigned_to_id.data = lead.assigned_to_id or 0

    attachment_form = LeadAttachmentForm()

    comments = lead.comments.order_by(db.desc("created_at")).all()
    tasks = lead.tasks.order_by(LeadTask.is_completed.asc(), db.desc("created_at")).all()
    attachments = lead.attachments.order_by(db.desc("created_at")).all()
    activities = lead.activity_logs.order_by(db.desc("created_at")).all()

    return render_template(
        "leads/detail.html",
        lead=lead,
        comments=comments,
        tasks=tasks,
        attachments=attachments,
        activities=activities,
        quick_form=quick_form,
        comment_form=comment_form,
        task_form=task_form,
        attachment_form=attachment_form,
    )


@leads_bp.route("/<int:lead_id>/edit", methods=["GET", "POST"])
@login_required
def edit_lead(lead_id: int):
    lead = db.get_or_404(Lead, lead_id)

    if lead.is_archived:
        flash("Архивную заявку нельзя редактировать. Сначала восстанови её.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    form = LeadForm()
    fill_lead_form_choices(form)

    form.submit.label.text = "Сохранить изменения"

    if request.method == "GET":
        populate_lead_form(form, lead)

    if request.method == "POST" and not form.validate():
        flash("Изменения не сохранены. Проверь поля формы ниже.", "danger")

    if form.validate_on_submit():
        changes = collect_lead_edit_changes(lead, form)

        new_status = db.session.get(LeadStatus, form.status_id.data)

        lead.title = form.title.data.strip()
        lead.description = clean_optional_string(form.description.data)
        lead.priority = form.priority.data
        lead.budget_amount = parse_budget(form.budget_amount.data)
        lead.status_id = form.status_id.data
        lead.source_id = form.source_id.data
        lead.assigned_to_id = form.assigned_to_id.data or None

        lead.sync_closed_state(bool(new_status and new_status.is_final))

        lead.customer.full_name = form.customer_full_name.data.strip()
        lead.customer.phone = clean_optional_string(form.customer_phone.data)
        lead.customer.email = clean_optional_string(form.customer_email.data)
        lead.customer.company_name = clean_optional_string(form.customer_company_name.data)
        lead.customer.position = clean_optional_string(form.customer_position.data)
        lead.customer.notes = clean_optional_string(form.customer_notes.data)

        if changes:
            log_lead_activity(
                lead=lead,
                action="lead_edited",
                message="Отредактированы поля: " + "; ".join(changes) + ".",
            )
        else:
            log_lead_activity(
                lead=lead,
                action="lead_edited",
                message="Форма сохранена без видимых изменений.",
            )

        db.session.commit()

        flash("Заявка обновлена.", "success")

        return redirect(url_for("leads.detail", lead_id=lead.id))

    return render_template(
        "leads/edit.html",
        form=form,
        lead=lead,
    )


@leads_bp.route("/<int:lead_id>/update", methods=["POST"])
@login_required
def update_lead(lead_id: int):
    lead = db.get_or_404(Lead, lead_id)

    if lead.is_archived:
        flash("Архивная заявка восстановлена не была. Сначала восстанови заявку из архива.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    form = LeadQuickUpdateForm()
    fill_quick_update_form_choices(form)

    if not form.validate_on_submit():
        flash("Изменения не сохранены. Проверь поля управления заявкой.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    old_status_title = lead.status.title if lead.status else "Без статуса"
    old_priority = lead.priority
    old_assigned_name = lead.assigned_to.name if lead.assigned_to else "Не назначен"

    new_status = db.session.get(LeadStatus, form.status_id.data)
    new_assigned_to_id = form.assigned_to_id.data or None
    new_assigned_user = db.session.get(User, new_assigned_to_id) if new_assigned_to_id else None

    lead.status_id = form.status_id.data
    lead.priority = form.priority.data
    lead.assigned_to_id = new_assigned_to_id

    lead.sync_closed_state(bool(new_status and new_status.is_final))

    new_status_title = new_status.title if new_status else "Без статуса"
    new_assigned_name = new_assigned_user.name if new_assigned_user else "Не назначен"

    changes = []

    if old_status_title != new_status_title:
        changes.append(f"статус: {old_status_title} → {new_status_title}")

    if old_priority != lead.priority:
        changes.append(f"приоритет: {priority_label(old_priority)} → {priority_label(lead.priority)}")

    if old_assigned_name != new_assigned_name:
        changes.append(f"ответственный: {old_assigned_name} → {new_assigned_name}")

    if changes:
        log_lead_activity(
            lead=lead,
            action="lead_updated",
            message="Изменены поля: " + "; ".join(changes) + ".",
        )

    db.session.commit()

    flash("Заявка обновлена.", "success")

    return redirect(url_for("leads.detail", lead_id=lead.id))


@leads_bp.route("/<int:lead_id>/move", methods=["POST"])
@login_required
def move_lead(lead_id: int):
    lead = db.get_or_404(Lead, lead_id)

    if lead.is_archived:
        return jsonify(
            {
                "ok": False,
                "message": "Архивную заявку нельзя перемещать по канбану.",
            }
        ), 400

    payload = request.get_json(silent=True) or {}
    status_id = payload.get("status_id")

    if status_id in (None, "", 0, "0"):
        new_status = None
    else:
        try:
            normalized_status_id = int(status_id)
        except (TypeError, ValueError):
            return jsonify({"ok": False, "message": "Некорректный статус."}), 400

        new_status = db.session.get(LeadStatus, normalized_status_id)

        if not new_status:
            return jsonify({"ok": False, "message": "Статус не найден."}), 404

    old_status_title = lead.status.title if lead.status else "Без статуса"
    new_status_title = new_status.title if new_status else "Без статуса"
    new_status_id = new_status.id if new_status else None

    if lead.status_id == new_status_id:
        return jsonify({"ok": True, "message": "Статус не изменился."})

    lead.status_id = new_status_id
    lead.sync_closed_state(bool(new_status and new_status.is_final))

    log_lead_activity(
        lead=lead,
        action="lead_moved",
        message=f"Заявка перемещена: {old_status_title} → {new_status_title}.",
    )

    db.session.commit()

    return jsonify(
        {
            "ok": True,
            "message": "Статус заявки обновлён.",
            "lead_id": lead.id,
            "status_id": new_status_id,
            "status_title": new_status_title,
        }
    )


@leads_bp.route("/<int:lead_id>/archive", methods=["POST"])
@login_required
def archive_lead(lead_id: int):
    lead = db.get_or_404(Lead, lead_id)

    if lead.is_archived:
        flash("Заявка уже находится в архиве.", "warning")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    lead.archive(user_id=current_user.id)

    log_lead_activity(
        lead=lead,
        action="lead_archived",
        message=f"Заявка отправлена в архив пользователем {current_user.name}.",
    )

    db.session.commit()

    flash("Заявка отправлена в архив.", "success")

    return redirect(url_for("leads.list_leads"))


@leads_bp.route("/<int:lead_id>/restore", methods=["POST"])
@login_required
def restore_lead(lead_id: int):
    lead = db.get_or_404(Lead, lead_id)

    if not lead.is_archived:
        flash("Заявка не находится в архиве.", "warning")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    lead.restore_from_archive()

    log_lead_activity(
        lead=lead,
        action="lead_restored",
        message=f"Заявка восстановлена из архива пользователем {current_user.name}.",
    )

    db.session.commit()

    flash("Заявка восстановлена из архива.", "success")

    return redirect(url_for("leads.detail", lead_id=lead.id))


@leads_bp.route("/<int:lead_id>/comments", methods=["POST"])
@login_required
def add_comment(lead_id: int):
    lead = db.get_or_404(Lead, lead_id)

    if lead.is_archived:
        flash("Архивную заявку нельзя изменять. Сначала восстанови её.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    form = LeadCommentForm()

    if not form.validate_on_submit():
        flash("Комментарий не добавлен. Введите текст комментария.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    comment = LeadComment(
        lead_id=lead.id,
        user_id=current_user.id,
        body=form.body.data.strip(),
    )

    db.session.add(comment)
    db.session.flush()

    log_lead_activity(
        lead=lead,
        action="comment_created",
        message=f"Добавлен комментарий: {comment.body[:160]}",
    )

    db.session.commit()

    flash("Комментарий добавлен.", "success")

    return redirect(url_for("leads.detail", lead_id=lead.id))


@leads_bp.route("/<int:lead_id>/tasks", methods=["POST"])
@login_required
def add_task(lead_id: int):
    lead = db.get_or_404(Lead, lead_id)

    if lead.is_archived:
        flash("Нельзя создавать задачи в архивной заявке.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    form = LeadTaskForm()
    fill_task_form_choices(form)

    if not form.validate_on_submit():
        flash("Задача не создана. Проверь поля задачи.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    assigned_to_id = form.assigned_to_id.data or None

    task = LeadTask(
        lead_id=lead.id,
        assigned_to_id=assigned_to_id,
        title=form.title.data.strip(),
        description=clean_optional_string(form.description.data),
        due_at=parse_due_at(form.due_at.data),
    )

    db.session.add(task)
    db.session.flush()

    assigned_user = db.session.get(User, assigned_to_id) if assigned_to_id else None
    assigned_name = assigned_user.name if assigned_user else "Не назначен"

    log_lead_activity(
        lead=lead,
        action="task_created",
        message=f"Создана задача: {task.title}. Ответственный: {assigned_name}.",
    )

    db.session.commit()

    flash("Задача создана.", "success")

    return redirect(url_for("leads.detail", lead_id=lead.id))


@leads_bp.route("/<int:lead_id>/tasks/<int:task_id>/complete", methods=["POST"])
@login_required
def complete_task(lead_id: int, task_id: int):
    lead = db.get_or_404(Lead, lead_id)

    if lead.is_archived:
        flash("Задачи архивной заявки нельзя менять. Сначала восстанови её.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    task = LeadTask.query.filter_by(id=task_id, lead_id=lead.id).first_or_404()

    if not task.is_completed:
        task.mark_completed()

        log_lead_activity(
            lead=lead,
            action="task_completed",
            message=f"Задача выполнена: {task.title}.",
        )

        db.session.commit()
        flash("Задача отмечена выполненной.", "success")

    return redirect(url_for("leads.detail", lead_id=lead.id))


@leads_bp.route("/<int:lead_id>/tasks/<int:task_id>/reopen", methods=["POST"])
@login_required
def reopen_task(lead_id: int, task_id: int):
    lead = db.get_or_404(Lead, lead_id)

    if lead.is_archived:
        flash("Задачи архивной заявки нельзя менять. Сначала восстанови её.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    task = LeadTask.query.filter_by(id=task_id, lead_id=lead.id).first_or_404()

    if task.is_completed:
        task.mark_open()

        log_lead_activity(
            lead=lead,
            action="task_reopened",
            message=f"Задача возвращена в работу: {task.title}.",
        )

        db.session.commit()
        flash("Задача возвращена в работу.", "success")

    return redirect(url_for("leads.detail", lead_id=lead.id))


@leads_bp.route("/<int:lead_id>/attachments", methods=["POST"])
@login_required
def upload_attachment(lead_id: int):
    lead = db.get_or_404(Lead, lead_id)

    if lead.is_archived:
        flash("Нельзя загружать файлы в архивную заявку.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    form = LeadAttachmentForm()

    if not form.validate_on_submit():
        flash("Файл не загружен. Выберите файл.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    try:
        file_data = save_lead_attachment_file(form.file.data, lead.id)
    except ValueError as error:
        flash(str(error), "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    attachment = LeadAttachment(
        lead_id=lead.id,
        uploaded_by_id=current_user.id,
        original_filename=file_data["original_filename"],
        stored_filename=file_data["stored_filename"],
        storage_path=file_data["storage_path"],
        mime_type=file_data["mime_type"],
        size_bytes=file_data["size_bytes"],
    )

    db.session.add(attachment)
    db.session.flush()

    log_lead_activity(
        lead=lead,
        action="attachment_uploaded",
        message=f"Загружен файл: {attachment.original_filename}.",
    )

    db.session.commit()

    flash("Файл загружен.", "success")

    return redirect(url_for("leads.detail", lead_id=lead.id))


@leads_bp.route("/<int:lead_id>/attachments/<int:attachment_id>/download")
@login_required
def download_attachment(lead_id: int, attachment_id: int):
    lead = db.get_or_404(Lead, lead_id)
    attachment = LeadAttachment.query.filter_by(
        id=attachment_id,
        lead_id=lead.id,
    ).first_or_404()

    try:
        file_path = resolve_upload_path(attachment.storage_path)
    except ValueError:
        abort(404)

    if not file_path.exists():
        flash("Файл не найден на диске.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    return send_file(
        file_path,
        as_attachment=True,
        download_name=attachment.original_filename,
        mimetype=attachment.mime_type,
    )


@leads_bp.route("/<int:lead_id>/attachments/<int:attachment_id>/delete", methods=["POST"])
@login_required
def delete_attachment(lead_id: int, attachment_id: int):
    lead = db.get_or_404(Lead, lead_id)

    if lead.is_archived:
        flash("Файлы архивной заявки нельзя удалять. Сначала восстанови её.", "danger")
        return redirect(url_for("leads.detail", lead_id=lead.id))

    attachment = LeadAttachment.query.filter_by(
        id=attachment_id,
        lead_id=lead.id,
    ).first_or_404()

    original_filename = attachment.original_filename
    storage_path = attachment.storage_path

    db.session.delete(attachment)

    log_lead_activity(
        lead=lead,
        action="attachment_deleted",
        message=f"Удалён файл: {original_filename}.",
    )

    db.session.commit()

    try:
        delete_upload_file(storage_path)
    except ValueError:
        current_app.logger.warning("Invalid attachment path while deleting: %s", storage_path)

    flash("Файл удалён.", "success")

    return redirect(url_for("leads.detail", lead_id=lead.id))


def fill_lead_form_choices(form: LeadForm) -> None:
    statuses = LeadStatus.query.order_by(LeadStatus.sort_order.asc()).all()
    sources = LeadSource.query.order_by(LeadSource.title.asc()).all()
    users = User.query.filter_by(active=True).order_by(User.name.asc()).all()

    if not statuses:
        abort(500, "Не найдены статусы заявок. Выполните команду: flask seed-dev")

    if not sources:
        abort(500, "Не найдены источники заявок. Выполните команду: flask seed-dev")

    form.status_id.choices = [(status.id, status.title) for status in statuses]
    form.source_id.choices = [(source.id, source.title) for source in sources]
    form.assigned_to_id.choices = [(0, "Не назначен")] + [
        (user.id, f"{user.name} · {user.email}") for user in users
    ]


def fill_quick_update_form_choices(form: LeadQuickUpdateForm) -> None:
    statuses = LeadStatus.query.order_by(LeadStatus.sort_order.asc()).all()
    users = User.query.filter_by(active=True).order_by(User.name.asc()).all()

    if not statuses:
        abort(500, "Не найдены статусы заявок. Выполните команду: flask seed-dev")

    form.status_id.choices = [(status.id, status.title) for status in statuses]
    form.assigned_to_id.choices = [(0, "Не назначен")] + [
        (user.id, f"{user.name} · {user.email}") for user in users
    ]


def fill_task_form_choices(form: LeadTaskForm) -> None:
    users = User.query.filter_by(active=True).order_by(User.name.asc()).all()

    form.assigned_to_id.choices = [(0, "Не назначен")] + [
        (user.id, f"{user.name} · {user.email}") for user in users
    ]


def populate_lead_form(form: LeadForm, lead: Lead) -> None:
    form.title.data = lead.title
    form.description.data = lead.description
    form.priority.data = lead.priority
    form.budget_amount.data = str(lead.budget_amount) if lead.budget_amount is not None else ""
    form.status_id.data = lead.status_id or 0
    form.source_id.data = lead.source_id or 0
    form.assigned_to_id.data = lead.assigned_to_id or 0

    form.customer_full_name.data = lead.customer.full_name
    form.customer_phone.data = lead.customer.phone
    form.customer_email.data = lead.customer.email
    form.customer_company_name.data = lead.customer.company_name
    form.customer_position.data = lead.customer.position
    form.customer_notes.data = lead.customer.notes


def collect_lead_edit_changes(lead: Lead, form: LeadForm) -> list[str]:
    changes = []

    status = db.session.get(LeadStatus, form.status_id.data)
    source = db.session.get(LeadSource, form.source_id.data)
    assigned_user = db.session.get(User, form.assigned_to_id.data) if form.assigned_to_id.data else None

    old_status = lead.status.title if lead.status else "Без статуса"
    new_status = status.title if status else "Без статуса"

    old_source = lead.source.title if lead.source else "Без источника"
    new_source = source.title if source else "Без источника"

    old_assigned = lead.assigned_to.name if lead.assigned_to else "Не назначен"
    new_assigned = assigned_user.name if assigned_user else "Не назначен"

    if lead.title != form.title.data.strip():
        changes.append("название заявки")

    if (lead.description or "") != (form.description.data or "").strip():
        changes.append("описание")

    if lead.priority != form.priority.data:
        changes.append(f"приоритет: {priority_label(lead.priority)} → {priority_label(form.priority.data)}")

    if str(lead.budget_amount or "") != str(parse_budget(form.budget_amount.data) or ""):
        changes.append("бюджет")

    if old_status != new_status:
        changes.append(f"статус: {old_status} → {new_status}")

    if old_source != new_source:
        changes.append(f"источник: {old_source} → {new_source}")

    if old_assigned != new_assigned:
        changes.append(f"ответственный: {old_assigned} → {new_assigned}")

    if lead.customer.full_name != form.customer_full_name.data.strip():
        changes.append("имя клиента")

    if (lead.customer.phone or "") != (form.customer_phone.data or "").strip():
        changes.append("телефон клиента")

    if (lead.customer.email or "") != (form.customer_email.data or "").strip():
        changes.append("email клиента")

    if (lead.customer.company_name or "") != (form.customer_company_name.data or "").strip():
        changes.append("компания клиента")

    if (lead.customer.position or "") != (form.customer_position.data or "").strip():
        changes.append("должность клиента")

    if (lead.customer.notes or "") != (form.customer_notes.data or "").strip():
        changes.append("заметки клиента")

    return changes


def clean_optional_string(value: str | None) -> str | None:
    if value is None:
        return None

    cleaned = value.strip()

    return cleaned or None


def parse_budget(value: str | None) -> Decimal | None:
    if not value:
        return None

    cleaned = value.strip()

    if not cleaned:
        return None

    return Decimal(cleaned)


def parse_due_at(value: str | None):
    if not value:
        return None

    cleaned = value.strip()

    if not cleaned:
        return None

    accepted_formats = [
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d %H:%M",
        "%d.%m.%Y %H:%M",
    ]

    for date_format in accepted_formats:
        try:
            return datetime.strptime(cleaned, date_format)
        except ValueError:
            continue

    flash("Срок задачи не распознан. Задача создана без срока.", "warning")

    return None


def priority_label(priority: str | None) -> str:
    labels = {
        "low": "Низкий",
        "normal": "Обычный",
        "high": "Высокий",
        "urgent": "Срочный",
    }

    return labels.get(priority or "", priority or "—")