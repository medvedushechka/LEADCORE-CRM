from __future__ import annotations

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'instance' / 'leadcore.sqlite3'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    CRM_NAME = os.getenv("CRM_NAME", "LeadCore CRM")
    CRM_COMPANY_NAME = os.getenv("CRM_COMPANY_NAME", "Demo Company")
    CRM_PUBLIC_URL = os.getenv("CRM_PUBLIC_URL", "http://127.0.0.1:5000").rstrip("/")

    trusted_hosts_raw = os.getenv("TRUSTED_HOSTS", "")
    TRUSTED_HOSTS = [
        host.strip()
        for host in trusted_hosts_raw.split(",")
        if host.strip()
    ] or None

    upload_folder = Path(
        os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "instance" / "uploads"))
    )
    if not upload_folder.is_absolute():
        upload_folder = BASE_DIR / upload_folder

    UPLOAD_FOLDER = str(upload_folder.resolve())
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", str(16 * 1024 * 1024)))
    LIST_PAGE_SIZE = max(5, min(int(os.getenv("LIST_PAGE_SIZE", "20")), 100))

    PUBLIC_FORM_MIN_SECONDS = int(os.getenv("PUBLIC_FORM_MIN_SECONDS", "3"))
    PUBLIC_FORM_MAX_SUBMISSIONS = int(os.getenv("PUBLIC_FORM_MAX_SUBMISSIONS", "3"))
    PUBLIC_FORM_WINDOW_SECONDS = int(os.getenv("PUBLIC_FORM_WINDOW_SECONDS", "600"))

    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_ADMIN_CHAT_ID = os.getenv("TELEGRAM_ADMIN_CHAT_ID", "")


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class ProductionConfig(BaseConfig):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True


def get_config_class():
    env = os.getenv("FLASK_ENV", "development").lower()

    if env == "production":
        if not os.getenv("SECRET_KEY"):
            raise RuntimeError("Для production необходимо задать SECRET_KEY в переменных окружения.")
        return ProductionConfig

    return DevelopmentConfig