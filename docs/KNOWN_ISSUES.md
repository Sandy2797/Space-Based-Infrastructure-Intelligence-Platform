# Backend and GIS known issues

Updated 18 December 2026 for `feature/backend-assignment` at `e1ea3d9`.

[PR #2](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/2) merged the core GIS and detection APIs into `main` at `0562818`. The NBVE changes, cases, users, history, account status and assignment features remain on the follow-up branches.

## Before the demo

**Use synthetic data until access controls are in place.** Anyone who can reach the API can read cases, decide eligible cases, list reviewers and change assignments.

| Issue | Current behavior | Next step |
|---|---|---|
| Missing confidence | With `confidence=null`, NBVE produces no ranking. The case enters `needs_more_information` and a decision returns HTTP 409. | Agree on a review path that preserves null confidence (Rana, Nada and Sandy). |
| Duplicate route | This branch and [PR #5](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/5) both define `GET /api/v1/detections/{id}/recommendation`. This branch recalculates recommendations, so the response can differ from the saved case. | Choose one handler and agree when to use the saved result (Rana and Sandy). |
| Asset selection | `nearest_asset` shows the highest-impact asset within the monitoring area at a distance of less than 1,000 m. Distance breaks ties. | Confirm the impact rule and asset availability flags (Rana and Sandy). |
| Dashboard | Without CORS, a dashboard on another origin needs a proxy. | Agree on the dashboard origin, configure CORS and test the browser workflow (Sandy and Rana). |
| AI integration | The dashboard and API have yet to run together with Nada's output. | Check `evidence` vs `evidence_quality`, asset ID types and polygon footprints with Nada and Rana. |

## Assignment and access

- `PATCH /api/v1/cases/{id}/assignment` assigns one active reviewer or clears the assignment. Changes create an `assignment_changed` history event.
- `GET /api/v1/users?role=reviewer` lists active reviewers. The case filter `assigned_to` accepts a reviewer ID or `unassigned`. The value `me` returns HTTP 422.
- Accounts start as `inactive`. Only `active` accounts pass the login check. A `suspended` account cannot authenticate. Account creation, activation and login endpoints are pending.

### Access rules pending authentication

Decisions and events currently lack an authenticated actor. Once Seif supplies the authentication dependencies, Sandy can enforce these rules.

- Restrict assignment and the reviewer list to admins. Reviewers can access only their assigned cases. Return HTTP 404 for cases outside their scope.
- Allow analysts to view and recompute cases. Return HTTP 403 for analyst decisions.
- Resolve `assigned_to=me` from the signed-in user. Use that identity for `reviewer_id` on new decisions and `actor_id` on new events. Older decisions keep their null reviewer IDs.

## Other open work

| Area | Remaining work | Owner |
|---|---|---|
| Audit and feedback | Case history exists. Persistent audit storage and feedback fields are pending. Seif still needs to confirm the event names. | Mohamed and Seif |
| Permits | For human-made changes with an unknown type, confirm `insufficient_data` with Rana. Once records are connected, use `no_record` only after a successful lookup finds no match. A missing record does not establish illegal activity. | Sandy and the team |
| Images | Registration stores metadata and a `file_reference`. Agree on shared storage before adding uploads and previews. | Team |
| Forecasts | The API accepts forecast input. No component produces it yet. | Forecast owner |
| Record editing | General update and delete endpoints are pending. | Sandy |

## Local verification

These checks ran locally on 18 December 2026 at `e1ea3d9`. GitHub Actions runs the SQLite suite on `main` and pull requests into it. PostGIS tests run manually.

| Check | Result |
|---|---|
| `python -m pytest -q` | 140 SQLite tests passed |
| `python -m pytest integration_tests -q` | 6 PostGIS tests passed on `space_infra_test` |
| Alembic `heads` and `current` | Single head `b9e4f1a2c6d8` matched the existing test database |
| `python -m alembic check` | No new upgrade operations detected |

PR #2 recorded an empty-database upgrade through `39fd871ba391`. A fresh upgrade, downgrade and re-upgrade of the extended chain through `b9e4f1a2c6d8` still need verification on a disposable PostGIS database.
