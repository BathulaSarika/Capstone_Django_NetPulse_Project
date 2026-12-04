# NetPulse Django

An independent Django implementation of the NetPulse network-monitoring scenario. It uses its own SQLite database (`db.sqlite3`); it does not connect to or import the earlier FastAPI/React application or its database.

## Daily progress and screenshots

- [Day 1](./Day%201/README.md) — Django foundation, device inventory, and dashboard.
- [Day 2](./Day%202/README.md) — repository/service patterns and async probe endpoints.
- [Day 3](./Day%203/README.md) — persistent alerts and atomic status changes.
- [Day 4](./Day%204/README.md) — structured logs and request tracing.
- [Day 5](./Day%205/README.md) — searchable/paginated JSON inventory and repeatable SQLite demo data.
- [Day 6](./Day%206/README.md) — device registration, duplicate handling, and combined search/filter controls.
- [Day 7](./Day%207/README.md) — SQLite device/alert analytics and reversible demo alerts.
- [Day 8](./Day%208/README.md) — independent Django fundamentals, Admin, dashboard, filters, and repeatable seed data.

## Setup

Python 3.10+ is recommended. From this workspace:

### Linux/macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The local development settings use SQLite and Django's development server. To set a non-default secret key, set `DJANGO_SECRET_KEY` in the environment; never commit secrets. The included fallback is for local development only and must be replaced for deployment.

Application logs are structured JSON and include a validated `request_id` returned in the `X-Request-ID` response header. Do not log request bodies, secrets, or personal data; see [Day 4](./Day%204/README.md) for examples and the redaction safeguard.

## Model, migrations, and Admin

`Device` records a unique device ID, name, type (Router/Switch/Server), IP address, status (Online/Offline), location, and creation timestamp.

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8085
```

Create the superuser interactively; do not put its password in source control. Open <http://127.0.0.1:8085/admin/> and sign in to add, change, search, and filter Devices.

## Dashboard and routes

- `/` — ORM-backed dashboard totals and Django request-flow overview.
- `/devices/` — searchable, type/status-filterable inventory table.
- `/analytics/devices` — read-only SQL analytics for devices and alerts.
- `/devices/<device_id>/status/` — change device status and record offline-transition alerts.
- `/alerts/` — list persisted device alerts.
- `/docs/` — interactive Swagger UI for the JSON API.
- `/openapi.json` — OpenAPI 3 schema used by Swagger UI.
- `/admin/` — Django Admin CRUD.

The inventory includes a device registration form. Search supports device name, ID, IP address, and location; type and status filters can be combined, and Clear removes them.

MTV request flow: **browser → URL route → view → model/ORM → SQLite → template → browser**. Django ORM methods such as `Device.objects.all()`, `.count()`, and `.filter(status='Online')` build database queries; the database backend translates them to SQL, executes them in SQLite, and returns model objects or aggregate values.

Example in the Django shell:

```bash
python manage.py shell
```

```python
from devices.models import Device
Device.objects.all()
Device.objects.count()
Device.objects.filter(status='Online')
Device.objects.filter(device_type='Router')
Device.objects.filter(location='Chennai')
Device.objects.filter(device_name__icontains='server')
```

## Seed sample devices

```bash
python manage.py seed_devices
python manage.py seed_devices
```

The management command defines exactly 15 sample devices: five of each type, in Chennai, Bengaluru, Hyderabad, Coimbatore, and Mumbai; 11 Online and four Offline. It uses `get_or_create(device_id=..., defaults=...)`, so repeated runs do not duplicate or overwrite records. It prints created, already-existing seed, and current total counts. A fresh database shows **15 total / 11 online / 4 offline / 5 locations**; pre-existing learner records remain and contribute to actual dashboard totals.

## Tests and evidence checklist

```bash
python manage.py test
```

Tests use Django's isolated test database and cover model defaults/uniqueness/string representation, Admin configuration, dashboard metrics, inventory/search/type/status filters, empty state, ORM seed counts, repeatability, and preservation of an existing record.

## Day 2 Python fundamentals continuation

This continuation adapts the Python class, collection, domain-error, and asyncio exercises to the existing Django application. `DeviceRepository` is a structural protocol implemented by `DjangoDeviceRepository`; `DeviceService` consumes the protocol and calculates a summary using Python lists and a set. The Django ORM and SQLite database remain the application's storage, and the existing dashboard and Admin continue to work.

- `GET /devices/summary/` returns ORM-backed device totals and sorted unique device types as JSON.
- `GET /devices/<device_id>/probe/` first verifies the device exists, then returns a simulated asynchronous probe result. It never changes device status.
- Missing devices produce a JSON 404. The existing Django Admin validates duplicate device IDs; this app has no JSON create API to return an API-style 409.
- Run `python -m examples.async_probe_demo` from the project root to compare sequential and concurrent simulated waits.

Unlike the original in-memory exercise, this Django app stores devices in SQLite. Restarting the development server does not reset device records. There is no alert model in this project, so the simulated probe does not create alerts.

Tests additionally cover summary calculations, JSON endpoints, missing-device errors, and the non-mutating async probe.

For lab evidence, capture:

1. Admin Devices page with Add and Change actions.
2. Dashboard totals after seeding an otherwise empty local database.
3. Inventory search and type/status-filter results, plus the Add device form.
4. Output from the first and second seed command runs and passing test output.
