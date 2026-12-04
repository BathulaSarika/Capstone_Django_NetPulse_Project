# Day 7 — SQLite device and alert analytics

This continues the existing Django/SQLite NetPulse project. The lab's FastAPI/SQLAlchemy and React stack is not present in this repository, so analytics are implemented with Django ORM and parameter-free SQL against the existing SQLite schema, and are displayed on the existing Django dashboard. No new database, dependency, or schema migration was added.

## Existing SQLite schema

- `devices_device`: `id`, unique `device_id`, `device_name`, `device_type`, `ip_address`, `status`, `location`, `created_at`.
- `devices_alert`: `id`, indexed `device_id`, `message`, `timestamp`.
- `devices_alert.device_id` is not a foreign key. Queries explicitly join to `devices_device` using the matching `device_id`; no device or alert records are changed by the analytics endpoint.

## Analytics API and dashboard

`GET /analytics/devices` is read-only. It returns device totals, online/offline counts by type, an alert count for every device (including zero-alert devices), repeated-alert devices, total alerts, and the latest alert per device. Empty databases return zero totals and empty alert lists while retaining zero-count router/switch/server groups.

The overview dashboard renders the same API-service values as horizontal stacked device-health bars, total/repeated alert metrics, a repeated-alert table, and latest-alert cards. Values are calculated from SQLite at request time.

Example:

```bash
curl http://127.0.0.1:8085/analytics/devices
```

The current local response includes:

```json
{
  "total_devices": 32,
  "online_devices": 23,
  "offline_devices": 9,
  "device_type_counts": [
    {"device_type": "router", "total": 12, "online": 8, "offline": 4},
    {"device_type": "switch", "total": 10, "online": 8, "offline": 2},
    {"device_type": "server", "total": 10, "online": 7, "offline": 3}
  ],
  "total_alerts": 5,
  "repeated_alert_device_count": 1,
  "repeated_alert_devices": [
    {"device_id": "NP-D5-001", "device_name": "Cisco-Core-Router-01", "alert_count": 2}
  ]
}
```

The full response also contains alert counts for all devices and latest-alert details.

## SQL and query-plan findings

- Device totals use `COUNT` with conditional filters; per-type health uses `GROUP BY`, `COUNT`, and combined `AND`/`OR` conditions.
- Alert counts use a `LEFT OUTER JOIN`, so devices without alerts appear with count zero.
- Repeated alerts use an `INNER JOIN`, `GROUP BY`, and `HAVING COUNT(...) > 1`.
- Latest alerts use an `INNER JOIN` plus a correlated subquery ordered by timestamp and alert ID.
- `EXPLAIN QUERY PLAN` used the existing unique device-ID index and alert `device_id` index for joins/lookups. SQLite uses a temporary B-tree for requested ordering. The existing dataset is small, so no additional index was justified.

The relevant raw-SQL plans can be rechecked in a Django shell:

```python
from django.db import connection
from devices.services.device_analytics import ALERT_COUNTS_SQL, LATEST_ALERTS_SQL, REPEATED_ALERTS_SQL

for query in (ALERT_COUNTS_SQL, REPEATED_ALERTS_SQL, LATEST_ALERTS_SQL):
    with connection.cursor() as cursor:
        cursor.execute("EXPLAIN QUERY PLAN " + query)
        print([row[-1] for row in cursor.fetchall()])
```

## Marked, repeatable demo alerts

Before seeding, the local database was backed up to `Day 7/backups/day7-before-demo-alerts.sqlite3` (ignored by Git). The verified backup contained 32 devices, one existing Day 4 alert, and passed `PRAGMA integrity_check`. The four demo alerts are marked `[DAY7 DEMO]`, reference existing devices, and do not modify device records. Two alerts target `NP-D5-001`, making it the single repeated-alert device.

```bash
python manage.py seed_day7_alerts
python manage.py seed_day7_alerts
python manage.py seed_day7_alerts --cleanup-demo-alerts
```

The first two commands are safe to repeat: the first inserted alert IDs 2–5; the second inserted zero and skipped all four. Cleanup deletes only the exact four seeded `(device_id, message)` pairs; it preserves the pre-existing Day 4 alert and any other alerts. Re-run the seed command after cleanup to restore the demo data.

Current local result after seeding: 32 devices (23 online, 9 offline), five total alerts (including the original Day 4 alert), and one repeated-alert device (`NP-D5-001`, two alerts). Demo alert IDs are 2, 3, 4, and 5. All 32 device rows matched the backup exactly after seeding; SQLite integrity remains `ok`.

## Verify

```bash
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
git diff --check
```

The full Django suite passes **49 tests**. This repository has no `frontend/` directory or React/Vite build to run; the analytics presentation is part of the Django dashboard.

## Screenshots

![Day 7 Swagger analytics endpoint schema](screenshots/swagger-analytics.png)

![Day 7 analytics API response](screenshots/analytics-api.png)

![Day 7 passing tests](screenshots/tests.png)

![Day 7 device and alert analytics dashboard](screenshots/dashboard.png)

![Day 7 repeatable demo-alert seed output](screenshots/alert-seed.png)
