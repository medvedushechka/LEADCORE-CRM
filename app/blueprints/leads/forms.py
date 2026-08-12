from __future__ import annotations

from decimal import Decimal, InvalidOperation

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileRequired
from wtforms import SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, Optional, ValidationError


class LeadForm(FlaskForm):
    title = StringField(
        "Название заявки",
        validators=[
            DataRequired(message="Введите название заявки."),
            Length(max=220),
        ],
    )

    description = TextAreaField(
        "Описание",
        validators=[Optional()],
    )

    priority = SelectField(
        "Приоритет",
        choices=[
            ("low", "Низкий"),
            ("normal", "Обычный"),
            ("high", "Высокий"),
            ("urgent", "Срочный"),
        ],
        default="normal",
        validators=[DataRequired(message="Выберите приоритет.")],
    )

    budget_amount = StringField(
        "Бюджет",
        validators=[
            Optional(),
            Length(max=40),
        ],
    )

    status_id = SelectField(
        "Статус",
        coerce=int,
        validators=[DataRequired(message="Выберите статус.")],
    )

    source_id = SelectField(
        "Источник",
        coerce=int,
        validators=[DataRequired(message="Выберите источник.")],
    )

    assigned_to_id = SelectField(
        "Ответственный",
        coerce=int,
        validators=[Optional()],
    )

    customer_full_name = StringField(
        "Имя клиента",
        validators=[
            DataRequired(message="Введите имя клиента."),
            Length(max=160),
        ],
    )

    customer_phone = StringField(
        "Телефон клиента",
        validators=[
            Optional(),
            Length(max=60),
        ],
    )

    customer_email = StringField(
        "Email клиента",
        validators=[
            Optional(),
            Email(message="Введите корректный email."),
            Length(max=180),
        ],
    )

    customer_company_name = StringField(
        "Компания",
        validators=[
            Optional(),
            Length(max=180),
        ],
    )

    customer_position = StringField(
        "Должность",
        validators=[
            Optional(),
            Length(max=120),
        ],
    )

    customer_notes = TextAreaField(
        "Заметки о клиенте",
        validators=[Optional()],
    )

    submit = SubmitField("Создать заявку")

    def validate_budget_amount(self, field) -> None:
        raw_value = (field.data or "").strip()

        if not raw_value:
            return

        normalized_value = raw_value.replace(" ", "").replace(",", ".")

        try:
            value = Decimal(normalized_value)
        except InvalidOperation as exc:
            raise ValidationError("Введите бюджет числом, например 1200 или 1200.50.") from exc

        if value < 0:
            raise ValidationError("Бюджет не может быть отрицательным.")

        field.data = str(value)


class LeadQuickUpdateForm(FlaskForm):
    status_id = SelectField(
        "Статус",
        coerce=int,
        validators=[DataRequired(message="Выберите статус.")],
    )

    priority = SelectField(
        "Приоритет",
        choices=[
            ("low", "Низкий"),
            ("normal", "Обычный"),
            ("high", "Высокий"),
            ("urgent", "Срочный"),
        ],
        validators=[DataRequired(message="Выберите приоритет.")],
    )

    assigned_to_id = SelectField(
        "Ответственный",
        coerce=int,
        validators=[Optional()],
    )

    submit = SubmitField("Сохранить изменения")


class LeadCommentForm(FlaskForm):
    body = TextAreaField(
        "Комментарий",
        validators=[
            DataRequired(message="Введите комментарий."),
            Length(max=4000, message="Комментарий слишком длинный."),
        ],
    )

    submit = SubmitField("Добавить комментарий")


class LeadTaskForm(FlaskForm):
    title = StringField(
        "Задача",
        validators=[
            DataRequired(message="Введите название задачи."),
            Length(max=220),
        ],
    )

    description = TextAreaField(
        "Описание задачи",
        validators=[Optional()],
    )

    assigned_to_id = SelectField(
        "Ответственный",
        coerce=int,
        validators=[Optional()],
    )

    due_at = StringField(
        "Срок",
        validators=[
            Optional(),
            Length(max=40),
        ],
    )

    submit = SubmitField("Создать задачу")


class LeadAttachmentForm(FlaskForm):
    file = FileField(
        "Файл",
        validators=[
            FileRequired(message="Выберите файл."),
        ],
    )

    submit = SubmitField("Загрузить файл")