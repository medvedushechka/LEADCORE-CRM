from __future__ import annotations

from flask import abort, flash, render_template
from flask_login import current_user, login_required

from app.services.csv_templates import build_csv_template_response
from app.services.imports import import_csv_file
from . import data_import_bp
from .forms import ImportCsvForm


@data_import_bp.before_request
@login_required
def require_admin():
    if not current_user.is_admin:
        abort(403)


@data_import_bp.route("/", methods=["GET", "POST"])
def index():
    form = ImportCsvForm()
    result = None

    if form.validate_on_submit():
        try:
            result = import_csv_file(
                file_storage=form.file.data,
                import_type=form.import_type.data,
                current_user_id=current_user.id,
            )
        except ValueError as error:
            flash(str(error), "danger")
        else:
            flash("Импорт завершён.", "success")

    return render_template(
        "data_import/index.html",
        form=form,
        result=result,
    )


@data_import_bp.route("/templates/customers.csv")
def customers_template():
    return build_csv_template_response("customers")


@data_import_bp.route("/templates/leads.csv")
def leads_template():
    return build_csv_template_response("leads")