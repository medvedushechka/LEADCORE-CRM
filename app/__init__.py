from __future__ import annotations

from flask import Flask, jsonify, render_template, request, url_for

from config import get_config_class
from app.extensions import csrf, db, login_manager, migrate


def create_app() -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(get_config_class())

    _ensure_instance_folder(app)

    register_models()
    register_extensions(app)
    register_blueprints(app)
    register_template_globals(app)
    register_healthcheck(app)
    register_security_headers(app)
    register_error_handlers(app)
    register_commands(app)

    return app


def _ensure_instance_folder(app: Flask) -> None:
    from pathlib import Path

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)


def register_models() -> None:
    from app import models  # noqa: F401


def register_extensions(app: Flask) -> None:
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)


def register_blueprints(app: Flask) -> None:
    from app.blueprints.auth import auth_bp
    from app.blueprints.backups import backups_bp
    from app.blueprints.customers import customers_bp
    from app.blueprints.dashboard import dashboard_bp
    from app.blueprints.data_import import data_import_bp
    from app.blueprints.leads import leads_bp
    from app.blueprints.public import public_bp
    from app.blueprints.reports import reports_bp
    from app.blueprints.search import search_bp
    from app.blueprints.settings import settings_bp
    from app.blueprints.tasks import tasks_bp
    from app.blueprints.users import users_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(leads_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(customers_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(data_import_bp)
    app.register_blueprint(backups_bp)
    app.register_blueprint(settings_bp)


def register_template_globals(app: Flask) -> None:
    @app.context_processor
    def inject_crm_globals():
        def page_url(page: int) -> str:
            args = request.args.to_dict(flat=True)
            args["page"] = max(int(page), 1)
            return url_for(request.endpoint, **args)

        from sqlalchemy.exc import SQLAlchemyError

        from app.models import AppSettings

        fallback_crm_name = app.config.get("CRM_NAME", "LeadCore CRM")
        fallback_company_name = app.config.get("CRM_COMPANY_NAME", "Demo Company")

        try:
            settings = AppSettings.query.order_by(AppSettings.id.asc()).first()
        except SQLAlchemyError:
            db.session.rollback()
            settings = None

        if not settings:
            return {
                "crm_name": fallback_crm_name,
                "crm_company_name": fallback_company_name,
                "crm_company_tagline": "Система управления заявками и клиентами.",
                "page_url": page_url,
            }

        return {
            "crm_name": settings.crm_name,
            "crm_company_name": settings.company_name,
            "crm_company_tagline": settings.company_tagline,
            "page_url": page_url,
        }


def register_healthcheck(app: Flask) -> None:
    @app.get("/health")
    def healthcheck():
        from sqlalchemy import text
        from sqlalchemy.exc import SQLAlchemyError

        try:
            db.session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            app.logger.exception("Проверка доступности базы данных завершилась ошибкой.")
            return jsonify({"status": "error", "database": "unavailable"}), 503

        return jsonify({"status": "ok", "database": "ok"})


def register_security_headers(app: Flask) -> None:
    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "font-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'self'; "
            "form-action 'self'",
        )

        if app.config.get("SESSION_COOKIE_SECURE"):
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )

        return response


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def request_entity_too_large(error):
        return render_template("errors/413.html"), 413

    @app.errorhandler(500)
    def internal_server_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500


def register_commands(app: Flask) -> None:
    from app.commands import register_commands as register_app_commands

    register_app_commands(app)