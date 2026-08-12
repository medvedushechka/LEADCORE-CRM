from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import BooleanField, HiddenField, IntegerField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, Regexp


class AppSettingsForm(FlaskForm):
    crm_name = StringField(
        "Название CRM",
        validators=[
            DataRequired(message="Введите название CRM."),
            Length(max=120),
        ],
    )

    company_name = StringField(
        "Название компании",
        validators=[
            DataRequired(message="Введите название компании."),
            Length(max=180),
        ],
    )

    company_tagline = StringField(
        "Краткое описание",
        validators=[
            Optional(),
            Length(max=240),
        ],
    )

    submit = SubmitField("Сохранить настройки")


class LeadStatusForm(FlaskForm):
    status_id = HiddenField("ID")

    key = StringField(
        "Ключ",
        validators=[
            DataRequired(message="Введите ключ статуса."),
            Length(max=80),
        ],
    )

    title = StringField(
        "Название",
        validators=[
            DataRequired(message="Введите название статуса."),
            Length(max=120),
        ],
    )

    color = StringField(
        "Цвет",
        validators=[
            DataRequired(message="Выберите цвет."),
            Regexp(r"^#[0-9A-Fa-f]{6}$", message="Цвет должен быть в формате #RRGGBB."),
        ],
    )

    sort_order = IntegerField(
        "Порядок",
        validators=[
            DataRequired(message="Введите порядок."),
            NumberRange(min=0, max=9999),
        ],
    )

    is_final = BooleanField("Финальный статус")

    submit = SubmitField("Сохранить статус")


class LeadSourceForm(FlaskForm):
    source_id = HiddenField("ID")

    key = StringField(
        "Ключ",
        validators=[
            DataRequired(message="Введите ключ источника."),
            Length(max=80),
        ],
    )

    title = StringField(
        "Название",
        validators=[
            DataRequired(message="Введите название источника."),
            Length(max=120),
        ],
    )

    color = StringField(
        "Цвет",
        validators=[
            DataRequired(message="Выберите цвет."),
            Regexp(r"^#[0-9A-Fa-f]{6}$", message="Цвет должен быть в формате #RRGGBB."),
        ],
    )

    submit = SubmitField("Сохранить источник")