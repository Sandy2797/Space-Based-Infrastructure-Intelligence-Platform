# Backend and GIS known issues

Reviewed 20 December 2026 against `docs/backend-database-architecture` at `b6910f5`. This snapshot includes area access from [PR #21](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/21). Check the target branch before assuming these changes are deployed.

## Before the demo

Use synthetic data. Case routes require authentication, but the reviewed image routes still accept unauthenticated requests and return `file_reference`. A successful case pilot does not establish access control across the whole API.

| Priority | Current behavior | Next check |
|---|---|---|
| Resource access | Case permissions do not automatically protect image, asset, detection or recommendation routes. | Sandy and Seif should enforce scope on lists and direct IDs, protect registration and remove restricted references from ordinary responses before using real data. |
| Missing confidence | With `confidence=null`, the current engine withholds ranking. The case enters `needs_more_information`. An otherwise authorized decision returns 409. | Nada, Rana and Sandy should test the proposed provisional scoring rules on real outputs. Keep confidence null until calibration. |
| AI evidence | Bare-to-Built is candidate evidence. The backend stores `evidence_quality` and `quality_flags` without inventing a quality level or origin. | Compare an authorized model result with the stored detection and dashboard. Check asset ID types, geometry and footprint. |
| Dashboard | [CORS](dashboard-cors.md) is disabled by default. Set `DASHBOARD_ORIGINS=http://localhost:5173` before starting the local API for Rana’s Vite client. | Repeat login, assignment, case display and history in the actual React application. Configure the deployment origin only when known. |
| Recommendation | The detection recommendation route calculates a fresh result. Case reads show the stored snapshot. A later asset change can produce different results. | Rana and Sandy agreed to retain one handler. Verify duplicate removal in [PR #5](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/5) before integration. |

## Case access in this snapshot

- Login and current-user routes are available. New accounts default to inactive. Protected requests reload the user’s current role and status. Only active users can authenticate. Account provisioning still needs a documented workflow.
- Admins manage assignment and list active reviewers. Reviewers see only currently assigned cases. Out-of-scope case IDs return 404. The filter `assigned_to=me` resolves to the authenticated user.
- [Area access](analyst-area-access.md) starts empty. An admin must grant the pilot analyst access before the analyst can list, view or recompute cases. Both source images must belong to the same granted area. A decision on a visible case returns 403 for analysts.
- New authenticated decisions record `reviewer_id`. Recomputations and assignment changes record `actor_id`. Historical or system rows can have null actors. Case history uses `assignment_changed`. The separate security event uses `case.assignment_changed`.
- Login, assignment and grant changes produce structured logs. Durable audit storage, failure handling and feedback integration remain open with Mohamed and Seif. Case history does not provide a complete security audit.

## Remaining integration work

| Area | Remaining work | Owner |
|---|---|---|
| Permits | Human-made changes with unknown type use `insufficient_data`. A2 requires established permit applicability. Defer A5 while type and applicability are unresolved. Permit lookup remains a proposal. Reserve `no_record` for a successful complete search with no relevant record. Missing records never prove illegal activity. | Sandy and Rana |
| Assets | The field `nearest_asset` reports the highest-impact eligible asset. Distance breaks ties. New assets require criticality from 1 to 5. Legacy rows may lack it. | Sandy and Rana |
| Images | Registration stores metadata and a reference. Agree on private storage, permitted preview crops and access checks. Upload and preview delivery remain pending. | Sandy, Nada and Seif |
| Forecasts | Detection input accepts a forecast. Prediction generation and dashboard delivery still need end-to-end evidence. | Nada and Rana |
| Record editing | Confirm whether the prototype needs general edits, archival or deletion. Preserve referenced history. | Sandy |

## Verification by revision

Results below describe separate runs. Do not add test counts across branches.

| Revision or stage | Evidence |
|---|---|
| PR #2, historical | Empty database upgraded through `39fd871ba391`. |
| Assignment at `e1ea3d9`, historical | 140 SQLite tests and 6 PostGIS endpoint tests passed. The test database matched `b9e4f1a2c6d8`. |
| Assignment at `b7ce1f6`, historical | Disposable PostGIS upgrade, downgrade to base, re-upgrade and Alembic check passed through `b9e4f1a2c6d8`. |
| [PR #19](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/19), separate CORS follow-up | 182 SQLite tests passed, including 24 CORS tests. |
| Area access working tree based on `f881bbe`, committed as `09c2bae` | 183 SQLite tests passed. The synthetic pilot verified grant and revocation, null confidence, reassignment, dismissal, history and 401/403/404 responses. |
| Same area access migration run | PostgreSQL 17.12 and PostGIS 3.7.0. Twelve linear revisions to `c6a9d83f421e`, nine application tables, four spatial columns and three GiST indexes. Empty upgrade, downgrade, re-upgrade and Alembic check passed. |

GitHub Actions runs SQLite tests on pushes to main and pull requests targeting main or feature/backend-assignment. Run PostGIS endpoint tests separately on the combined release candidate. The migration round trip did not exercise those endpoints or rollback with populated data.

See the [schema reference](database-architecture.md) for keys, grant rollout and rollback limits.
