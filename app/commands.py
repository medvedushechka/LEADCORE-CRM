from __future__ import annotations

import os
import secrets

import click
from flask import Flask
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    ActivityLog,
    AppSettings,
    Customer,
    Lead,
    LeadAttachment,
    LeadComment,
    LeadSource,
    LeadStatus,
    LeadTask,
    User,
)
from app.services.telegram import get_telegram_updates, send_telegram_message


DEFAULT_ADMIN_EMAIL = "admin@leadcore.dev"

AVAILABLE_ROLES = ("admin", "manager")


def register_commands(app: Flask) -> None:
    app.cli.add_command(seed_dev_command)
    app.cli.add_command(seed_demo_command)
    app.cli.add_command(create_user_command)
    app.cli.add_command(list_users_command)
    app.cli.add_command(telegram_updates_command)
    app.cli.add_command(test_telegram_command)


@click.command("seed-dev")
def seed_dev_command() -> None:
    """Создаёт администратора, стандартные статусы и источники заявок."""

    create_default_user()
    create_default_statuses()
    create_default_sources()

    db.session.commit()

    click.echo("Начальные данные готовы.")


@click.command("create-user")
@click.option("--name", required=True, help="Отображаемое имя пользователя.")
@click.option("--email", required=True, help="Email пользователя для входа.")
@click.option("--password", required=True, help="Пароль пользователя.")
@click.option(
    "--role",
    default="manager",
    show_default=True,
    type=click.Choice(AVAILABLE_ROLES),
    help="Роль пользователя.",
)
def create_user_command(name: str, email: str, password: str, role: str) -> None:
    """Создаёт пользователя CRM из командной строки."""

    normalized_name = name.strip()
    normalized_email = email.strip().lower()

    if not normalized_name:
        raise click.ClickException("Имя не может быть пустым.")

    if not normalized_email:
        raise click.ClickException("Email не может быть пустым.")

    if "@" not in normalized_email or "." not in normalized_email.split("@")[-1]:
        raise click.ClickException("Email должен быть корректным, например manager@leadcore.dev.")

    if len(password) < 8:
        raise click.ClickException("Пароль должен содержать минимум 8 символов.")

    existing_user = User.query.filter_by(email=normalized_email).first()

    if existing_user:
        click.echo(f"Пользователь уже существует: {existing_user.email}")
        click.echo("Изменения не требуются.")
        return

    user = User(
        name=normalized_name,
        email=normalized_email,
        role=role,
        active=True,
    )
    user.set_password(password)

    db.session.add(user)

    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise click.ClickException("Не удалось создать пользователя. Возможно, такой email уже существует.") from exc

    click.echo("Пользователь создан.")
    click.echo(f"Имя: {user.name}")
    click.echo(f"Email: {user.email}")
    click.echo(f"Роль: {user.role}")


@click.command("list-users")
def list_users_command() -> None:
    """Показывает пользователей CRM."""

    users = User.query.order_by(User.id.asc()).all()

    if not users:
        click.echo("Пользователи не найдены.")
        return

    for user in users:
        status = "активен" if user.active else "отключён"
        click.echo(f"{user.id}. {user.name} | {user.email} | {user.role} | {status}")


@click.command("telegram-updates")
def telegram_updates_command() -> None:
    """Показывает последние обновления Telegram-бота и идентификаторы чатов."""

    result = get_telegram_updates()

    if not result.ok:
        raise click.ClickException(result.message)

    updates = result.data.get("result", []) if result.data else []

    if not updates:
        click.echo("Новые сообщения Telegram не найдены.")
        click.echo("Отправьте любое сообщение боту в Telegram и запустите команду ещё раз.")
        return

    click.echo("Последние чаты Telegram:")

    seen_chat_ids = set()

    for update in updates:
        message = update.get("message") or update.get("edited_message") or {}
        chat = message.get("chat") or {}

        chat_id = chat.get("id")
        chat_type = chat.get("type")
        username = chat.get("username")
        first_name = chat.get("first_name")
        title = chat.get("title")

        if not chat_id or chat_id in seen_chat_ids:
            continue

        seen_chat_ids.add(chat_id)

        display_name = title or username or first_name or "Без имени"

        click.echo(f"- chat_id: {chat_id} | type: {chat_type} | name: {display_name}")


