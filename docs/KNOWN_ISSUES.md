# Known issues: backend and GIS prototype

Last updated: 13 December 2026. Describes `feature/backend-case-history`. None of this backend work is merged into `main` yet.

## Fix or decide before the demo

| Issue | Effect | Needs |
|---|---|---|
| A detection with no confidence gets no ranking. The AI output keeps confidence null until calibration. | Real AI detections become `needs_more_information` cases that cannot be decided. | Nada, Rana and Sandy |
| No login or role checks. | Anyone who can reach the API can read and decide cases. Do not use real or restricted data. | Seif, then Sandy |
| No CORS configuration. | A dashboard served from another origin is blocked by the browser unless it uses a proxy. | Sandy and Rana |
| Not tested with the dashboard or with real AI output. | Field mismatches may remain (`evidence` and `evidence_quality`, asset ID type). | Sandy, Rana, Nada |
| The GET recommendation route is also defined in PR #5. | Only one copy can be kept. | Rana and Sandy |

## Not built

| Gap | Detail | Needs |
|---|---|---|
| Reviewer-only access | Assignment and the reviewer list exist, but nothing limits reviewers to their own cases, and the assignment and user-list routes are open to anyone. `assigned_to=me` is refused. | Seif's login |
| Saved audit events | Nothing is written. Event names differ between the audit contract and `security/audit/events.py`. | Mohamed, Seif |
| Feedback fields | Not connected to the backend. | Mohamed |
| Permit records | No permit data, so permit status is never `matched`, `mismatch` or `no_record`. | Sandy, team rules |
| Forecasting | The API accepts a forecast value but nothing produces one. | Forecast owner |
| Image upload and previews | Only metadata and a file reference are stored. | Team storage decision |
| Editing records | No update or delete endpoints. | Sandy |

## Limitations to know about

- Accounts have a `status` (active, inactive, suspended). New accounts are inactive and only active accounts may authenticate. Nothing creates or activates accounts yet.
- Decisions and recomputations are stored without a user until login exists.
- `GET /detections/{id}/recommendation` calculates a fresh result and can differ from the one stored on the case.
- The nearest asset shown is the highest-impact asset within 1000 m, not always the closest.
- Automated GitHub tests use SQLite and run only for `main` and pull requests into it. PostGIS tests are run by hand.
- Where shared images are stored is not agreed.
