from __future__ import annotations

from flask import abort, flash, redirect, render_template, send_file, url_for
from flask_login import current_user, login_required

from app.services.backups import create_backup, delete_backup, list_backups, resolve_backup_path
from . import backups_bp
from .forms import BackupActionForm


@backups_bp.before_request
@login_required
def require_admin():
    if not current_user.is_admin:
        abort(403)


@backups_bp.route("/")
def index():
    action_form = BackupActionForm()
    backups = list_backups()

    return render_template(
        "backups/index.html",
        backups=backups,
        action_form=action_form,
    )


@backups_bp.route("/create", methods=["POST"])
def create():
    form = BackupActionForm()

    if not form.validate_on_submit():
        flash("Бэкап не создан. Обновите страницу и попробуйте снова.", "danger")
        return redirect(url_for("backups.index"))

    try:
        backup = create_backup()
    except ValueError as error:
        flash(str(error), "danger")
        return redirect(url_for("backups.index"))

    flash(f"Бэкап создан: {backup.filename}", "success")
    return redirect(url_for("backups.index"))


@backups_bp.route("/<path:filename>/download")
def download(filename: str):
    try:
        backup_path = resolve_backup_path(filename)
    except ValueError:
        abort(404)

    if not backup_path.exists():
        abort(404)

    return send_file(
        backup_path,
        as_attachment=True,
        download_name=backup_path.name,
        mimetype="application/zip",
    )


@backups_bp.route("/<path:filename>/delete", methods=["POST"])
def delete(filename: str):
    form = BackupActionForm()

    if not form.validate_on_submit():
        flash("Бэкап не удалён. Обновите страницу и попробуйте снова.", "danger")
        return redirect(url_for("backups.index"))

    try:
        delete_backup(filename)
    except ValueError:
        abort(404)

    flash("Бэкап удалён.", "success")
    return redirect(url_for("backups.index"))