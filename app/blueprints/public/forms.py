from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import HiddenField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, Optional


class PublicLeadForm(FlaskForm):
    full_name = StringField(
        "Ваше имя",
        validators=[
            DataRequired(message="Введите имя."),
            Length(max=160),
        ],
    )

    phone = StringField(
        "Телефон",
        validators=[
            DataRequired(message="Введите телефон."),
            Length(max=60),
        ],
    )

    email = StringField(
        "Email",
        validators=[
            Optional(),
            Email(message="Введите корректный email."),
            Length(max=180),
        ],
    )

    company_name = StringField(
        "Компания",
        validators=[
            Optional(),
            Length(max=180),
        ],
    )

    title = StringField(
        "Тема заявки",
        validators=[
            DataRequired(message="Введите тему заявки."),
            Length(max=220),
        ],
    )

    description = TextAreaField(
        "Описание задачи",
        validators=[
            Optional(),
            Length(max=4000),
        ],
    )

    bot_guard = HiddenField(
        "Не заполнять",
        validators=[Optional()],
    )

    form_started_at = HiddenField(
        "Время открытия формы",
        validators=[Optional()],
    )

    submit = SubmitField("Отправить заявку")