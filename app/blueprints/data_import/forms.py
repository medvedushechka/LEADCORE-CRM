from __future__ import annotations

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileRequired
from wtforms import SelectField, SubmitField


class ImportCsvForm(FlaskForm):
    import_type = SelectField(
        "Что импортируем",
        choices=[
            ("customers", "Клиенты"),
            ("leads", "Заявки"),
        ],
        default="customers",
    )

    file = FileField(
        "CSV-файл",
        validators=[
            FileRequired(message="Выберите CSV-файл."),
        ],
    )

    submit = SubmitField("Импортировать")