# Week 23D integration rehearsal

This branch is for review only. The shared backend at 15851ef includes #28, #41, #40 and #43. The GIS authorization work in #42 remains a draft. Keep this combined branch out of production. Its Vercel build is preview-only and uses fictional data. The API handler returns 503 on this branch. GitHub's hosted job exercises the real API on an isolated network with disposable PostGIS.

## Permit design and handoff

Use [the service contract](permit-service.md), [the scenario set](../test/permit_scenarios.json), [the policy](../app/services/permit_policy.py) and [the API checks](../test/test_permit_api.py) together. A result describes whether a matching permit record exists. Only a human reviewer can interpret the evidence.

| Status | Meaning for review |
| --- | --- |
| matched | The search found a matching record within the checked scope. |
| mismatch | A relevant record conflicts with the observed activity. Request review. |
| no_record | An approved, complete search found no relevant record. This alone establishes no violation. |
| insufficient_data | Applicability, source, coverage, timing or evidence is incomplete. This includes human-made changes of unknown type. |
| not_applicable | The current rule omits permit matching for this observation. This does not establish an exemption. |

Keep sources disabled until authorized. If current verification is missing, show “Permit result needs to be re-checked”. Preserve the last decision. Withhold current ranking until recomputed. Ordinary responses and exports must omit restricted references and permit geometry. Require the dedicated permission and case scope for any new detail view.

## Case and dashboard walkthrough

1. Open sample case 0005. Missing confidence leaves the actions unscored. Ask for analyst review or more imagery.
2. Inspect sample case 0002 for the close call and effort labels. Use backend effort levels in live mode. A nearby unrated asset has a minimum impact estimate and blocks A5. Its stored criticality remains null. No asset and unavailable asset data remain distinct conditions.
3. Inspect sample case 0001 for the synthetic forecast version. Accept a nullable forecast with risk and uncertainty in [0,1], positive window_days and optional model_version. Preserve the detector version separately. A missing forecast remains null. Await Nada's evaluated output and provenance before importing real forecasts.
4. Use the hosted test for a synthetic decision. Its replay must return 409. History must contain one decision and the authenticated actor. The mock dashboard never writes to the pilot.

## Audit and release boundaries

The assignment and decision rollback tests use a trial store. The proposed decision event links the authenticated actor and case to the saved decision ID. Omit free text from the audit payload. Internal permit_check events use a user ID for manual recomputation and null for system checks. Mohamed must confirm the persistent store, retention and system actor convention before enabling the adapter. Coordinate any migration against the current target head, including the pilot's asset registry.

The recovery test captures mail in memory. Before live delivery, configure approved mail delivery and an HTTPS reset link, then verify a controlled inbox and revoked sessions. The production method allowlist still limits writes. Do not enable draft invitations or raw GIS writes based on this rehearsal.

Release through a separate reviewed branch. Verify authenticated role scope, redacted exports, a backup and restoration rehearsal, and deployment-specific settings. Confirm the public explorer is reachable without sign-in and private routes require it. Retain the previous deployment for rollback. Reverting code alone cannot undo a database migration.