@click.command("test-telegram")
def test_telegram_command() -> None:
    """Отправляет тестовое уведомление в Telegram."""

    result = send_telegram_message(
        "✅ <b>LeadCore CRM</b>\n\nTelegram-уведомления работают."
    )

    if not result.ok:
        raise click.ClickException(result.message)

    click.echo("Тестовое сообщение Telegram отправлено.")



@click.command("seed-demo")
def seed_demo_command() -> None:
    """Создаёт демонстрационные данные для ручной проверки CRM."""

    if os.getenv("FLASK_ENV", "development").lower() == "production":
        raise click.ClickException("seed-demo отключён в production, чтобы тестовые аккаунты и данные не попали в рабочую CRM.")

    create_default_statuses()
    create_default_sources()
    db.session.flush()

    demo_users = create_demo_users()
    demo_customers = create_demo_customers()
    db.session.flush()

    created_leads = create_demo_leads(demo_users, demo_customers)
    db.session.flush()

    create_demo_tasks(demo_users, created_leads)
    create_demo_comments(demo_users, created_leads)
    create_demo_activity(demo_users, created_leads)
    create_demo_settings()
    create_demo_attachment(created_leads)

    db.session.commit()

    click.echo("Демонстрационные данные готовы.")
    click.echo("Созданы менеджеры, клиенты, заявки всех статусов, задачи, комментарии, журнал действий и вложение.")
    click.echo("Тестовые менеджеры: demo.manager1@leadcore.local и demo.manager2@leadcore.local")
    click.echo("Пароль тестовых менеджеров: Demo12345!")


def create_demo_users() -> dict[str, User]:
    users_data = [
        ("demo.manager1@leadcore.local", "Анна Соколова", "manager", True),
        ("demo.manager2@leadcore.local", "Максим Орлов", "manager", True),
        ("demo.inactive@leadcore.local", "Ирина Волкова", "manager", False),
    ]

    result: dict[str, User] = {}

    for email, name, role, active in users_data:
        user = User.query.filter_by(email=email).first()

        if not user:
            user = User(name=name, email=email, role=role, active=active)
            user.set_password("Demo12345!")
            db.session.add(user)

        result[email] = user

    return result


def create_demo_customers() -> dict[str, Customer]:
    customers_data = [
        ("Алексей Морозов", "+7 999 101-20-30", "alexey.morozov@example.test", "СеверСтрой", "Коммерческий директор", "Интересуется автоматизацией отдела продаж."),
        ("Мария Белова", "+7 999 202-30-40", "maria.belova@example.test", "PixelCraft", "Руководитель маркетинга", "Пришла по рекомендации партнёра."),
        ("Дмитрий Ковалёв", "+7 999 303-40-50", "d.kovalev@example.test", "LogiTrans", "Операционный директор", "Нужна интеграция с внутренней системой."),
        ("Елена Смирнова", "+7 999 404-50-60", "elena.smirnova@example.test", "АльфаМед", "Исполнительный директор", "Важно согласование требований с юристами."),
        ("Сергей Фёдоров", "+7 999 505-60-70", "sergey.fedorov@example.test", "Фёдоров и партнёры", "Владелец", "Небольшая компания, решение принимает самостоятельно."),
        ("Ольга Романова", "+7 999 606-70-80", "olga.romanova@example.test", "GreenHouse", "Директор по развитию", "Планируется запуск нового направления."),
        ("Никита Павлов", "+7 999 707-80-90", "nikita.pavlov@example.test", "TechPoint", "CTO", "Технический контакт со стороны клиента."),
        ("Виктория Лебедева", "+7 999 808-90-10", "v.lebedeva@example.test", "EventLab", "Управляющий партнёр", "Ранее уже работали с похожим продуктом."),
    ]

    result: dict[str, Customer] = {}

    for full_name, phone, email, company, position, notes in customers_data:
        customer = Customer.query.filter_by(email=email).first()

        if not customer:
            customer = Customer(
                full_name=full_name,
                phone=phone,
                email=email,
                company_name=company,
                position=position,
                notes=notes,
            )
            db.session.add(customer)

        result[email] = customer

    return result


