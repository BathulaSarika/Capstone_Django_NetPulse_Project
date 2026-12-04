# Day 6 — Device registration and inventory filters

This continues the existing Django/SQLite NetPulse application. The source lab assumes FastAPI and React, but this repository has neither; the equivalent registration and management flow is implemented in the existing Django API and server-rendered dashboard. No second frontend stack, database, or endpoint was introduced.

## Device registration API

`POST /devices/` accepts JSON using the verified model contract:

```json
{
  "device_id": "RTR-106",
  "name": "Chennai-Edge-Router",
  "device_type": "router",
  "ip_address": "192.168.80.10",
  "location": "Chennai",
  "status": "online"
}
```

`device_id`, `name`, `device_type`, `ip_address`, and `location` are required. The model requires a caller-supplied unique device ID; it does not generate IDs. `status` is optional and defaults to `online`. Device types and statuses accept either letter case. Registration validates the IP address and field lengths, persists to the existing SQLite database, and returns the created record with HTTP 201. Invalid JSON/data returns HTTP 400; a duplicate ID returns HTTP 409 without changing the existing device. Request tracing and the `X-Request-ID` response header remain enabled.

Example requests:

```bash
curl -s -c cookies.txt -b cookies.txt http://127.0.0.1:8085/devices/ >/dev/null
CSRF_TOKEN=$(awk '$6 == "csrftoken" {print $7}' cookies.txt)
curl -i -X POST http://127.0.0.1:8085/devices/ \
  --cookie cookies.txt \
  -H 'Content-Type: application/json' \
  -H "X-CSRFToken: $CSRF_TOKEN" \
  -H 'X-Request-ID: day6-register-401' \
  -d '{"device_id":"RTR-106","name":"Chennai-Edge-Router","device_type":"router","ip_address":"192.168.80.10","location":"Chennai","status":"online"}'

curl -H 'Accept: application/json' http://127.0.0.1:8085/devices/?search=Chennai
curl -H 'Accept: application/json' 'http://127.0.0.1:8085/devices/?status=offline'
curl -H 'Accept: application/json' 'http://127.0.0.1:8085/devices/?device_type=router'
curl -H 'Accept: application/json' 'http://127.0.0.1:8085/devices/?status=online&device_type=router'
```

The JSON list supports `search`, `status`, and `device_type`, plus the existing `limit`/`offset` contract. Search and filters can be combined; results remain ordered by device ID and unmatched searches return an empty list.

## Dashboard registration and filters

Open <http://127.0.0.1:8085/devices/>. **Add device** expands a labeled form with browser required-field checks and Django server-side validation. On success, the form redirects back to inventory with a confirmation and the new record; duplicate IDs and invalid values are shown beside the form. The page uses a same-origin POST and Django CSRF protection, so CORS/Vite proxy configuration is not needed. Swagger requests include the CSRF token automatically.

The inventory's search, status, and device-type controls submit together to the existing backend. **Clear** restores the full inventory. The summary cards continue to use full-database counts; no pagination controls or status editing were added.

## Verify

```bash
python manage.py check
python manage.py test
python manage.py runserver 127.0.0.1:8085
```

Swagger at <http://127.0.0.1:8085/docs/> documents both `GET /devices/` and `POST /devices/`. The manual demo registration is `NP-D6-101` (`Chennai-Edge-Router`, `192.168.80.10`); it is kept in the ignored local SQLite database. Counts vary if your database has other records.

## Screenshots

![Day 6 Swagger device registration schema](screenshots/swagger-registration.png)

![Day 6 Add Device registration form](screenshots/device-registration.png)

![Day 6 successful registration and inventory](screenshots/registered-inventory.png)

![Day 6 combined inventory search and filters](screenshots/inventory-filters.png)

![Day 6 dashboard counts after registration](screenshots/dashboard.png)
