from __future__ import annotations

import os
import time
from datetime import datetime, timedelta
import unittest
from io import BytesIO

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["FLASK_ENV"] = "development"

from app import create_app
from app.extensions import db
from app.models import Customer, Lead, LeadSource, LeadStatus, LeadTask, User
from app.services.customers import find_existing_customer, update_customer_empty_fields
from app.services.dashboard import build_dashboard_data
from app.services.export import sanitize_csv_cell


class LeadCoreSmokeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            WTF_CSRF_ENABLED=False,
        )

        self.context = self.app.app_context()
        self.context.push()
        db.create_all()

        self.status = LeadStatus(
            key="new",
            title="Новая",
            color="#60a5fa",
            sort_order=10,
            is_final=False,
        )
        self.source = LeadSource(
            key="website",
            title="Сайт",
            color="#60a5fa",
        )
        db.session.add_all([self.status, self.source])
        db.session.commit()

        self.client = self.app.test_client()

    def tearDown(self) -> None:
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def create_user(self, email: str, role: str) -> User:
        user = User(
            name="Тестовый пользователь",
            email=email,
            role=role,
            active=True,
        )
        user.set_password("safe-test-password")
        db.session.add(user)
        db.session.commit()
        return user

    def login(self, email: str) -> None:
        response = self.client.post(
            "/auth/login",
            data={
                "email": email,
                "password": "safe-test-password",
            },
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)

    def test_public_pages_open(self) -> None:
        self.assertEqual(self.client.get("/auth/login").status_code, 200)
        self.assertEqual(self.client.get("/request").status_code, 200)

    def test_healthcheck(self) -> None:
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"status": "ok", "database": "ok"})

    def test_security_headers_are_added(self) -> None:
        response = self.client.get("/auth/login")

        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(response.headers.get("X-Frame-Options"), "SAMEORIGIN")
        self.assertEqual(
            response.headers.get("Referrer-Policy"),
            "strict-origin-when-cross-origin",
        )
        self.assertIn("default-src 'self'", response.headers.get("Content-Security-Policy", ""))


    def test_post_without_csrf_is_rejected_when_protection_enabled(self) -> None:
        self.app.config["WTF_CSRF_ENABLED"] = True
        response = self.client.post("/auth/logout")
        self.assertEqual(response.status_code, 400)

    def test_protected_page_redirects_anonymous_user(self) -> None:
        response = self.client.get("/leads/", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/auth/login", response.headers["Location"])

    def test_admin_can_open_users_section(self) -> None:
        self.create_user("admin@example.com", "admin")
        self.login("admin@example.com")
        self.assertEqual(self.client.get("/users/").status_code, 200)

    def test_manager_cannot_open_users_section(self) -> None:
        self.create_user("manager@example.com", "manager")
        self.login("manager@example.com")
        self.assertEqual(self.client.get("/users/").status_code, 403)


    def test_manager_cannot_open_settings_section(self) -> None:
        self.create_user("settings-manager@example.com", "manager")
        self.login("settings-manager@example.com")
        self.assertEqual(self.client.get("/settings/").status_code, 403)

    def test_closed_at_is_preserved_while_lead_stays_final(self) -> None:
        final_status = LeadStatus(
            key="won",
            title="Успешно",
            color="#34d399",
            sort_order=90,
            is_final=True,
        )
        customer = Customer(full_name="Клиент закрытой сделки")
        lead = Lead(title="Закрытая сделка", customer=customer, status=final_status)
        db.session.add_all([final_status, customer, lead])
        db.session.flush()

        lead.sync_closed_state(True)
        first_closed_at = lead.closed_at
        self.assertIsNotNone(first_closed_at)

        lead.sync_closed_state(True)
        self.assertEqual(lead.closed_at, first_closed_at)

        lead.sync_closed_state(False)
        self.assertIsNone(lead.closed_at)

    def test_last_active_admin_cannot_be_demoted(self) -> None:
        admin = self.create_user("last-admin@example.com", "admin")
        self.login(admin.email)

        response = self.client.post(
            f"/users/{admin.id}/edit",
            data={
                "name": admin.name,
                "email": admin.email,
                "role": "manager",
                "password": "",
            },
            follow_redirects=False,
        )

        self.assertEqual(response.status_code, 200)
        db.session.refresh(admin)
        self.assertEqual(admin.role, "admin")

    def test_public_form_creates_customer_and_lead(self) -> None:
        response = self.client.post(
            "/request",
            data={
                "full_name": "Иван Петров",
                "phone": "+79990000000",
                "email": "ivan@example.com",
                "company_name": "ООО Тест",
                "title": "Новая заявка",
                "description": "Проверка публичной формы",
                "bot_guard": "",
                "form_started_at": str(int(time.time()) - 10),
            },
            follow_redirects=False,
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Customer.query.count(), 1)
        self.assertEqual(Lead.query.count(), 1)

        lead = Lead.query.one()
        self.assertEqual(lead.status_id, self.status.id)
        self.assertEqual(lead.source_id, self.source.id)


    def test_archived_lead_rejects_new_comment(self) -> None:
        user = self.create_user("archive@example.com", "manager")
        customer = Customer(full_name="Архивный клиент", phone="+70000000000")
        lead = Lead(
            title="Архивная заявка",
            customer=customer,
            status_id=self.status.id,
            source_id=self.source.id,
        )
        db.session.add_all([customer, lead])
        db.session.flush()
        lead.archive(user_id=user.id)
        db.session.commit()

        self.login(user.email)
        response = self.client.post(
            f"/leads/{lead.id}/comments",
            data={"body": "Комментарий не должен сохраниться"},
            follow_redirects=False,
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(lead.comments.count(), 0)

    def test_customer_lookup_reuses_existing_contact(self) -> None:
        customer = Customer(
            full_name="Иван Петров",
            phone="+79990000000",
            email="ivan@example.com",
        )
        db.session.add(customer)
        db.session.commit()

        found = find_existing_customer(
            email="IVAN@example.com",
            phone=None,
        )

        self.assertEqual(found.id, customer.id)
        update_customer_empty_fields(
            customer=found,
            full_name="Другое имя",
            phone=None,
            email=None,
            company_name="ООО Тест",
            position=None,
            notes=None,
        )
        db.session.commit()

        self.assertEqual(Customer.query.count(), 1)
        self.assertEqual(customer.full_name, "Иван Петров")
        self.assertEqual(customer.company_name, "ООО Тест")

    def test_manager_dashboard_counts_only_own_overdue_tasks(self) -> None:
        manager = self.create_user("manager-one@example.com", "manager")
        other_manager = self.create_user("manager-two@example.com", "manager")
        customer = Customer(full_name="Клиент задач")
        lead = Lead(
            title="Заявка с задачами",
            customer=customer,
            status_id=self.status.id,
            source_id=self.source.id,
        )
        db.session.add_all([customer, lead])
        db.session.flush()
        db.session.add_all([
            LeadTask(
                lead_id=lead.id,
                assigned_to_id=manager.id,
                title="Моя просроченная задача",
                due_at=datetime.now() - timedelta(days=1),
            ),
            LeadTask(
                lead_id=lead.id,
                assigned_to_id=other_manager.id,
                title="Чужая просроченная задача",
                due_at=datetime.now() - timedelta(days=1),
            ),
        ])
        db.session.commit()

        data = build_dashboard_data(manager)

        self.assertEqual(data["summary"]["overdue_tasks"], 1)
        self.assertIn("1", data["attention"][0]["text"])

    def test_existing_status_key_cannot_be_changed(self) -> None:
        admin = self.create_user("settings-admin@example.com", "admin")
        self.login(admin.email)

        response = self.client.post(
            "/settings/statuses",
            data={
                "status_id": str(self.status.id),
                "key": "renamed_new",
                "title": "Новая заявка",
                "color": "#60a5fa",
                "sort_order": "10",
                "is_final": "",
            },
            follow_redirects=False,
        )

        self.assertEqual(response.status_code, 302)
        db.session.refresh(self.status)
        self.assertEqual(self.status.key, "new")
        self.assertEqual(self.status.title, "Новая заявка")

    def test_csv_formula_is_escaped(self) -> None:
        self.assertEqual(sanitize_csv_cell("=2+2"), "'=2+2")
        self.assertEqual(sanitize_csv_cell("  @SUM(A1:A2)"), "'  @SUM(A1:A2)")
        self.assertEqual(sanitize_csv_cell("Обычный текст"), "Обычный текст")

    def test_kanban_can_move_lead_to_without_status(self) -> None:
        user = self.create_user("kanban@example.com", "manager")
        customer = Customer(full_name="Клиент канбана")
        lead = Lead(
            title="Заявка для канбана",
            customer=customer,
            status_id=self.status.id,
            source_id=self.source.id,
        )
        db.session.add_all([customer, lead])
        db.session.commit()

        self.login(user.email)
        response = self.client.post(
            f"/leads/{lead.id}/move",
            json={"status_id": None},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "ok": True,
                "message": "Статус заявки обновлён.",
                "lead_id": lead.id,
                "status_id": None,
                "status_title": "Без статуса",
            },
        )
        db.session.refresh(lead)
        self.assertIsNone(lead.status_id)
        self.assertIsNone(lead.closed_at)

    def test_search_finds_archived_lead(self) -> None:
        user = self.create_user("search@example.com", "manager")
        customer = Customer(full_name="Архивный поисковый клиент")
        lead = Lead(
            title="Редкая архивная заявка",
            customer=customer,
            status_id=self.status.id,
            source_id=self.source.id,
        )
        db.session.add_all([customer, lead])
        db.session.flush()
        lead.archive(user_id=user.id)
        db.session.commit()

        self.login(user.email)
        response = self.client.get("/search/?q=Редкая")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Редкая архивная заявка".encode("utf-8"), response.data)
        self.assertIn("Архив".encode("utf-8"), response.data)

    def test_import_warns_about_unknown_reference_values(self) -> None:
        admin = self.create_user("import-admin@example.com", "admin")
        self.login(admin.email)
        csv_text = (
            "Тема;Клиент;Статус;Источник;Ответственный\n"
            "Импортная заявка;Импортный клиент;Несуществующий;Луна;ghost@example.com\n"
        )

        response = self.client.post(
            "/import/",
            data={
                "import_type": "leads",
                "file": (BytesIO(csv_text.encode("utf-8")), "leads.csv"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("не найден".encode("utf-8"), response.data)
        self.assertEqual(Lead.query.filter_by(title="Импортная заявка").count(), 1)

    def test_new_lead_from_customer_prefills_contact_fields(self) -> None:
        user = self.create_user("prefill@example.com", "manager")
        customer = Customer(
            full_name="Анна Клиентова",
            phone="+79991112233",
            email="anna@example.com",
            company_name="ООО Пример",
        )
        db.session.add(customer)
        db.session.commit()

        self.login(user.email)
        response = self.client.get(f"/leads/new?customer_id={customer.id}")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Анна Клиентова".encode("utf-8"), response.data)
        self.assertIn("anna@example.com".encode("utf-8"), response.data)

    def test_archived_open_lead_not_counted_as_active_customer_lead(self) -> None:
        user = self.create_user("customer-stats@example.com", "manager")
        customer = Customer(full_name="Клиент со старой заявкой")
        lead = Lead(
            title="Архивная незакрытая заявка",
            customer=customer,
            status_id=self.status.id,
            source_id=self.source.id,
        )
        db.session.add_all([customer, lead])
        db.session.flush()
        lead.archive(user_id=user.id)
        db.session.commit()

        self.login(user.email)
        response = self.client.get(f"/customers/{customer.id}")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Архив".encode("utf-8"), response.data)

if __name__ == "__main__":
    unittest.main()
