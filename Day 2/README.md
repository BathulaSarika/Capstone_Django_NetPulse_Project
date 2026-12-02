# Day 2 — Python fundamentals with Django

This day extends the Django project with reusable repository/service patterns and asynchronous probe examples.

## Work completed

- Defined a `DeviceRepository` protocol and Django ORM-backed implementation.
- Added a `DeviceService` summary using Python collections.
- Added JSON endpoints for device summaries and simulated asynchronous probes.
- Added an OpenAPI 3 schema and Swagger UI for exploring both JSON endpoints.
- Kept probes non-mutating: they do not contact real devices or change device status.
- Added an async waiting demonstration and focused tests.

## Screenshots

### Swagger UI

![Day 2 Swagger UI documenting the NetPulse API](screenshots/swagger-ui.png)

### Pretty-printed summary response

![Pretty-printed Day 2 Swagger summary response](screenshots/swagger-summary.png)

### Pretty-printed simulated probe response

![Pretty-printed Day 2 Swagger probe response](screenshots/swagger-probe.png)