def create_demo_leads(users: dict[str, User], customers: dict[str, Customer]) -> dict[str, Lead]:
    from datetime import datetime, timedelta, timezone
    from decimal import Decimal

    now = datetime.now(timezone.utc)
    statuses = {item.key: item for item in LeadStatus.query.all()}
    sources = {item.key: item for item in LeadSource.query.all()}
    manager1 = users["demo.manager1@leadcore.local"]
    manager2 = users["demo.manager2@leadcore.local"]

    leads_data = [
        ("Демо · Внедрение CRM для СеверСтрой", "Новая заявка после формы на сайте. Нужно провести первичную квалификацию.", "urgent", "250000", "new", "website", "alexey.morozov@example.test", manager1, 1, None),
        ("Демо · Лендинг для PixelCraft", "Клиент просит оценить разработку промо-сайта с аналитикой заявок.", "normal", "90000", "new", "email", "maria.belova@example.test", manager2, 3, None),
        ("Демо · Интеграция API для LogiTrans", "Согласованы базовые требования, идёт техническая проработка интеграции.", "high", "420000", "in_progress", "phone", "d.kovalev@example.test", manager1, 5, None),
        ("Демо · Автоматизация заявок АльфаМед", "Подготовлена схема процессов, ждём уточнение по доступам и требованиям безопасности.", "high", "310000", "waiting_customer", "telegram", "elena.smirnova@example.test", manager2, 7, None),
        ("Демо · Корпоративный сайт Фёдоров и партнёры", "После встречи клиент попросил коммерческое предложение в двух вариантах.", "normal", "145000", "proposal", "manual", "sergey.fedorov@example.test", manager1, 4, None),
        ("Демо · Кабинет партнёров GreenHouse", "Предложение отправлено, идёт согласование бюджета и сроков.", "urgent", "680000", "proposal", "instagram", "olga.romanova@example.test", manager2, 2, None),
        ("Демо · 3D-каталог TechPoint", "Проект успешно согласован и передан в производство.", "high", "520000", "won", "website", "nikita.pavlov@example.test", manager1, -5, -2),
        ("Демо · Система регистрации EventLab", "Сделка закрыта после пилота. Клиент подтвердил запуск основного этапа.", "normal", "230000", "won", "telegram", "v.lebedeva@example.test", manager2, -8, -4),
        ("Демо · Поддержка старого сайта PixelCraft", "Клиент выбрал другого подрядчика из-за сроков старта.", "low", "60000", "lost", "email", "maria.belova@example.test", manager1, -10, -7),
        ("Демо · Аналитический модуль СеверСтрой", "Бюджет заморожен до следующего квартала.", "normal", "180000", "lost", "phone", "alexey.morozov@example.test", manager2, -12, -9),
        ("Демо · Консультация по инфраструктуре TechPoint", "Короткий запрос без фиксированного бюджета, требуется созвон.", "low", None, "in_progress", "manual", "nikita.pavlov@example.test", manager2, 6, None),
        ("Демо · Архивная заявка EventLab", "Старая тестовая заявка для проверки раздела архива и режима только чтение.", "low", "35000", "lost", "manual", "v.lebedeva@example.test", manager1, -20, -15),
    ]

    result: dict[str, Lead] = {}

    for title, description, priority, budget, status_key, source_key, customer_email, assignee, due_days, closed_days in leads_data:
        lead = Lead.query.filter_by(title=title).first()

        if not lead:
            lead = Lead(
                title=title,
                description=description,
                priority=priority,
                budget_amount=Decimal(budget) if budget else None,
                customer=customers[customer_email],
                status=statuses[status_key],
                source=sources[source_key],
                assigned_to=assignee,
                created_by=assignee,
                due_at=now + timedelta(days=due_days),
                created_at=now - timedelta(days=abs(due_days) + 3),
            )

            if closed_days is not None:
                lead.closed_at = now + timedelta(days=closed_days)

            if title == "Демо · Архивная заявка EventLab":
                lead.archived_at = now - timedelta(days=10)
                lead.archived_by = assignee

            db.session.add(lead)

        result[title] = lead

    return result


