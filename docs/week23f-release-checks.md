# Week 23F release checks

The shared backend includes PR #45 at 4b7e495. The combined preview is a rehearsal. Do not promote this branch to production. Keep the public guest explorer and the private authenticated dashboard separate.

| Check | Evidence | Boundary |
| --- | --- | --- |
| Mail configuration | test/test_smtp_security.py | With a production SMTP host, exactly one encrypted transport must be enabled. |
| Delivery and identity | test/test_recovery_delivery_contract.py | In-memory SMTP capture for both transport modes. If STARTTLS fails, revoke the token, send nothing and preserve the current session. |
| GIS permissions | cloud/check.py and test/test_cloud_dashboard.py | The disposable API rejects signed-out catalog writes. Production keeps the current write allowlist. |
| Data integrity | test/test_asset_source_postgis.py | Run each of the three existing verification scripts against a fresh PostGIS container on GitHub. |
| Reports | frontend/src/test/csv.test.ts | A permit reference, source ID or geometry must not change exported CSV. |
| History | cloud/check.py | One decision, one authenticated actor, no duplicate on replay and no internal permit attempt in public case history. |

## Before enabling real mail

1. Use a dedicated test sender and controlled inbox. Set SECURITY_ENVIRONMENT to production and supply SECURITY_SMTP_HOST, SECURITY_SMTP_PORT, SECURITY_SMTP_FROM_EMAIL and the approved HTTPS SECURITY_PASSWORD_RESET_URL ending in /reset-password. Use the provider's designated port. Store SECURITY_SMTP_USERNAME and SECURITY_SMTP_PASSWORD only in server-side settings when required.
2. For implicit TLS set SECURITY_SMTP_USE_SSL=true and SECURITY_SMTP_STARTTLS=false. For STARTTLS reverse both values. Verify sender authorization and the deployment's database permissions separately. Do not give the web role migration rights.
3. Confirm the deployed SPA serves the reset page, reads a fragment token, clears it and calls the matching API. Allow reset writes only after the account owner approves a scoped rollout and the rate limits, trusted client address and session checks are verified. The current pilot blocks these writes.
4. On an isolated deployment, request one reset for the controlled inbox. Record the build ID, time, delivery outcome, previous-session invalidation and rejection of token reuse. Never copy a reset URL or credentials into test reports. Stop and disable the feature if any check fails.
5. Keep the existing deployment available for rollback. Do not replay migrations against the pilot or load fictional records there.

See [the integration walkthrough](week23d-integration.md) for case, audit and forecast handoffs.
