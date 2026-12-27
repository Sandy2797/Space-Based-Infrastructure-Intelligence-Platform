# Password recovery (Phase 4)

## Implemented request flow

- Reset tokens are generated from 32 bytes of cryptographic randomness.
- Only a SHA-256 digest is stored; the raw token is returned once to the email
  delivery function.
- Tokens expire after 30 minutes.
- Only active accounts can receive reset links.
- Issuing a replacement revokes older outstanding tokens.
- Request responses are generic for known, unknown, inactive, suspended, and
  rate-limited addresses.
- Rate limits are shared through the application database: five requests per
  normalized email and twenty per client IP in a rolling fifteen-minute window.
- Rate-limit identifiers are HMAC-SHA256 digests; raw email addresses and IP
  addresses are not persisted in the rate-limit table.
- Concurrent PostgreSQL requests serialize per email/IP bucket using
  transaction-scoped advisory locks acquired in deterministic order. SQLite
  serializes the check through its first write in the transaction. PostgreSQL
  uses the default READ COMMITTED isolation so a request waiting on a lock sees
  the preceding request's committed attempt rows.
- The HTTP endpoint commits rate-limit records and schedules the account lookup,
  token issuance, and SMTP delivery with FastAPI BackgroundTasks. These operations
  run after the response is sent, reducing account-existence timing differences.
- SMTP delivery uses configured TLS/SSL settings and never logs the reset token.
- If email delivery fails, the exact newly issued token is revoked.
- FastAPI BackgroundTasks are process-local and not durable across a server crash.
  A transactional outbox and worker are required before relying on guaranteed
  production email delivery across restarts or multiple independently managed workers.
- The request endpoint is `POST /api/v1/auth/password-reset/request`.

## Environment configuration

All settings use the `SECURITY_` prefix:

| Variable | Purpose |
|---|---|
| `SECURITY_SMTP_HOST` | SMTP host; Mailpit commonly uses `localhost` |
| `SECURITY_SMTP_PORT` | SMTP port; Mailpit commonly uses `1025` |
| `SECURITY_SMTP_USERNAME` | Optional SMTP username |
| `SECURITY_SMTP_PASSWORD` | Optional SMTP password |
| `SECURITY_SMTP_FROM_EMAIL` | Sender address |
| `SECURITY_SMTP_USE_SSL` | Use implicit TLS |
| `SECURITY_SMTP_STARTTLS` | Upgrade SMTP using STARTTLS |
| `SECURITY_SMTP_TIMEOUT_SECONDS` | SMTP connection timeout |
| `SECURITY_PASSWORD_RESET_URL` | Frontend reset page URL |

Production reset URLs must use HTTPS. Do not enable both SMTP SSL and STARTTLS.

## Deliberately deferred

The confirmation endpoint and password update are not enabled yet. They must
consume the token, update the Argon2 password hash, increment the shared
database-backed `UserDB.token_version`, revoke other outstanding tokens, and
commit all changes atomically. The shared migration branch is not yet integrated,
so adding that endpoint now would not invalidate already-issued access JWTs.

The model imports in `migrations/env.py` only register metadata; no Alembic
revision has been generated or applied. Confirm the shared migration head after
the permit-source PR is integrated before creating the Phase 4 migration.
