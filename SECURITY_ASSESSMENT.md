# NetPulse security assessment — Day 9

## Scope and stack

Assessment covers the integrated Django application used for Days 1–7. This repository has no FastAPI, SQLAlchemy, or React frontend; Day 9 uses Django's built-in session authentication, ORM, templates, groups, and permissions rather than adding a second application stack or custom JWT implementation.

## Findings and controls

| Area | Finding before Day 9 | Current status |
|---|---|---|
| Authentication | Device pages and JSON data routes had no sign-in requirement. | Protected with Django sessions. Login/logout are CSRF-protected; inactive accounts are rejected. New demo passwords use Argon2. |
| Authorization | Device writes were not role restricted. | Admin permissions can register devices and change status. Viewers can read but receive 403 for writes. JSON requests without a session receive 401. |
| Validation | Existing registration forms validate required fields and IP addresses; JSON routes reject unexpected fields and invalid pagination/status values. | Existing validation preserved; status form accepts only model choices. |
| SQL/query safety | Inventory uses Django ORM. Analytics has fixed SQL strings whose table names come from model metadata. | No request values are interpolated into SQL; ORM and parameterized queries remain in use. |
| XSS | Templates use Django autoescaping; source search found no `mark_safe` or `|safe` use. | Autoescaping remains enabled. No React frontend exists in this repository. |
| Error handling | Existing API error handling and request tracing were present. | Authentication errors are generic; JSON authorization returns generic 401/403. No credential values are added to logs or responses. |
| Secrets | Settings previously had a fixed development `SECRET_KEY` fallback. | Uses `DJANGO_SECRET_KEY` from the ignored `.env`, or generates a random process-local key when absent. `.env.example` is blank for secrets. Do not deploy with `DEBUG=True` or without a stable secret. |
| Logging | Structured request tracing and recursive redaction for password/token/authorization/secret fields were present. | Preserved. User seeding reports counts only and does not print passwords or hashes. |
| CORS | No CORS middleware or React client is present. | No cross-origin access is enabled; the Django UI and API are same-origin. |
| Security headers | Explicit `nosniff`, frame, and referrer settings were absent. | Django SecurityMiddleware sends `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`; tests cover them. |
| Session/CSRF | CSRF middleware was already enabled, but routes were unauthenticated. | Session cookie is HttpOnly and SameSite=Lax; unsafe requests require CSRF validation. Session cookie is Secure when `DEBUG=False`. |

## Requires review before production

- Swagger UI loads JavaScript and CSS from a pinned jsDelivr version without Subresource Integrity. Vendor the assets or add verified integrity metadata before production use.
- Local development defaults to `DEBUG=True` and HTTP. Production requires HTTPS, `DEBUG=False`, a stable private `DJANGO_SECRET_KEY`, deployment-specific `DJANGO_ALLOWED_HOSTS`, secure-cookie verification, and an appropriate HSTS/proxy setup.
- No production login rate limiting, MFA, password reset, refresh-token, or account-revocation workflow is implemented. Django session expiry is 30 minutes.
- Demo users are intentionally not created automatically. Set two distinct passwords privately in ignored `.env` before running the seeder; do not share or commit them.
- There is no React build or React-specific XSS review because this repository has no frontend directory.

## Verification

- Baseline before Day 9: 49 Django tests passed.
- After Day 9: 62 Django tests passed; `manage.py check` and `makemigrations --check --dry-run` passed.
- Tests cover login behavior, safe profile output, Argon2 hashing, CSRF, session logout, role-based reads/writes, 401/403 responses, security headers, and idempotent demo-user seeding.
- Tests use Django's isolated test database. No persistent demo accounts were seeded during this change.
