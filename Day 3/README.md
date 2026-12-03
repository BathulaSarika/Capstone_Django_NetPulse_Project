# Day 3 — Persistent storage and Python runtime

This project continues in Django rather than FastAPI. It already used Django ORM and SQLite for persistent device storage, so this day extends that existing design rather than introducing a second ORM or a parallel app.

## Work completed

- Added a persistent `Alert` model and registered alerts as read-only records in Django Admin.
- Added `PATCH /devices/<device_id>/status/` and `GET /alerts/` API endpoints.
- Status updates and their online-to-offline alert are written inside one Django transaction. Repeating an offline update does not create another alert.
- Updated the OpenAPI schema and Swagger UI with status and alert operations and readable examples.
- Added tests for status transitions, invalid/missing-device responses, persisted alerts, and rollback when alert persistence fails.
- Added a CRUD demonstration using a temporary SQLite database; it never deletes or modifies the project database.

The original lab asks for SQLAlchemy, FastAPI yield dependencies, and a `netpulse.db` file. Those are not added here: this codebase is Django, already uses SQLite through Django ORM, and stores its application data in the ignored `db.sqlite3`. Django's test runner uses an isolated test database.

## Run and verify

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py check
python manage.py test
python -m examples.django_orm_crud_demo
python manage.py runserver 127.0.0.1:8085
```

Open <http://127.0.0.1:8085/docs/> to explore the API. For a seeded online device, send:

```json
{"status": "Offline"}
```

to `PATCH /devices/NP-RT-001/status/`. The first online-to-offline change returns `alert_created: true`; repeating it returns `false`. `GET /alerts/` lists saved alerts. Device and alert rows remain in SQLite across server restarts.

## Runtime note

Django's ASGI entry point is `netpulse_django.asgi:application`; its WSGI entry point is `netpulse_django.wsgi:application`. ASGI supports asynchronous request handling, such as the simulated probe. WSGI is the older synchronous Python web-server interface. Django ORM database work in this app is synchronous; the status and alert API uses synchronous views and one database transaction.

## Screenshots

### API overview

![Day 3 Swagger UI showing the API](screenshots/swagger-overview.png)

### Atomic status update and alert

![Day 3 Swagger status update endpoint and transition alert example](screenshots/swagger-status-alert.png)

### Persisted alerts

![Day 3 Swagger alerts endpoint](screenshots/swagger-alerts.png)

### Dashboard after restart

![Device totals still available after restarting Django](screenshots/dashboard-after-restart.png)
