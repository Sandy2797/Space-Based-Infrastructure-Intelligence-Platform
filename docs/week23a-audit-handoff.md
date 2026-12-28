# Week 23A audit integration handoff

## What can be integrated

Mohamed’s [PR 20](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/20) landed on feature/feedback-audit at 863e9ff8. Its writer and contract tests are copied unchanged for this rehearsal. Reconcile the imports against the team branch before any merge. The approved contract covers login success, login failure and case assignment. Login was checked at the writer level only.

| Event | Actor and identity | Integration status |
| --- | --- | --- |
| case.assignment_changed | Authenticated administrator, case, previous and current reviewer | Approved writer called before commit when a session store is supplied. The trial uses the assignment history row ID for correlation. |
| case.decision_recorded | Authenticated reviewer or administrator, case, decision ID | Proposed separate writer. No notes, geometry, permit references or recommendation body. |
| permit_check | Distinguish user-triggered and system-triggered checks | Pending agreement. Keep system actor explicit, with a null user ID and a stable check ID. |
| auth.login.success and auth.login.failure | Resolved account ID when known | Agree separately on failure logging with Seif. Failed authentication cannot rely on a transaction that rolls back. |

## Decisions requested from Mohamed and Seif

1. Confirm who owns the append-only PostGIS adapter and migration. Decide how to supply a stable event ID to the approved assignment writer. The test inspects pending rows only as a fixture shortcut.
2. Agree on the proposed decision and permit contracts, including the system actor convention. Enforce database uniqueness by event kind and source record ID. Reassignment back to an earlier reviewer is a new event.
3. Use the request transaction. If mandatory storage is missing or fails, reject the change and roll back. The rehearsal hooks are optional for compatibility and must become mandatory before enabling production writes. Keep post-commit logs separate from the durable record.

## Migration order

Shared backend 766b2e5c includes de91b603ad72. The rehearsal adds e7c4a9b21d63 then f031be97a2c4. Only use f031be97a2c4 as the audit parent if the integration target contains both dependencies and still has that single head. Recheck the target before generating a revision. No shared migration was created here.

## Next acceptance test

On disposable hosted PostGIS, check append permissions and denied edits, force a failed insert, retry concurrently, reopen from another process and match actor, event and case IDs against history. Rehearse migration up, down and up again. Keep the pilot unchanged until this passes.

## Verification evidence

[Rehearsal commit 9141087](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/commit/91410871c583cc942cb55ac56a5d8f51491156a2) • Vercel Preview `dpl_HZhdqYKBFEnWY7kXcYNwmucvRNk4`. Redeploy this commit on `test/week23a-audit-readiness` as Preview to repeat.

- One Alembic head, f031be97a2c4. No migration files changed.
- 87 Python checks passed including PR 20 writer tests, two transaction rehearsals and case and permit regression tests. Two deprecation warnings concerned OpenTelemetry and Starlette TestClient.
- 9 frontend checks passed. TypeScript and Vite built successfully.
- The forced failure occurred after staging the audit insert. Both assignment and decision changes rolled back without a success event. After retry, duplicate assignment returned 200 and duplicate dismissal returned 409. Each scenario left exactly one matching record after a new engine opened the same disposable SQLite file.

These tests ran in the cloud using synthetic fixtures. The test adapter is confined to test/test_week23_audit.py. No production store is configured by this change.
