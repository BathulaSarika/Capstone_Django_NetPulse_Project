# Capstone NetPulse Project

## Hands-on summary

This repository contains the NetPulse Django application and notes for the completed hands-on days. Days 1-7 and Day 9 are summarized below. Day 8 is a standalone Django workspace at [`Day-8-Hands-on-Django-Fundamentals-and-Admin/`](./Day-8-Hands-on-Django-Fundamentals-and-Admin/) with its own code, database, instructions, and screenshots.

### Day 1 - Django fundamentals, Admin, and device inventory

Created the Django project and devices application. Defined the Device model with a unique device ID, name, type, IP address, status, location, and creation timestamp. Added database migrations, Django Admin CRUD, an ORM-backed dashboard, and a searchable device inventory.

### Day 2 - Python repository patterns and asynchronous probes

Added a DeviceRepository protocol and a Django ORM repository implementation. Built a service that summarizes device records, plus JSON summary and simulated asynchronous probe endpoints. Documented the API with OpenAPI and Swagger. Probes are simulated and do not contact real devices or modify records.

### Day 3 - Persistent alerts and atomic status updates

Added persistent device alerts and status/alerts API endpoints. An online-to-offline status change and its alert are saved in one database transaction. Repeating an offline update does not create a duplicate alert. Added tests for status transitions, persistence, invalid requests, and transaction rollback.

### Day 4 - Structured logging and request tracing

Configured structured JSON application logs and middleware that validates or generates an X-Request-ID, returns it in the response, and correlates request and device events. Added safe error logging and recursive redaction for sensitive field names. Request bodies and query strings are not logged.

### Day 5 - Inventory API, filters, and repeatable seed data

Added JSON inventory output with search, device type and status filters, and pagination. Created an idempotent seed script for 15 sample devices that preserves existing learner records. Repeated runs skip already-created records.

### Day 6 - Device registration and combined inventory filters

Added validated device registration through the JSON API and Django form. Duplicate device IDs return a conflict without replacing existing records. Inventory search, status, and device type filters can be combined, and the dashboard continues to show database-backed totals.

### Day 7 - Device and alert analytics

Added read-only SQLite analytics for device health by type, alert totals, repeated-alert devices, and the latest alert per device. Displayed the results on the Django dashboard and reviewed query plans. Added marked demo alerts with repeatable seeding and cleanup that preserve other alerts and device records.

### Day 9 - Authentication and secure coding

Integrated Django session authentication with Argon2 password hashing and Admin/Viewer permissions. Protected data routes, restricted writes to Admins, and added CSRF protection, security headers, safe profile output, and repeatable demo-user seeding from local environment variables. This repository uses Django rather than the FastAPI/JWT/React stack described in the original lab.

## Project notes

- The application uses Django ORM and its independent SQLite database.
- Demo users are not created automatically. Configure private values in the ignored local .env file before running the user seeder.
- Run the backend checks and tests with `python manage.py check` and `python manage.py test`.
- Day 8 runs independently from its own folder; its Django code and SQLite database are separate from the root application.
