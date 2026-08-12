from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import SubmitField


class BackupActionForm(FlaskForm):
    submit = SubmitField("Подтвердить")