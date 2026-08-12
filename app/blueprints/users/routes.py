from __future__ import annotations

from flask import abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import User
from . import users_bp
from .forms import EmptyForm, PasswordResetForm, UserForm


@users_bp.before_request
@login_required
def require_admin():
    if not current_user.is_admin:
        abort(403)


@users_bp.route("/")
def index():
    query = request.args.get("q", "").strip()

    users_query = User.query

    if query:
        search_value = f"%{query}%"
        users_query = users_query.filter(
            db.or_(
                User.name.ilike(search_value),
                User.email.ilike(search_value),
                User.role.ilike(search_value),
            )
        )

    page = request.args.get("page", 1, type=int)
    pagination = (
        users_query
        .order_by(User.active.desc(), User.name.asc())
        .paginate(
            page=max(page, 1),
            per_page=current_app.config["LIST_PAGE_SIZE"],
            error_out=False,
        )
    )
    users = pagination.items

    action_form = EmptyForm()

    return render_template(
        "users/list.html",
        users=users,
        pagination=pagination,
        search_query=query,
        action_form=action_form,
    )


@users_bp.route("/new", methods=["GET", "POST"])
def create():
    form = UserForm()
    form.submit.label.text = "Создать пользователя"

    if form.validate_on_submit():
        user = User(
            name=form.name.data.strip(),
            email=form.email.data.strip().lower(),
            role=form.role.data,
            active=True,
        )

        if not form.password.data:
            flash("Введите пароль для нового пользователя.", "danger")
            return render_template("users/form.html", form=form, user=None)

        user.set_password(form.password.data)

        db.session.add(user)

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Пользователь с таким email уже существует.", "danger")
            return render_template("users/form.html", form=form, user=None)

        flash("Пользователь создан.", "success")
        return redirect(url_for("users.index"))

    return render_template(
        "users/form.html",
        form=form,
        user=None,
    )


@users_bp.route("/<int:user_id>/edit", methods=["GET", "POST"])
def edit(user_id: int):
    user = db.get_or_404(User, user_id)
    form = UserForm(obj=user)
    form.submit.label.text = "Сохранить изменения"

    if request.method == "GET":
        form.password.data = ""

    if form.validate_on_submit():
        if user.is_admin and form.role.data != "admin" and not has_other_active_admin(user.id):
            flash("Нельзя снять роль с последнего активного администратора.", "danger")
            return render_template("users/form.html", form=form, user=user)

        user.name = form.name.data.strip()
        user.email = form.email.data.strip().lower()
        user.role = form.role.data

        if form.password.data:
            user.set_password(form.password.data)

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Пользователь с таким email уже существует.", "danger")
            return render_template("users/form.html", form=form, user=user)

        flash("Пользователь обновлён.", "success")
        return redirect(url_for("users.index"))

    return render_template(
        "users/form.html",
        form=form,
        user=user,
    )


@users_bp.route("/<int:user_id>/activate", methods=["POST"])
def activate(user_id: int):
    form = EmptyForm()

    if not form.validate_on_submit():
        flash("Действие не выполнено. Обнови страницу и попробуй снова.", "danger")
        return redirect(url_for("users.index"))

    user = db.get_or_404(User, user_id)
    user.active = True

    db.session.commit()

    flash("Пользователь активирован.", "success")
    return redirect(url_for("users.index"))


@users_bp.route("/<int:user_id>/deactivate", methods=["POST"])
def deactivate(user_id: int):
    form = EmptyForm()

    if not form.validate_on_submit():
        flash("Действие не выполнено. Обнови страницу и попробуй снова.", "danger")
        return redirect(url_for("users.index"))

    user = db.get_or_404(User, user_id)

    if user.id == current_user.id:
        flash("Нельзя деактивировать самого себя.", "danger")
        return redirect(url_for("users.index"))

    user.active = False

    db.session.commit()

    flash("Пользователь деактивирован.", "success")
    return redirect(url_for("users.index"))


@users_bp.route("/<int:user_id>/password", methods=["POST"])
def reset_password(user_id: int):
    user = db.get_or_404(User, user_id)
    form = PasswordResetForm()

    if not form.validate_on_submit():
        flash("Пароль не изменён. Новый пароль должен быть не короче 8 символов.", "danger")
        return redirect(url_for("users.index"))

    user.set_password(form.password.data)

    db.session.commit()

    flash(f"Пароль пользователя {user.name} изменён.", "success")
    return redirect(url_for("users.index"))

def has_other_active_admin(user_id: int) -> bool:
    return (
        User.query
        .filter(
            User.id != user_id,
            User.role == "admin",
            User.active.is_(True),
        )
        .count()
        > 0
    )
