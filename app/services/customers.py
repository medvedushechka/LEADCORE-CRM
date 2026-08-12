from __future__ import annotations

from app.models import Customer


def find_existing_customer(email: str | None, phone: str | None) -> Customer | None:
    cleaned_email = clean_value(email)
    cleaned_phone = clean_value(phone)

    if cleaned_email:
        customer = Customer.query.filter(Customer.email.ilike(cleaned_email)).first()
        if customer:
            return customer

    if cleaned_phone:
        customer = Customer.query.filter(Customer.phone == cleaned_phone).first()
        if customer:
            return customer

    return None


def update_customer_empty_fields(
    customer: Customer,
    full_name: str | None,
    phone: str | None,
    email: str | None,
    company_name: str | None,
    position: str | None,
    notes: str | None,
) -> bool:
    changed = False

    values = {
        "full_name": clean_value(full_name),
        "phone": clean_value(phone),
        "email": clean_value(email),
        "company_name": clean_value(company_name),
        "position": clean_value(position),
        "notes": clean_value(notes),
    }

    for field_name, value in values.items():
        if value and not getattr(customer, field_name):
            setattr(customer, field_name, value)
            changed = True

    return changed


def clean_value(value) -> str:
    if value is None:
        return ""

    return str(value).strip()
