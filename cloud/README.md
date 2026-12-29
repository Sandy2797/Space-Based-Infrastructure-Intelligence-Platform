# Shared deployment

Use render.yaml from deploy/shared-platform-21k. The free PostgreSQL service is a temporary integration pilot and expires in 30 days. Do not use it for durable project records. Select a retained PostgreSQL plan with backups and a suitable data region before real migration. The private connection is injected at runtime. Only HTTPS application traffic should be exposed. Do not add a public database allowlist.

Enter the first administrator email and unique password of 16 or more characters only in the host's secret settings. Remove the bootstrap values after confirming access. Subsequent starts never replace existing accounts. The host initializes only space_infra_pilot. Enabling a persistent service and migrating an existing installation are separate actions.

The UI uses same-origin /api/v1. The public explorer is linked through /explore. Employee actions require authentication. Raw GIS catalog routes are temporarily admin-only until area-scoped GIS access is complete. Existing case scope is enforced by the API. SMTP, employee invitations and private imagery storage require separate integration.

Use hosted checks on every proposed change. Push verified revisions to the deployment branch and confirm the host's health check and live URL after each deployment. Run disposable tests in hosted CI only. Do not create synthetic cases in shared project data.

For cutover, pause writes and restore a reviewed backup in a separate private database before first startup. Compare revisions, counts, SRIDs, role assignments and staged imagery references. Transfer original rasters separately to private durable storage and verify integrity. Keep the prior installation intact until acceptance. Never commit backups or private review exports. Configure AREA9_REVIEW_FILE and AREA9_REVIEW_SHA256 only after restoring the approved study area and provisioning the verified file privately.
