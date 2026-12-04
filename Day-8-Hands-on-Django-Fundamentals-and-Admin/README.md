# Day 8 — Independent Django Fundamentals & Admin

This is a self-contained Django workspace for Hands-on 8. Its settings, app, migrations, requirements, and `db.sqlite3` are all inside this folder. It does not import the root project's Python modules or open the root SQLite database.

## Project and app

- `netpulse_django/` is the Django **project**: settings, root URL configuration, and WSGI entry point.
- `devices/` is the Django **app**: the Device model, Admin registration, views, templates, migration, seed command, and tests.
- `db.sqlite3` is created in this folder when migrations are applied. It is ignored by Git.

## Set up

From a terminal, change into this folder:

```powershell
cd "Day-8-Hands-on-Django-Fundamentals-and-Admin"
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Linux/macOS:

```bash
cd "Day-8-Hands-on-Django-Fundamentals-and-Admin"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Apply and verify the included migration:

```bash
python manage.py check
python manage.py migrate
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
python manage.py test devices
```

The local fallback `SECRET_KEY` is for development only. Set `DJANGO_SECRET_KEY` in the environment for a different local value; never commit secrets.

## Django Admin

Create your own administrator interactively—credentials are not included:

```bash
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8085
```

Visit <http://127.0.0.1:8085/admin/>. Devices is registered with ID/name/type/IP/status/location columns, search for ID/name/IP, type/status filters, and ID ordering. Django Admin provides the Add, Change, and Delete CRUD pages.

## Dashboard and inventory

- `/` — ORM-backed total, online, offline, and distinct-location cards.
- `/devices/` — server-rendered inventory with search across name, ID, IP, and location, plus combinable type and status filters.
- `/admin/` — Django Admin.

The inventory's **Add device** link uses Django URL reversing to open the Admin creation form. The dashboard and inventory are Django templates with a responsive plain-CSS design. No React or frontend framework is used.

MTV request flow: **browser → URL route → view → Device model/ORM → SQLite → template → browser**. For example, `Device.objects.filter(status='Online')` is translated by Django's SQLite backend into a parameterized SQL query.

Try ORM queries in the Django shell:

```bash
python manage.py shell
```

```python
from devices.models import Device
Device.objects.all()
Device.objects.count()
Device.objects.filter(status=Device.Status.ONLINE)
Device.objects.filter(device_type=Device.DeviceType.ROUTER)
Device.objects.filter(location='Chennai')
Device.objects.filter(device_name__icontains='server')
```

## Seed the demonstration records

```bash
python manage.py seed_devices
python manage.py seed_devices
```

The command uses `get_or_create(device_id=..., defaults=...)` for 15 sample devices: five each of Router, Switch, and Server; five locations; 11 Online and four Offline. Re-running it skips matching IDs and does not overwrite existing learner records. On a fresh database the dashboard shows **15 total, 11 online, four offline, and five locations**; existing records remain and are included in totals.

After seeding, run:

```bash
python manage.py check
python manage.py test
```

## Evidence checklist

Save screenshots in `screenshots/`:

1. Admin Devices page after signing in with your own interactively created superuser.
2. Dashboard showing 15 / 11 / 4 / 5 on a fresh Day 8 database.
3. Inventory search and combined type/status filter results; verify the Add device link opens Admin.
4. First and second `seed_devices` output (second run creates zero rows).
5. Passing `python manage.py test devices` output.

Current workspace screenshots show the seeded dashboard, filtered inventory, and Admin sign-in page. Admin CRUD actions require completing the interactive superuser step above.

![Day 8 dashboard with 15 devices, 11 online, four offline, and five locations](screenshots/dashboard.png)

![Day 8 inventory with search, Router, and Online filters applied](screenshots/inventory-filters.png)

![Django Admin sign-in page](screenshots/admin-login.png)
