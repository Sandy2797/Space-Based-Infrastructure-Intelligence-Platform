# Week 23H · Deployment and evidence handoff

## Production

PR #46 merged into deploy/vercel-pilot-21k at 2a9a30e. Production deployment dpl_6hCZtivBRYH9DuajAYuhhhX7SWJs serves [the pilot](https://space-based-infrastructure-intellig.vercel.app/). The previous deployment used c8185ee. No schema changes or new permissions were included. The build verified 20 civilian sites, four private image hashes, anonymous denial and the isolated login and review flow. Production password changes and recovery remain disabled. Transport tests do not establish inbox delivery.

For rollback, restore the prior verified deployment through the Vercel project and check the production alias, health, guest route and private access again. Do not run database downgrades for this release.

## Integration branch only

Use [the site checks](week23h-site-review.md) for desk review. Forecast coverage is calculated over open cases visible to the caller. A missing forecast field means that coverage is unknown. An explicit null means no forecast was supplied. The model identification count uses only supplied forecasts as its denominator. Missing confidence stays unscored. No global counts or extra per-case requests are needed.

| Input | Interpretation |
| --- | --- |
| before_image_id, after_image_id, observed_at | Require a confirmed image pair and observation time. A staging timestamp is not an acquisition date. |
| model_version, component_id, pixel_count, area_m2 | Preserve the detector version and supplied component measurements. Missing values remain unavailable. |
| change_score, threshold | Display the raw score separately from confidence. Indicate whether threshold metadata exists without printing its contents. |
| confidence, quality_level, quality_flags | Do not infer a probability from a spectral score. Preserve missing confidence and evidence limitations. |
| forecast | Optional risk and uncertainty from 0 to 1, positive window_days and a separate forecast model_version when available. |

## Integration order

- #24–26 are ancestors of the shared backend. #34, #36, #38 and #39 are ancestors of the released pilot. No replay is required. #29's report change was applied through #46. Its original PR targets a separate frontend branch.
- Keep #31's older query-token proposal out of the pilot. #42 remains Seif's draft. Synchronize against the latest shared backend and verify GIS role scopes before enabling additional routes.
- #4 remains open on Rana's original branch. Review #5 and #15 for overlapping NBVE behavior. Compare #35 and #37 against the released UI before deciding which commits to keep.
- Review #1, #3, #6, #12 and #13 for unique changes with their authors. Never resolve conflicts by replacing the live branch wholesale.
- #44 is a synthetic rehearsal. Port individual reviewed changes to a fresh candidate. Do not merge the full rehearsal. Coordinate audit persistence with Mohamed, imagery and forecast provenance with Nada, and user-facing behavior with Rana before acceptance.
