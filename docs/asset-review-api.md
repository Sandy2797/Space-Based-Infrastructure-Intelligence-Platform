# Area 9 database review pilot

The administrator UI can use either local files or the review registry. Keep database mode off until the registry migration has been coordinated with authentication and audit owners. No route creates tables. Run python scripts/verify_asset_source_postgis.py for a disposable migration and concurrent write check. Never point tests at the shared database.

## Server setup after schema rollout

Set AREA9_REVIEW_FILE to the private, original Area9-Review.json outside the repository and any static directory. Set AREA9_REVIEW_SHA256 separately from a trusted digest of the reviewed file. Never take a digest from the requesting client or calculate it automatically at startup. The backend verifies the exact bytes against the pinned civilian file digest. The snapshot field inside identifies the underlying OSM export. The server rejects missing or modified files, including draft exports. A new snapshot needs explicit review and a new pin. Retain each private original for historical context.

Administrators can read GET /api/v1/asset-reviews/area-9 and submit POST /api/v1/asset-reviews/area-9/decisions. Send the snapshot, id, status, evidence and previous revision (0 for the first decision). Valid choices are Pending, Held and Excluded. The server gets the actor from login and assigns the UTC time. Both endpoints return the verified snapshot with database history ordered by increasing revision. Initial Pending and Held labels come from the source file. The first decision stages that site's verified version inside the transaction. No asset import or clearance is exposed.

Review writes use PostgreSQL READ COMMITTED with the registry's area row lock. A stale revision, invalid site or superseded snapshot returns 409. Preserve evidence, reload, and inspect the latest decision. On a storage error reload before retrying. The API provides append-only decision history. Integration with the centralized audit log remains separate. SQLite tests exercise request handling only.

Enable VITE_USE_MOCK=false, VITE_ASSET_REVIEW=true and VITE_ASSET_REVIEW_DB=true on the paired frontend. Test saving and reloading in a disposable environment first. Leave online map tiles off for private review.
