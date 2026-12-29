# Reviewed infrastructure sources

This proposal is internal and inactive. Registry metadata is separate from Alembic and the application model registry. Only disposable tests create its three tables. No route accepts review decisions, no operational import is enabled, and the manual asset endpoint is unchanged.

## Transaction contract

Use a fresh session and caller-owned transaction at PostgreSQL READ COMMITTED. Supply the actor ID from authenticated server context. The pilot requires an active admin. A trusted parser must recompute and validate the raw snapshot SHA-256, extract the original fields directly from that snapshot and order source versions by their recorded retrieval time. Never accept a client-supplied clearance list. Only a trusted server policy may create a clearance key after checking source reuse, identity, agreed project scope and geometry. No entries are cleared by default.

1. Stage by area, namespace, source feature ID (including type) and snapshot digest. Preserve the raw label, geometry, CRS, attribution and UTC retrieval time. Repeat submissions return the same version. A newer snapshot requires fresh review.
2. Record each review with its actual actor and evidence. Hold, Exclude and Keep for verification cannot authorize imports. Require a separate explicit Approve decision bound to that exact cleared version. Do not relabel historical draft notes as an administrator's approval.
3. Recheck authorization and clearance at registration. Lock the monitoring area, repeat spatial and duplicate checks, then insert the asset and source receipt together. A replay returns the existing ID. A changed source with an existing link or a duplicate requires human reconciliation. Unknown criticality stays null. A later hold blocks new processing but never silently removes a previously imported asset.
4. Commit in the caller only after the agreed audit event succeeds. A source receipt records the importing actor and decision. The central audit integration and policy provider are still pending.

## Before rollout

Coordinate with Mohamed and Seif before registering models and creating a migration from the then-current single shared head. Add a trusted importer, enforce clearance and restricted-scope policy, and test the migration against a restored copy. Decide how to reconcile near matches and multiple sources for the same facility. No Area 9 candidates are approved by this change.

Run `python -m pytest -q` and `python scripts/verify_asset_source_postgis.py` from the repository root. The latter uses the image of space-infra-postgis to create and remove a new isolated cluster. Only the disposable schema contains registry tables. No real source files or reviewer data are included.
