# Week 23G pilot release review

Base production commit `c8185ee`. Shared backend `4b7e495`. Full rehearsal `b5a6964`. The branches have different histories. Review this small change set against the pilot. Do not promote the full rehearsal or replace the pilot with the shared backend.

## Candidate scope

- Apply the SMTP validation from #45. Keep the existing production write restrictions. Recovery and password change remain disabled. Transport tests use an in-memory mail server substitute and fictional accounts.
- Apply the printable case redaction from #29. Preserve permit status and the time of the last attempted check. Verify that a synthetic private reference and permit geometry stay out of both the page and CSV.
- Verify signed-out private imagery requests and the production write allowlist. Use Python 3.13 for API packaging and the isolated test run.
- No database migration, data import, new permissions, new mail delivery or feature enablement. The isolated preview intentionally has no live API credentials. Do not enter real credentials there.

## Open pull requests at the start of review

| PRs | Finding and next action |
| --- | --- |
| #24, #25, #26 | Their tips are ancestors of the shared backend. Check ownership before closing redundant branches. Do not replay permit migrations. |
| #34, #36, #38, #39 | Their tips are ancestors of the deployed pilot. Preserve the asset registry and its migration after authentication. |
| #35, #37 | Separate UI histories. Compare asset review screens and persistent history against the pilot before taking further changes. |
| #29, #31 | Include only the report fix from #29. Keep fragment-only reset tokens. The older query-token proposal in #31 conflicts with the current mail formatter. |
| #42, #44 | Drafts. Seif should synchronize #42 with the shared backend and complete role-scope checks. #44 is an integration rehearsal only. |
| #4, #5, #15 | Reconcile dashboard and NBVE contracts with Rana. Preserve the current branch name and one recommendation route. Keep missing confidence unscored. |
| #6, #12, #13 | Reconcile contracts and older planning documents with the current code and Nada’s handoff. |
| #1, #3 | Early integration branches have conflicts. Check for unique work before any retirement decision. |

## Release sequence

1. Verify the candidate diff, the Python and dashboard suites, lint, and production-mode UI compilation. The preview uses disposable test fixtures. The separate integration run covers real PostGIS in temporary containers.
2. Before release, check the deployed branch still points to the reviewed base, verify the current backup and restore procedure, and confirm the runtime and production secrets with the deployment owner. Keep the existing pilot account permissions unchanged.
3. After explicit approval, merge only the reviewed candidate into the pilot branch and run its existing cloud checks for database reads, imagery and an isolated write flow. Never promote a preview built without pilot settings.
4. Check signed-out guest navigation, private access denial, an authorized operator’s imagery and review history, and a representative redacted print and CSV. If a check fails, restore the previously verified Vercel deployment. This candidate requires no schema rollback.
5. For subsequent releases, synchronize GIS permissions and account APIs before enabling the matching UI. Coordinate audit storage and migration order with Mohamed. Keep real mail off until controlled inbox delivery is verified. Validate Nada’s outputs and the asset and permit sources before importing them. Complete end-to-end acceptance with the team.