def create_demo_tasks(users: dict[str, User], leads: dict[str, Lead]) -> None:
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    manager1 = users["demo.manager1@leadcore.local"]
    manager2 = users["demo.manager2@leadcore.local"]
    tasks_data = [
        ("Связаться и уточнить задачу", "Демо · Внедрение CRM для СеверСтрой", manager1, -1, False),
        ("Подготовить предварительную оценку", "Демо · Лендинг для PixelCraft", manager2, 2, False),
        ("Согласовать схему API", "Демо · Интеграция API для LogiTrans", manager1, 1, False),
        ("Получить требования от юриста", "Демо · Автоматизация заявок АльфаМед", manager2, 4, False),
        ("Отправить КП клиенту", "Демо · Корпоративный сайт Фёдоров и партнёры", manager1, -2, True),
        ("Провести финальный созвон", "Демо · Кабинет партнёров GreenHouse", manager2, 0, False),
        ("Передать материалы в производство", "Демо · 3D-каталог TechPoint", manager1, -4, True),
    ]

    for title, lead_title, assignee, due_days, completed in tasks_data:
        lead = leads[lead_title]
        existing = LeadTask.query.filter_by(lead_id=lead.id, title=title).first()

        if existing:
            continue

        task = LeadTask(
            lead=lead,
            assigned_to=assignee,
            title=title,
            description="Тестовая задача для проверки списка задач, сроков и статусов выполнения.",
            due_at=now + timedelta(days=due_days),
        )

        if completed:
            task.is_completed = True
            task.completed_at = now - timedelta(hours=6)

        db.session.add(task)


def create_demo_comments(users: dict[str, User], leads: dict[str, Lead]) -> None:
    comments_data = [
        ("Демо · Внедрение CRM для СеверСтрой", users["demo.manager1@leadcore.local"], "Клиент просил перезвонить после 14:00. Уточнить количество менеджеров и текущую воронку."),
        ("Демо · Интеграция API для LogiTrans", users["demo.manager1@leadcore.local"], "На созвоне подтвердили REST API. Документацию обещали прислать сегодня."),
        ("Демо · Автоматизация заявок АльфаМед", users["demo.manager2@leadcore.local"], "Без требований по доступам финальную оценку пока не фиксируем."),
        ("Демо · Кабинет партнёров GreenHouse", users["demo.manager2@leadcore.local"], "КП отправлено. Клиент сравнивает основной и расширенный варианты."),
    ]

    for lead_title, user, body in comments_data:
        lead = leads[lead_title]
        existing = LeadComment.query.filter_by(lead_id=lead.id, user_id=user.id, body=body).first()

        if not existing:
            db.session.add(LeadComment(lead=lead, user=user, body=body))


def create_demo_activity(users: dict[str, User], leads: dict[str, Lead]) -> None:
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    events = [
        ("Демо · Внедрение CRM для СеверСтрой", users["demo.manager1@leadcore.local"], "lead_created", "Создана новая заявка из демонстрационного набора.", 7),
        ("Демо · Интеграция API для LogiTrans", users["demo.manager1@leadcore.local"], "status_changed", "Заявка переведена в статус «В работе».", 5),
        ("Демо · Кабинет партнёров GreenHouse", users["demo.manager2@leadcore.local"], "status_changed", "Подготовлено и отправлено коммерческое предложение.", 2),
        ("Демо · 3D-каталог TechPoint", users["demo.manager1@leadcore.local"], "lead_closed", "Сделка успешно закрыта.", 1),
    ]

    for lead_title, user, action, message, days_ago in events:
        lead = leads[lead_title]
        existing = ActivityLog.query.filter_by(lead_id=lead.id, action=action, message=message).first()

        if not existing:
            db.session.add(
                ActivityLog(
                    user=user,
                    lead=lead,
                    entity_type="lead",
                    entity_id=lead.id,
                    action=action,
                    message=message,
                    created_at=now - timedelta(days=days_ago),
                )
            )


def create_demo_settings() -> None:
    settings = AppSettings.query.order_by(AppSettings.id.asc()).first()

    if not settings:
        settings = AppSettings()
        db.session.add(settings)

    if settings.company_name == "Demo Company":
        settings.company_name = "LeadCore Demo"
        settings.company_tagline = "Демонстрационная CRM для проверки работы с лидами, клиентами и задачами."


