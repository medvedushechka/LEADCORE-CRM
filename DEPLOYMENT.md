# Развёртывание LeadCore CRM

Инструкция для типового production-развёртывания LeadCore CRM на Linux VPS через Gunicorn, Nginx и systemd.

## 1. Требования

- Linux VPS;
- Python 3.11+;
- SSH-доступ;
- домен или поддомен;
- Nginx;
- systemd.

Для production используются зависимости из `requirements-prod.txt`.

## 2. Рекомендуемая структура

```text
/var/www/leadcore-crm/
├── app/
├── instance/
│   ├── backups/
│   ├── uploads/
│   └── leadcore.sqlite3
├── migrations/
├── .env
├── requirements.txt
├── requirements-prod.txt
├── config.py
├── wsgi.py
└── README.md
```

## 3. Установка проекта

```bash
cd /var/www/leadcore-crm
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-prod.txt
```

## 4. Production-конфигурация

Создать `.env`:

```bash
nano .env
```

Пример:

```dotenv
FLASK_APP=wsgi.py
FLASK_ENV=production
SECRET_KEY=<случайная длинная строка>

DATABASE_URL=sqlite:///leadcore.sqlite3

CRM_NAME=LeadCore CRM
CRM_COMPANY_NAME=Client Company
CRM_PUBLIC_URL=https://crm.example.com
TRUSTED_HOSTS=crm.example.com

UPLOAD_FOLDER=instance/uploads
MAX_CONTENT_LENGTH=16777216
LIST_PAGE_SIZE=20

PUBLIC_FORM_MIN_SECONDS=3
PUBLIC_FORM_MAX_SUBMISSIONS=3
PUBLIC_FORM_WINDOW_SECONDS=600

TELEGRAM_BOT_TOKEN=
TELEGRAM_ADMIN_CHAT_ID=
```

Сгенерировать `SECRET_KEY` можно так:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

В production приложение намеренно не запускается без явно заданного `SECRET_KEY`.

`TRUSTED_HOSTS` должен содержать домен CRM. Если доменов несколько, перечислить их через запятую.

## 5. Каталог instance

```bash
mkdir -p instance/uploads instance/backups
chown -R www-data:www-data instance
chmod -R 750 instance
```

Права нужно подбирать под пользователя, от которого запускается Gunicorn. Каталог `instance` не должен раздаваться Nginx как статика.

## 6. Миграции и первый администратор

```bash
source .venv/bin/activate
flask db upgrade
```

Создать администратора безопаснее отдельной командой:

```bash
flask create-user \
  --name "Admin" \
  --email "admin@example.com" \
  --password "<надёжный пароль>" \
  --role admin
```

`flask seed-demo` в production использовать нельзя: команда предназначена только для локальной демонстрационной базы.

## 7. Проверка Gunicorn

```bash
gunicorn --workers 3 --bind 127.0.0.1:8001 wsgi:app
```

В другом терминале:

```bash
curl -i http://127.0.0.1:8001/health
```

Ожидается `HTTP/1.1 200 OK` и JSON со статусом базы.

## 8. systemd

Создать `/etc/systemd/system/leadcore-crm.service`:

```ini
[Unit]
Description=LeadCore CRM Gunicorn service
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/leadcore-crm
Environment="PATH=/var/www/leadcore-crm/.venv/bin"
ExecStart=/var/www/leadcore-crm/.venv/bin/gunicorn --workers 3 --bind 127.0.0.1:8001 wsgi:app
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Применить:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now leadcore-crm
sudo systemctl status leadcore-crm
```

Логи:

```bash
journalctl -u leadcore-crm -f
```

## 9. Nginx

Пример `/etc/nginx/sites-available/leadcore-crm`:

```nginx
server {
    listen 80;
    server_name crm.example.com;

    client_max_body_size 16M;

    location /static/ {
        alias /var/www/leadcore-crm/app/static/;
        expires 7d;
        add_header Cache-Control "public";
    }

    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Активировать конфигурацию:

```bash
sudo ln -s /etc/nginx/sites-available/leadcore-crm /etc/nginx/sites-enabled/leadcore-crm
sudo nginx -t
sudo systemctl reload nginx
```

## 10. HTTPS

Для публичного production-развёртывания HTTPS обязателен. Один из вариантов — Certbot:

```bash
sudo certbot --nginx -d crm.example.com
```

В production LeadCore выставляет `Secure` для session/remember cookie и HSTS, поэтому после включения production-конфига CRM должна открываться через HTTPS.

## 11. Обновление приложения

Перед обновлением сначала создать резервную копию.

```bash
sudo systemctl stop leadcore-crm
cd /var/www/leadcore-crm
source .venv/bin/activate
python -m pip install -r requirements-prod.txt
flask db upgrade
sudo systemctl start leadcore-crm
sudo systemctl status leadcore-crm
```

После обновления проверить:

```bash
curl -i https://crm.example.com/health
```

## 12. Бэкапы

Раздел `/backups/` доступен только администратору.

ZIP-бэкап содержит:

```text
database/leadcore.sqlite3
uploads/
manifest.json
```

Локальные архивы находятся в `instance/backups/`. Для реального production их нужно регулярно копировать на другой сервер или в объектное хранилище: резервная копия на том же VPS не защищает от потери самого сервера.

## 13. Проверка после деплоя

Минимальный smoke-check:

- `/health` возвращает `200`;
- `/auth/login` открывается;
- администратор входит в CRM;
- создаётся тестовая заявка;
- создаётся задача;
- загружается и скачивается вложение;
- работает CSV-экспорт;
- создаётся и скачивается backup;
- публичная форма `/request` создаёт заявку;
- неизвестный `Host` отклоняется, если настроен `TRUSTED_HOSTS`;
- приложение открывается только по HTTPS.

## 14. Что не стоит делать

- не хранить `.env` в Git;
- не коммитить `instance/*.sqlite3`, uploads и backups;
- не запускать Flask development server как production-сервер;
- не использовать `seed-demo` на рабочей базе;
- не оставлять резервные копии только на том же VPS;
- не раздавать каталог `instance` через Nginx.
