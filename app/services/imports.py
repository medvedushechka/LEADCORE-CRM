from __future__ import annotations

import csv
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from io import StringIO

from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models import Customer, Lead, LeadSource, LeadStatus, User
from app.services.activity import log_lead_activity
from app.services.customers import find_existing_customer, update_customer_empty_fields


MAX_IMPORT_ROWS = 1000
SUPPORTED_DELIMITERS = [";", ",", "|", "\t"]


@dataclass
class ImportResult:
    import_type: str
    rows_seen: int = 0
    created: int = 0
    updated: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def import_csv_file(
    file_storage: FileStorage,
    import_type: str,
    current_user_id: int | None,
) -> ImportResult:
    if not file_storage or not file_storage.filename:
        raise ValueError("CSV-файл не выбран.")

    if not file_storage.filename.lower().endswith(".csv"):
        raise ValueError("Нужен файл с расширением .csv.")

    rows = read_csv_rows(file_storage)

    if not rows:
        raise ValueError("CSV-файл пустой или не содержит строк.")

    if len(rows) > MAX_IMPORT_ROWS:
        raise ValueError(f"Слишком большой импорт. Максимум строк: {MAX_IMPORT_ROWS}.")

    if import_type == "customers":
        result = import_customers(rows)
    elif import_type == "leads":
        result = import_leads(rows, current_user_id=current_user_id)
    else:
        raise ValueError("Неизвестный тип импорта.")

    db.session.commit()

    return result


def read_csv_rows(file_storage: FileStorage) -> list[dict]:
    raw_bytes = file_storage.stream.read()
    file_storage.stream.seek(0)

    text = decode_csv(raw_bytes)

    if not text.strip():
        return []

    delimiter = detect_delimiter(text)

    reader = csv.DictReader(StringIO(text), delimiter=delimiter)

    if not reader.fieldnames:
        return []

    rows = []

    for raw_row in reader:
        normalized_row = {}

        for key, value in raw_row.items():
            if key is None:
                continue

            normalized_key = normalize_key(key)
            normalized_row[normalized_key] = clean_value(value)

        rows.append(normalized_row)

    return rows


def decode_csv(raw_bytes: bytes) -> str:
    encodings = ["utf-8-sig", "utf-8", "cp1251"]

    for encoding in encodings:
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue

    raise ValueError("Не удалось прочитать CSV. Сохраните файл в UTF-8 или Windows-1251.")


def detect_delimiter(text: str) -> str:
    sample = text[:4096]

    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=";,|\t")
        if dialect.delimiter in SUPPORTED_DELIMITERS:
            return dialect.delimiter
    except csv.Error:
        pass

    first_not_empty_line = ""

    for line in text.splitlines():
        if line.strip():
            first_not_empty_line = line
            break

    if not first_not_empty_line:
        return ";"

    delimiter_counts = {
        delimiter: first_not_empty_line.count(delimiter)
        for delimiter in SUPPORTED_DELIMITERS
    }

    best_delimiter = max(delimiter_counts, key=delimiter_counts.get)

    if delimiter_counts[best_delimiter] > 0:
        return best_delimiter

    return ";"


def import_customers(rows: list[dict]) -> ImportResult:
    result = ImportResult(import_type="customers")

    for index, row in enumerate(rows, start=2):
        result.rows_seen += 1

        full_name = get_value(row, ["имя", "фио", "клиент", "full_name", "name"])
        phone = get_value(row, ["телефон", "phone", "mobile"])
        email = get_value(row, ["email", "почта", "e_mail"])
        company_name = get_value(row, ["компания", "company", "company_name"])
        position = get_value(row, ["должность", "position"])
        notes = get_value(row, ["заметки", "notes", "комментарий", "comment"])

        if not full_name:
            result.errors.append(f"Строка {index}: не указано имя клиента.")
            result.skipped += 1
            continue

        customer = find_existing_customer(email=email, phone=phone)

        if customer:
            changed = update_customer_empty_fields(
                customer=customer,
                full_name=full_name,
                phone=phone,
                email=email,
                company_name=company_name,
                position=position,
                notes=notes,
            )

            if changed:
                result.updated += 1
            else:
                result.skipped += 1

            continue

        customer = Customer(
            full_name=full_name,
            phone=phone or None,
            email=email or None,
            company_name=company_name or None,
            position=position or None,
            notes=notes or None,
        )

        db.session.add(customer)
        result.created += 1

    return result


