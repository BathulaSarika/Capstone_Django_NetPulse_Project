# Day 5 — Inventory API and repeatable SQLite demo data

This continues the existing Django project. Django ORM and SQLite already provide persistent storage; the existing dashboard and inventory are server-rendered, and this repository has no React/Vite frontend. Per the lab's instruction to stop after the backend/seed task, this day adds the inventory JSON contract and seed script without introducing a second app or a new frontend.

## Inventory JSON API

The existing `GET /devices/` route still serves the HTML inventory by default. To request its JSON list, send `Accept: application/json`:

```bash
curl -H 'Accept: application/json' http://127.0.0.1:8085/devices/
curl -H 'Accept: application/json' 'http://127.0.0.1:8085/devices/?status=offline'
curl -H 'Accept: application/json' 'http://127.0.0.1:8085/devices/?device_type=router'
curl -H 'Accept: application/json' 'http://127.0.0.1:8085/devices/?search=Cisco'
curl -H 'Accept: application/json' 'http://127.0.0.1:8085/devices/?limit=5&offset=5'
```

The response is a JSON list sorted by `device_id`, with `device_id`, `name`, `device_type`, `ip_address`, and `status` fields. Type/status filters are case-insensitive. With neither pagination parameter, all matches are returned. An `offset` without a `limit` uses the configured `DEFAULT_PAGE_SIZE` (20). `limit` must be 1–100 and `offset` must be zero or greater; invalid values return HTTP 422. Existing HTML inventory filters continue to work.

## Seed the exact 15-device dataset

```bash
python scripts/seed_devices.py
python scripts/seed_devices.py
```

The first run inserts missing sample records; the second skips them. Records are recognized by exact sample name or IP address. Existing records are never overwritten. The model requires a unique `device_id`, so the script assigns stable `NP-D5-*` IDs, choosing a suffix if an unrelated record already uses one. Sample types/statuses use this Django project's `Router`/`Online` choices internally and serialize as lowercase in the JSON list.

The script writes to the same ignored `db.sqlite3` used by the app. It does not create or reset another database. Counts depend on the existing local records.

## Verify

```bash
python manage.py check
python manage.py test
python scripts/seed_devices.py
python scripts/seed_devices.py
```

Open <http://127.0.0.1:8085/docs/> and expand `GET /devices/`. Swagger documents the filter and pagination parameters; the JSON response can be checked with the curl examples above.

## Existing dashboard

The existing Django dashboard reads the same SQLite database and displays live total/online/offline cards. The inventory page shows the current device table. No React/Vite files were present, so this backend task does not create a frontend or add frontend dependencies.

## Screenshots

![Day 5 Swagger inventory API](screenshots/swagger-inventory.png)

![Day 5 JSON inventory filter response](screenshots/inventory-filter.png)

![Day 5 idempotent seed output](screenshots/seed-output.png)

![Day 5 Django dashboard with persistent demo records](screenshots/dashboard.png)
