from __future__ import annotations

import json
from dataclasses import dataclass
from html import escape
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import current_app

from app.models import Lead


@dataclass
class TelegramResult:
    ok: bool
    message: str
    data: dict | None = None


def is_telegram_configured() -> bool:
    token = current_app.config.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = current_app.config.get("TELEGRAM_ADMIN_CHAT_ID", "").strip()

    return bool(token and chat_id)


def send_telegram_message(text: str) -> TelegramResult:
    token = current_app.config.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = current_app.config.get("TELEGRAM_ADMIN_CHAT_ID", "").strip()

    if not token:
        return TelegramResult(False, "Переменная TELEGRAM_BOT_TOKEN не задана.")

    if not chat_id:
        return TelegramResult(False, "Переменная TELEGRAM_ADMIN_CHAT_ID не задана.")

    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }

    return telegram_api_request("sendMessage", payload)


def get_telegram_updates() -> TelegramResult:
    token = current_app.config.get("TELEGRAM_BOT_TOKEN", "").strip()

    if not token:
        return TelegramResult(False, "Переменная TELEGRAM_BOT_TOKEN не задана.")

    return telegram_api_request("getUpdates", payload=None)


def notify_new_lead(lead: Lead, created_via: str = "CRM") -> TelegramResult:
    customer = lead.customer
    source_title = lead.source.title if lead.source else "Не указан"
    status_title = lead.status.title if lead.status else "Без статуса"

    lead_url = build_absolute_url(f"/leads/{lead.id}")

    lines = [
        "🆕 <b>Новая заявка</b>",
        "",
        f"<b>ID:</b> #{lead.id}",
        f"<b>Тема:</b> {html(lead.title)}",
        f"<b>Клиент:</b> {html(customer.full_name)}",
    ]

    if customer.company_name:
        lines.append(f"<b>Компания:</b> {html(customer.company_name)}")

    if customer.phone:
        lines.append(f"<b>Телефон:</b> {html(customer.phone)}")

    if customer.email:
        lines.append(f"<b>Email:</b> {html(customer.email)}")

    lines.extend(
        [
            f"<b>Источник:</b> {html(source_title)}",
            f"<b>Статус:</b> {html(status_title)}",
            f"<b>Создано через:</b> {html(created_via)}",
        ]
    )

    if lead.description:
        lines.extend(
            [
                "",
                "<b>Описание:</b>",
                html(lead.description[:700]),
            ]
        )

    if lead_url:
        lines.extend(
            [
                "",
                f'<a href="{html(lead_url)}">Открыть заявку в CRM</a>',
            ]
        )

    return send_telegram_message("\n".join(lines))


def build_absolute_url(path: str) -> str:
    public_url = current_app.config.get("CRM_PUBLIC_URL", "").strip().rstrip("/")

    if not public_url:
        return ""

    if not path.startswith("/"):
        path = f"/{path}"

    return f"{public_url}{path}"


def telegram_api_request(method: str, payload: dict | None = None) -> TelegramResult:
    token = current_app.config.get("TELEGRAM_BOT_TOKEN", "").strip()

    if not token:
        return TelegramResult(False, "Переменная TELEGRAM_BOT_TOKEN не задана.")

    url = f"https://api.telegram.org/bot{token}/{method}"

    data = None
    http_method = "GET"
    headers = {}

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        http_method = "POST"
        headers["Content-Type"] = "application/json"

    request = Request(
        url=url,
        data=data,
        headers=headers,
        method=http_method,
    )

    try:
        with urlopen(request, timeout=10) as response:
            raw_body = response.read().decode("utf-8")
            body = json.loads(raw_body)

            if not body.get("ok"):
                return TelegramResult(False, body.get("description", "Telegram API вернул ошибку."), body)

            return TelegramResult(True, "Запрос к Telegram выполнен.", body)

    except HTTPError as error:
        error_body = error.read().decode("utf-8", errors="ignore")
        return TelegramResult(False, f"Ошибка HTTP Telegram {error.code}: {error_body}")

    except URLError as error:
        return TelegramResult(False, f"Ошибка соединения с Telegram: {error.reason}")

    except TimeoutError:
        return TelegramResult(False, "Истекло время ожидания ответа Telegram.")

    except Exception as error:
        return TelegramResult(False, f"Неожиданная ошибка Telegram: {error}")


def html(value: str | None) -> str:
    return escape(value or "", quote=True)

