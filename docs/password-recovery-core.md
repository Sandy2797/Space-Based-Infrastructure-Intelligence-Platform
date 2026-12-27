# Password recovery

## Request flow

- `POST /api/v1/auth/password-reset/request` accepts an email address and always returns HTTP 202 with the same generic response.
- Requests are throttled by HMAC-protected email and client-IP buckets: 5 per email and 20 per IP in a rolling 15-minute window.
- PostgreSQL requests use sorted transaction-scoped advisory locks so concurrent requests cannot bypass the limits. PostgreSQL must use READ COMMITTED isolation. SQLite relies on the first write acquiring the writer lock.
- Account lookup, reset-token issuance and SMTP delivery run in a FastAPI background task after the response. Only active accounts receive a reset email.
- Tokens contain 256 bits of random entropy, are valid for 30 minutes, and are stored only as SHA-256 digests. A newer token revokes older outstanding tokens.
- Failed delivery revokes only the token created by that specific request.
- SMTP supports TLS/STARTTLS or implicit SSL. Production reset URLs must use HTTPS. Raw reset tokens are never logged.

FastAPI `BackgroundTasks` are process-local and are not durable across process crashes. A transactional outbox and worker are required if guaranteed email delivery is a production requirement.

## Confirmation and session invalidation

- `POST /api/v1/auth/password-reset/confirm` accepts `token` and `new_password` (16–1024 characters).
- The token is atomically consumed and all other outstanding reset tokens for that account are revoked.
- The new Argon2 password hash and increment of `users.token_version` are committed in the same database transaction as token consumption.
- Every access JWT carries a `ver` claim. Protected-request authentication compares it with the account's current database `token_version`; a mismatch is rejected with HTTP 401.
- Tokens issued before the version claim existed are interpreted as version zero. This preserves existing sessions until a password reset or another future account-security event increments the database version.
- Login issues tokens using the account's current token version. New accounts start at version zero.

## Migration

The authentication migration is `e7c4a9b21d63`, parented to the shared permit migration `de91b603ad72`. It adds the non-null `users.token_version` integer with a database default of zero and creates the password-reset token and rate-limit tables.

The migration has been committed to the feature branch only. It has not been applied to any database. Confirm the migration graph and run the complete upgrade/test rehearsal in CI before applying it to a shared or production database.

## Frontend contract

- Request: `POST /api/v1/auth/password-reset/request`, response HTTP 202.
- Confirmation: `POST /api/v1/auth/password-reset/confirm`, JSON body `{"token":"...","new_password":"..." }`, response HTTP 200 on success.
- Reset emails link to `/reset-password#token=...`; the token is placed in the URL fragment (not the query string) to match the frontend contract.
- New passwords must contain at least 16 characters.
- Invalid, expired, revoked or already-used tokens return HTTP 400 with a generic message.
- The reset page should use `Referrer-Policy: no-referrer`, avoid third-party analytics/resources while the token is present, and remove the token from the browser URL after reading it.

## Deployment notes

- Behind a reverse proxy, trust forwarded headers only from the actual proxy addresses. The request limiter uses the ASGI client host.
- The rate-limit HMAC currently uses the JWT secret. Rotating the JWT secret changes bucket identifiers and effectively starts fresh rate-limit buckets.
- Keep authoritative permit source approval disabled until the source data and authorization are confirmed.