def import_leads(rows: list[dict], current_user_id: int | None) -> ImportResult:
    result = ImportResult(import_type="leads")

    default_status = get_default_status()
    default_source = get_default_source()

    for index, row in enumerate(rows, start=2):
        result.rows_seen += 1

        title = get_value(row, ["заявка", "название заявки", "тема", "title", "lead_title"])
        description = get_value(row, ["описание", "description", "комментарий", "comment"])
        priority = parse_priority(get_value(row, ["приоритет", "priority"]))
        budget_amount = parse_budget(get_value(row, ["бюджет", "budget", "amount", "сумма"]))

        customer_name = get_value(row, ["клиент", "имя", "фио", "customer", "full_name", "name"])
        phone = get_value(row, ["телефон", "phone", "mobile"])
        email = get_value(row, ["email", "почта", "e_mail"])
        company_name = get_value(row, ["компания", "company", "company_name"])

        status_value = get_value(row, ["статус", "status"])
        source_value = get_value(row, ["источник", "source"])
        assigned_value = get_value(row, ["ответственный", "manager", "assigned_to", "assigned"])

        if not title:
            result.errors.append(f"Строка {index}: не указана тема заявки.")
            result.skipped += 1
            continue

        if not customer_name:
            result.errors.append(f"Строка {index}: не указан клиент.")
            result.skipped += 1
            continue

        if budget_amount == "INVALID":
            result.errors.append(f"Строка {index}: бюджет должен быть числом.")
            result.skipped += 1
            continue

        customer = find_existing_customer(email=email, phone=phone)

        if customer:
            update_customer_empty_fields(
                customer=customer,
                full_name=customer_name,
                phone=phone,
                email=email,
                company_name=company_name,
                position=None,
                notes=None,
            )
        else:
            customer = Customer(
                full_name=customer_name,
                phone=phone or None,
                email=email or None,
                company_name=company_name or None,
            )
            db.session.add(customer)
            db.session.flush()

        status = find_status(status_value)
        source = find_source(source_value)
        assigned_user = find_user(assigned_value)

        if status_value and status is None:
            fallback = default_status.title if default_status else "без статуса"
            result.warnings.append(
                f"Строка {index}: статус «{status_value}» не найден, использован «{fallback}»."
            )
            status = default_status
        elif status is None:
            status = default_status

        if source_value and source is None:
            fallback = default_source.title if default_source else "без источника"
            result.warnings.append(
                f"Строка {index}: источник «{source_value}» не найден, использован «{fallback}»."
            )
            source = default_source
        elif source is None:
            source = default_source

        if assigned_value and assigned_user is None:
            result.warnings.append(
                f"Строка {index}: ответственный «{assigned_value}» не найден, заявка оставлена без ответственного."
            )

        lead = Lead(
            title=title,
            description=description or None,
            priority=priority,
            budget_amount=budget_amount,
            customer=customer,
            status_id=status.id if status else None,
            source_id=source.id if source else None,
            assigned_to_id=assigned_user.id if assigned_user else None,
            created_by_id=current_user_id,
        )
        lead.sync_closed_state(bool(status and status.is_final))

        db.session.add(lead)
        db.session.flush()

        log_lead_activity(
            lead=lead,
            action="lead_created",
            message="Заявка создана через импорт CSV.",
        )

        result.created += 1

    return result


def get_default_status() -> LeadStatus | None:
    return (
        LeadStatus.query.filter_by(key="new").first()
        or LeadStatus.query.order_by(LeadStatus.sort_order.asc()).first()
    )


def get_default_source() -> LeadSource | None:
    return (
        LeadSource.query.filter_by(key="manual").first()
        or LeadSource.query.filter_by(key="website").first()
        or LeadSource.query.order_by(LeadSource.id.asc()).first()
    )


def find_status(value: str | None) -> LeadStatus | None:
    value = clean_value(value)

    if not value:
        return None

    normalized = normalize_key(value)

    return (
        LeadStatus.query.filter(LeadStatus.key == normalized).first()
        or LeadStatus.query.filter(LeadStatus.title.ilike(value)).first()
    )


def find_source(value: str | None) -> LeadSource | None:
    value = clean_value(value)

    if not value:
        return None

    normalized = normalize_key(value)

    return (
        LeadSource.query.filter(LeadSource.key == normalized).first()
        or LeadSource.query.filter(LeadSource.title.ilike(value)).first()
    )


def find_user(value: str | None) -> User | None:
    value = clean_value(value)

    if not value:
        return None

    return (
        User.query.filter(User.active.is_(True), User.email.ilike(value)).first()
        or User.query.filter(User.active.is_(True), User.name.ilike(value)).first()
    )


def parse_priority(value: str | None) -> str:
    normalized = normalize_key(value or "")

    priority_map = {
        "низкий": "low",
        "low": "low",
        "обычный": "normal",
        "нормальный": "normal",
        "normal": "normal",
        "средний": "normal",
        "high": "high",
        "высокий": "high",
        "urgent": "urgent",
        "срочный": "urgent",
        "критичный": "urgent",
    }

    return priority_map.get(normalized, "normal")


def parse_budget(value: str | None) -> Decimal | None | str:
    value = clean_value(value)

    if not value:
        return None

    normalized = value.replace(" ", "").replace(",", ".")

    try:
        parsed = Decimal(normalized)
    except InvalidOperation:
        return "INVALID"

    if parsed < 0:
        return "INVALID"

    return parsed


def get_value(row: dict, aliases: list[str]) -> str | None:
    for alias in aliases:
        normalized_alias = normalize_key(alias)

        if normalized_alias in row and row[normalized_alias]:
            return row[normalized_alias]

    return None


def normalize_key(value: str | None) -> str:
    if value is None:
        return ""

    return (
        str(value)
        .strip()
        .lower()
        .replace("ё", "е")
        .replace(" ", "_")
        .replace("-", "_")
    )


def clean_value(value: str | None) -> str | None:
    if value is None:
        return None

    cleaned = str(value).strip()

    return cleaned or None