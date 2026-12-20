# Analyst access to cases

Apply revision c6a9d83f421e before running the changed application. The new table
starts empty. Identify approved analysts and areas before rollout. An admin must
provision explicit grants before analysts will see any cases. Update synthetic
pilot fixtures to grant the pilot analyst access after area creation.

An authenticated admin sends PATCH to
`/api/v1/monitoring-areas/{area_id}/access/{user_id}` with JSON
`{"active":true}` to grant or `{"active":false}` to revoke. Both return 200
with user_id, monitoring_area_id, active and changed. Repeating the request
returns changed=false. The server derives the actor from the current user.
Only active analysts can receive access (409 otherwise). Revocation is allowed
even after suspension or a role change. Unknown users and areas return 404.

An analyst must have a current grant for the common area of both images.
The same check applies to case counts, search, pages and direct actions.
Out-of-scope cases return 404. Existing role rules still apply inside scope.
Revocation deletes the row and takes effect on the next request, including
requests with an existing token. Suspension blocks authentication but preserves
grants. Revoke before role changes or reactivation if access should end.

This change covers case scope and grant management only. Other resource routes
need separate authorization before use with restricted data. The proposed
area.access_granted and area.access_revoked events are logged after commit.
They have no durable store or retry guarantee yet. Downgrading this revision
drops grants. Use only an isolated database for rollback testing.
