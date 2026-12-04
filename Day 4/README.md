# Day 4 — Structured logging and request tracing

This day adds safe JSON application events and an `X-Request-ID` to the existing Django project without changing its API contracts or SQLite storage.

## What changed

- Configured `structlog` once during Django app startup. Application events render as JSON with `event`, `level`, and ISO-8601 `timestamp` fields.
- Added request middleware that accepts only 1–64 letter, number, underscore, or hyphen characters in a supplied `X-Request-ID`; missing or invalid IDs are replaced with a generated ID.
- Returned that same request ID in the response header and included it in request, status-transition, alert, and handled not-found logs.
- Added `request_completed` with HTTP method, URL route (without query string), status code, and elapsed milliseconds.
- Added safe ERROR logging with exception type and traceback frames, excluding exception messages and request data.
- Added recursive, case-insensitive masking for exact sensitive field names: `password`, `token`, `api_key`, `authorization`, and `secret`.
- Preserved the device/alert transaction and added tests for IDs, JSON fields, 404 warnings, and redaction.

Logs never include request bodies or query strings. Redaction is a last-resort safeguard: do not log secrets, personal data, or whole request payloads.

## Run and verify

```bash
python manage.py check
python manage.py test
python manage.py runserver 127.0.0.1:8085
```

Send a request with a chosen ID:

```bash
curl -i http://127.0.0.1:8085/devices/summary/ \
  -H 'X-Request-ID: lab-trace-401'
```

The response includes `X-Request-ID: lab-trace-401`; the JSON `request_completed` event uses that same value. For a status transition, create a fresh online device in Django Admin first, then send:

```bash
curl -s -c cookies.txt -b cookies.txt http://127.0.0.1:8085/admin/login/ >/dev/null
CSRF_TOKEN=$(awk '$6 == "csrftoken" {print $7}' cookies.txt)
curl -i -X PATCH http://127.0.0.1:8085/devices/NP-DAY4-TRACE/status/ \
  --cookie cookies.txt \
  -H 'Content-Type: application/json' \
  -H "X-CSRFToken: $CSRF_TOKEN" \
  -H 'X-Request-ID: lab-trace-401' \
  -d '{"status":"Offline"}'
```

`device_status_changed`, `offline_alert_created`, and `request_completed` share the request ID. `device_id` identifies the device; `request_id` correlates all events for one HTTP request. Repeating an offline transition does not create another alert.

The status endpoint is protected by Django's standard CSRF middleware. Before the PATCH, make a GET to `/admin/login/` with `curl -c cookies.txt -b cookies.txt` and copy the returned `csrftoken` cookie value into `CSRF_TOKEN`. The command-line PATCH sends that cookie and token; browser requests use Django's normal CSRF handling. The GET example above needs no CSRF token.

INFO records successful operations, WARNING records handled missing-device errors, and ERROR records unexpected exceptions. Uvicorn/Django server access messages may remain plain text; application events are JSON.

This repository uses Django ORM and synchronous views for database operations. Django's ASGI entry point can serve asynchronous request handling (including the existing simulated probe); synchronous ORM operations are kept in synchronous handlers. WSGI remains the older synchronous server interface.

## Screenshots

### Swagger API

![Day 4 Swagger API endpoints](screenshots/swagger-api.png)

### Request-ID response and correlated JSON events

![Day 4 response header and structured request logs](screenshots/request-trace.png)

### Redaction test

![Day 4 token redaction test output](screenshots/redaction-test.png)
