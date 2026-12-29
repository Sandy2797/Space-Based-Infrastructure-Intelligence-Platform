# Week 21J integration rehearsal

This draft combines the exact authentication and registry heads for isolated tests. It does not approve either dependency. Review authentication in #28, source tracking in #34 and administrator decisions in #36. Confirm their approved revisions and the current backend head before integration. Avoid replaying the registry twice if dependencies are squash merged.

The proposed chain is de91b603ad72 → e7c4a9b21d63 → f031be97a2c4. Confirm the audit owner has no competing migration before promotion. An audit migration should use the then-current single integrated head. No audit parent is reserved by this draft.

In a disposable PostGIS cluster, run python scripts/verify_asset_source_postgis.py to upgrade, reverse the empty registry, reapply, compare metadata and exercise competing writes. Never run the downgrade on shared data.

Before rollout, stop writers, verify the target database and single head, restore a fresh backup in isolation and compare user, case, imagery and asset counts. Apply only reviewed revisions during a coordinated window. Verify counts and three empty registry tables before enabling any review service. Keep the snapshot and its trusted digest private. Roll back application exposure first and preserve registry records for forward repair.

Public visitors use a separate read-only comparison. No employee tools, database connection, private inventory or authoritative decisions are served there.
