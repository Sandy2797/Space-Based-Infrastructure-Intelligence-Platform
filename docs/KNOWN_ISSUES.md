# Backend and GIS release notes

Reviewed 1 January 2027 against shared backend `56fd018` on `feature/backend-assignment`. The pilot has a separate release history. This document records source review and acceptance criteria. Check the running release before reporting a pass.

## What changed since 18 December

- Case reads and decisions require sign-in. Analysts need an area grant. Reviewers see only assigned cases. Assignment uses the signed-in administrator. Older rows may lack actor IDs.
- Detection creation requires an administrator. The recommendation route still supports a separate anonymous calculation. Review the intended exposure with Seif before adding live data. Verify the authenticated result against case detail.
- Permit checks support versioned inputs, coverage, approval, expiry and revocation. An unknown human-made activity type requires insufficient data. Only a successful, complete applicable search can establish no matching record. Neither result establishes illegality.
- An unrated nearby asset is distinct from absent assets. Check the minimum impact assumption and withholding of the wait action. The legacy nearest_asset field represents impact selection within 1 km. Distance breaks ties.
- Missing confidence stays null. Keep descriptive guidance separate from calibrated scores. Check the case again after recomputation.

## Open items and exit criteria

| Priority | Owner | Remaining check | Evidence needed |
|---|---|---|---|
| Before review writes | Sandy and Seif | Confirm the release, isolated database, origin policy, protected routes and role boundaries. | Browser test and the access matrix in the [rehearsal](CLOUD_REHEARSAL.md). |
| Before claiming durable audit | Mohamed and Sandy | Connect the persistent writer. A history row or structured log alone cannot prove persistence. | Match case, actor and outcome, then demonstrate rollback on writer failure in isolation. |
| Before invitation rollout | Seif and Mohamed | Follow the [migration order](contracts/phase25-invitations-audit.md). Recheck the shared head after each merge. | One chain, tests from prior revisions, atomic redemption and no changes to existing review history. |
| Before real permit matching | Sandy and data owner | Keep unapproved sources disabled. Verify coverage and source dates. | [Synthetic scenarios](permit-service.md), expiry and redaction checks plus an authorized source before live use. |
| Before real model ingestion | Nada and Sandy | Check each input digest, acquisition metadata, bands, grid and component IDs. Preserve originals. | Reconcile actual CSV and GeoJSON under [PR #48](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/48). A synthetic count alone cannot validate a delivery. |
| Before forecast demonstration | Nada, Rana and Sandy | Check forecast period, uncertainty and model provenance with a real handoff. | Two responses with and without prediction. Distinguish forecasts from observations on the map. |
| Before asset import | Sandy | Verify site identity, scope, overlap and provenance. | Explicit approval per site. A review draft alone does not authorize import. |

## Verification boundaries

Use EPSG:4326 longitude then latitude for API geometry. Use a metric CRS for distances and area. Image registration stores metadata. It does not establish permission to expose original rasters. Record missing acquisition dates and unconfirmed cloud masks explicitly. Keep private evidence, tokens, addresses and reviewer exports outside Git.

Recheck the [API reference](API.md) and record the exact deployment and database revision for each run. The registry revision at this snapshot is `f031be97a2c4`. Never infer the production revision from a branch or use a populated database for a downgrade rehearsal.
