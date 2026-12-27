# Internal permit verification

This service depends on migration de91b603ad72. It adds no migration, scheduled job, import or new endpoint. The test scenarios are synthetic.

Call append_check from an authorized backend transaction. The caller must verify access to the case before calling it and provide a trusted, current may_search(case_id, version_id) policy covering the whole version and all classifications. Never pass a permission flag from an HTTP request. No policy means no search. Only select approved, immutable snapshots whose completeness includes quarantined and missing records. A partial source must remain incomplete.

A check locks the case, derives the observation date in the source time zone and checks freshness, scope and coverage. The observation is a proxy for when a change occurred. Use an IANA time zone database on the host. Missing zone data defers the result. Point detections need a polygon footprint. Edge contact, partial overlap and multiple hits require review. A mismatch or no_record cannot establish an unauthorized activity.

The caller owns commit and rollback. Keep the returned ORM object internal. A recoverable search failure creates an insufficient_data attempt. Retry the whole transaction after a connection loss or serialization failure. The service appends attempts and leaves prior results intact. Database-level immutability is outside this change. Use create_case or recompute_case with an explicit server-side PermitSearch for synchronized check, summary and NBVE writes. Roll back the entire transaction on any error. Missing confidence withholds ranking but preserves the check. A recompute without a policy after an earlier check records missing_source and clears any old match for an applicable change. A case with no check history and no policy keeps the original behavior. No HTTP route supplies a policy. Before rollout, agree on source authorization, retention and operational audit handling. The unauthenticated detection recommendation route does not consume stored permit evidence.

## Reading stored results

The case list and detail responses use the latest attempt by attempt number. The checked_at field is the time a search was attempted, including failed searches. It stays null if the latest attempt was skipped or its status differs from the case summary. A previous timestamp is never substituted. The record_ref field stays null. Listing cases uses a correlated subquery within the existing page query and never starts a permit search.

Authenticated detection recommendation requests return the stored case recommendation after checking current area access or reviewer assignment and the permit status permission. Missing and inaccessible cases return 404. Invalid credentials return 401. Anonymous requests retain the existing independent preview without stored evidence. Use the authenticated case response for the permit status when missing confidence prevents ranking.

## Source approval and expiration

Leave PERMIT_APPROVED_VERSION_IDS unset for this project until approved data is available. This backend-only setting is a comma-separated list of immutable version IDs, with no wildcard. Invalid or missing settings deny all versions. Changes to deployment environment settings require restarting every affected worker. Never reuse an ID for different content. The setting permits scoped case summaries for an entire version. Do not approve versions requiring finer restrictions. The trusted per-case search policy must also allow the lookup. No HTTP handler enables searches.

For matched, mismatch and no_record, the newest attempt must agree with the case and belong to a currently approved complete source. Its check time must be at or after refresh and no later than the current time. At fresh_until the result expires. The API then shows insufficient_data, omits the timestamp, withholds ranking and requires recomputation before a decision. Queue filters, counts and sorting use the same rule. Final workflow states remain final. Reads do not update saved decisions or create attempts. History responses withhold conclusive recommendation snapshots because legacy JSON cannot prove their independent source lineage.

## Internal audit

Each appended check writes one internal permit_check case event in the same database transaction. Attempt number links to the restricted check, with actor ID for user recomputations and null for system checks. The event records the rule, reason, status and whether a search was attempted. It contains no raw references, geometry or source identifier. Internal events are excluded from ordinary case history. Rolled back checks leave no committed event. These records cover searches and denials, not every read or deployment configuration change. They are not tamper-proof. Review retention, centralized audit export and revocation procedures with the security owner before operation.

## Verification

Run python -m pytest -q from the backend root. Each scenario row gives an ID, detection and source overrides, expected status, reason and attempted-search flag. The missing-date check runs before persistence because detections require an observation timestamp.

With Docker Desktop running and the existing space-infra-postgis container available for image identification, run python scripts/verify_permit_postgis.py. The runner creates its own container, verifies the cluster identity, runs the 13 migrations there and checks simultaneous attempts, edge-only contact, an empty complete source and history from a fresh session. It removes the temporary container and anonymous volumes on handled exit. If forcibly terminated, inspect the printed temporary container name. Never downgrade the project database for this test.
