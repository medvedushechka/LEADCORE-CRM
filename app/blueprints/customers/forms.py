from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, TextAreaField
from wtforms.validators import Email, Length, Optional, DataRequired


class CustomerForm(FlaskForm):
    full_name = StringField(
        "Имя клиента",
        validators=[
            DataRequired(message="Введите имя клиента."),
            Length(max=160),
        ],
    )

    phone = StringField(
        "Телефон",
        validators=[
            Optional(),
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

    position = StringField(
        "Должность",
        validators=[
            Optional(),
            Length(max=120),
        ],
    )

    notes = TextAreaField(
        "Заметки",
        validators=[
            Optional(),
        ],
    )

    submit = SubmitField("Сохранить клиента")