def create_demo_attachment(leads: dict[str, Lead]) -> None:
    from flask import current_app
    from pathlib import Path

    lead = leads["Демо · Интеграция API для LogiTrans"]
    existing = LeadAttachment.query.filter_by(lead_id=lead.id, original_filename="demo-api-requirements.txt").first()

    if existing:
        return

    upload_root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    relative_path = Path("lead_attachments") / str(lead.id) / "demo-api-requirements.txt"
    absolute_path = upload_root / relative_path
    absolute_path.parent.mkdir(parents=True, exist_ok=True)
    content = "Демонстрационный файл LeadCore CRM.\nТребования к API: авторизация, список заявок, обновление статуса.\n"
    absolute_path.write_text(content, encoding="utf-8")

    db.session.add(
        LeadAttachment(
            lead=lead,
            uploaded_by=lead.assigned_to,
            original_filename="demo-api-requirements.txt",
            stored_filename="demo-api-requirements.txt",
            storage_path=relative_path.as_posix(),
            mime_type="text/plain",
            size_bytes=absolute_path.stat().st_size,
        )
    )

def create_default_user() -> None:
    admin_email = os.getenv("DEV_ADMIN_EMAIL", DEFAULT_ADMIN_EMAIL).strip().lower()
    existing_user = User.query.filter_by(email=admin_email).first()

    if existing_user:
        click.echo("Администратор уже существует.")
        return

    configured_password = os.getenv("DEV_ADMIN_PASSWORD", "")
    admin_password = configured_password or secrets.token_urlsafe(16)

    user = User(
        name="Администратор",
        email=admin_email,
        role="admin",
        active=True,
    )
    user.set_password(admin_password)

    db.session.add(user)
    click.echo("Администратор создан.")
    click.echo(f"Логин: {admin_email}")

    if configured_password:
        click.echo("Пароль взят из DEV_ADMIN_PASSWORD.")
    else:
        click.echo(f"Временный пароль: {admin_password}")
        click.echo("Сохрани его: повторно команда этот пароль не покажет.")


def create_default_statuses() -> None:
    statuses = [
        {
            "key": "new",
            "title": "Новая",
            "color": "#60a5fa",
            "sort_order": 10,
            "is_final": False,
        },
        {
            "key": "in_progress",
            "title": "В работе",
            "color": "#6ee7b7",
            "sort_order": 20,
            "is_final": False,
        },
        {
            "key": "waiting_customer",
            "title": "Ожидает клиента",
            "color": "#fbbf24",
            "sort_order": 30,
            "is_final": False,
        },
        {
            "key": "proposal",
            "title": "Коммерческое предложение",
            "color": "#a78bfa",
            "sort_order": 40,
            "is_final": False,
        },
        {
            "key": "won",
            "title": "Закрыта успешно",
            "color": "#34d399",
            "sort_order": 50,
            "is_final": True,
        },
        {
            "key": "lost",
            "title": "Закрыта неуспешно",
            "color": "#fb7185",
            "sort_order": 60,
            "is_final": True,
        },
    ]

    for item in statuses:
        existing_status = LeadStatus.query.filter_by(key=item["key"]).first()

        if existing_status:
            continue

        db.session.add(LeadStatus(**item))

    click.echo("Статусы заявок проверены.")


def create_default_sources() -> None:
    sources = [
        {
            "key": "website",
            "title": "Сайт",
            "color": "#60a5fa",
        },
        {
            "key": "telegram",
            "title": "Telegram",
            "color": "#38bdf8",
        },
        {
            "key": "phone",
            "title": "Звонок",
            "color": "#fbbf24",
        },
        {
            "key": "email",
            "title": "Email",
            "color": "#a78bfa",
        },
        {
            "key": "instagram",
            "title": "Instagram",
            "color": "#fb7185",
        },
        {
            "key": "manual",
            "title": "Вручную",
            "color": "#94a3b8",
        },
    ]

    for item in sources:
        existing_source = LeadSource.query.filter_by(key=item["key"]).first()

        if existing_source:
            continue

        db.session.add(LeadSource(**item))

    click.echo("Источники заявок проверены.")