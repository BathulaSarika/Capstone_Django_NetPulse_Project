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

### Device summary endpoint

![Day 2 device summary JSON response](screenshots/device-summary.png)

### Swagger UI

![Day 2 Swagger UI documenting the NetPulse API](screenshots/swagger-ui.png)

### Simulated probe endpoint

![Day 2 simulated probe JSON response](screenshots/device-probe.png)
