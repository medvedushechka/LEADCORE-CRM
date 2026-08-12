from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import HiddenField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, Length, Optional


class UserForm(FlaskForm):
    name = StringField(
        "Имя",
        validators=[
            DataRequired(message="Введите имя пользователя."),
            Length(max=120),
        ],
    )

    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Введите email."),
            Email(message="Введите корректный email."),
            Length(max=180),
        ],
    )

    role = SelectField(
        "Роль",
        choices=[
            ("manager", "Менеджер"),
            ("admin", "Администратор"),
        ],
        validators=[
            DataRequired(message="Выберите роль."),
        ],
    )

    password = PasswordField(
        "Пароль",
        validators=[
            Optional(),
            Length(min=8, max=128, message="Пароль должен быть от 8 до 128 символов."),
        ],
    )

    submit = SubmitField("Сохранить пользователя")


class PasswordResetForm(FlaskForm):
    user_id = HiddenField("ID")

    password = PasswordField(
        "Новый пароль",
        validators=[
            DataRequired(message="Введите новый пароль."),
            Length(min=8, max=128, message="Пароль должен быть от 8 до 128 символов."),
        ],
    )

    submit = SubmitField("Сменить пароль")


class EmptyForm(FlaskForm):
    submit = SubmitField("Подтвердить")