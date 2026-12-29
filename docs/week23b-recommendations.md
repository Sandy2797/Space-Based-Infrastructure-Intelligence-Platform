# Week 23B • Recommendation API and reviewer handoff

Review proposal for nbve-0.2-preview. The pilot release and shared backend are unchanged.

## Dashboard contract

Read `recommendation.ranked_actions[].effort_level` from new ready recommendations. Show the supplied label beside the action. The raw `effort` is the normalized coefficient used before urgency relief. It does not represent a duration, a probability or the final score. Zero is a valid value. Hide the label when absent or null on older recommendations. Never infer it from the action ID.

| Action | Current effort | Label |
| --- | ---: | --- |
| A1 | 0.5 | medium |
| A2 | 0.3 | low |
| A3 | 0.2 | low |
| A4 | 1.0 | high |
| A5 | 0.0 | low |

Provisional cutoffs are 0.4 inclusive for medium and 0.7 inclusive for high. Both live in config.json. The ranking penalty retains the original numeric effort.

When `missing` includes `confidence`, offer analyst review or additional imagery as unscored guidance. No priority or ranked actions are returned. When it includes `current_permit_verification`, show “Permit result needs to be re-checked”. A missing permit match cannot establish illegality. Previously stored snapshots retain their original text until recomputation.

## Unrated asset policy for review

When `unrated_asset_in_range` is true, show “Nearby asset importance needs verification. Priority uses a lower bound.” The flag covers any unrated asset in range, even when a different asset is selected. Preserve null criticality. Missing flags on historical records mean unknown. Continue showing the separate no-assets, unavailable-data and out-of-range flags.

The selector compares distance-adjusted impact using the lowest permitted criticality for an unrated asset. The engine then applies the configured 0.1 floor. Within 50 m the minimum is 0.2, raising the raw priority by 0.04 relative to an empty area when all other inputs are equal. At 525 m the minimum reaches the floor. At 1,000 m the asset is out of range. Waiting for the next pass (A5) is withheld while any nearby asset needs a rating. The actual rating may be higher, so verify it before relying on the ordering. This policy needs review against labelled cases before release.

## Integration

Feature branches only. Keep the GIS role checks in Seif’s detection router when applying the asset context change. Do not merge the synthetic build scripts or override the production environment. The test dashboard uses sample data. Rana owns the visible effort labels and guidance in PR 4. No schema migration or retrospective update is required.

## Hosted test evidence

| Isolated Preview commit | Result |
| --- | --- |
| [ab4c773](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/commit/ab4c773290704821ea1712820e8392e44ac4ef1f) | 134 Python and 9 frontend checks passed. Alembic reported f031be97a2c4 as the sole head. |
| [8a9ace9](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/commit/8a9ace934fc4666e67de1791c9b28a3d5e5b12aa) on draft PR 42 at [6a498d7](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/commit/6a498d73456ddec78fcd44312101a2860f18dcc5) | 19 authorization and security checks passed. |
| [0ff0404](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/commit/0ff0404260a4ea9178e0ab1a09f5e49a4eaa86c7) | 78 checks passed with the scoring updates and PR 42 together. |

The suites overlap. These are synthetic FastAPI TestClient checks against disposable SQLite databases and component tests, not live requests to a production database. The same valid detection payload returned 401 for guests, 403 for analysts and reviewers, and 201 for administrators. Denied requests left detection and case counts unchanged. Production still disables detection creation. The Python runs reported deprecations for OpenTelemetry and Starlette TestClient.
