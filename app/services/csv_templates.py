from __future__ import annotations

from flask import Response

from app.services.export import csv_response


def build_csv_template_response(template_type: str) -> Response:
    if template_type == "customers":
        filename = "leadcore_customers_template.csv"
        fieldnames = [
            "Имя",
            "Телефон",
            "Email",
            "Компания",
            "Должность",
            "Заметки",
        ]
        rows = [
            {
                "Имя": "Иван Петров",
                "Телефон": "+375 29 111-22-33",
                "Email": "ivan@example.com",
                "Компания": "ООО Пример",
                "Должность": "Директор",
                "Заметки": "Первичный контакт",
            },
            {
                "Имя": "Мария Сидорова",
                "Телефон": "+375 29 444-55-66",
                "Email": "maria@example.com",
                "Компания": "ИП Сидорова",
                "Должность": "Владелец",
                "Заметки": "Интересуется услугами",
            },
        ]
    elif template_type == "leads":
        filename = "leadcore_leads_template.csv"
        fieldnames = [
            "Тема",
            "Описание",
            "Клиент",
            "Телефон",
            "Email",
            "Компания",
            "Бюджет",
            "Приоритет",
            "Статус",
            "Источник",
            "Ответственный",
        ]
        rows = [
            {
                "Тема": "Ремонт оборудования",
                "Описание": "Нужно рассчитать ремонт блока управления",
                "Клиент": "Иван Петров",
                "Телефон": "+375 29 111-22-33",
                "Email": "ivan@example.com",
                "Компания": "ООО Пример",
                "Бюджет": "1200",
                "Приоритет": "Высокий",
                "Статус": "Новая",
                "Источник": "Вручную",
                "Ответственный": "",
            },
            {
                "Тема": "Поставка комплектующих",
                "Описание": "Клиент просит подготовить предложение",
                "Клиент": "Мария Сидорова",
                "Телефон": "+375 29 444-55-66",
                "Email": "maria@example.com",
                "Компания": "ИП Сидорова",
                "Бюджет": "850",
                "Приоритет": "Обычный",
                "Статус": "Новая",
                "Источник": "Вручную",
                "Ответственный": "",
            },
        ]
    else:
        raise ValueError("Неизвестный тип CSV-шаблона.")

    return csv_response(
        filename=filename,
        rows=rows,
        fieldnames=fieldnames,
    )
