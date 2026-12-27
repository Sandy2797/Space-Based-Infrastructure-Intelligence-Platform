# Password recovery core (Phase 4)

This change adds the persistence model and transaction-safe token primitives only.
It intentionally does not add an Alembic revision or expose an HTTP endpoint until
the shared migration head and account token-version contract are integrated.

## Security properties

- Reset tokens are generated from 32 bytes of cryptographic randomness.
- Only a SHA-256 digest is stored; the raw token is returned once to the caller
  so the API can place it in a reset link.
- Tokens expire after 30 minutes.
- Only active accounts can receive or consume reset tokens.
- Issuing a replacement revokes all outstanding tokens for that account.
- Consumption uses one conditional SQL UPDATE with RETURNING, so two concurrent
  requests cannot both successfully consume the same token.
- A successful consumption revokes any other outstanding reset tokens.
- Consumption is not committed by the service. The API must update the password
  hash and increment the database-backed UserDB.token_version in the same
  transaction, then commit. On any failure it must roll back.
- Unknown, malformed, expired, used, and revoked tokens all return None from
  the consumption primitive.

## Integration still required

1. Add the reset-token table and UserDB.token_version in the Alembic migration
   after the permit-source migration is merged and the shared head is confirmed.
2. Update JWT creation and get_current_user to include and compare token_version.
3. Add generic request-reset and complete-reset API responses to prevent email
   enumeration.
4. Apply rate limits to reset requests and token submissions.
5. Commit token issuance before sending email; never log the raw token.
6. Complete password update, token consumption, and token-version increment in
   one database transaction.
7. Add SMTP/Mailpit integration and end-to-end API tests.

No production password-reset endpoint should be enabled until these integration
steps are complete.
