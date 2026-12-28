# Week 22 • Dashboard rehearsal

Use the protected Vercel [Case A Preview](https://space-based-infrastructure-intelligence-platform-l5bek6iul.vercel.app/cases/case-0005). Check for **Sample data** and **Viewing as**. If you see a staff sign-in form, stop and check the URL. Use one tab and navigate inside the app. Reload to reset all sample changes. No pilot credentials, actual permits or imagery are required.

## Case A • Uncertain observation

1. Start as Admin. Use the direct link or open `case-0005` (detection `det-0005`).
2. Check the missing confidence and insufficient permit evidence. Select **Recompute**.
3. Confirm the case still needs more information. No final decision should be available. Missing evidence cannot establish an unauthorized change.

## Case B • Reviewer handoff

1. Open `case-0001` (detection `det-0001`). The synthetic 90-day forecast illustrates a prediction, separate from the observation. A missing permit record does not establish illegality.
2. As Admin choose **Reviewer B** and **Save assignment**. Switch **Viewing as** to Reviewer A. Verify the former reviewer loses access.
3. Switch to Reviewer B. Open the case from the queue if needed. Choose **Dismiss** and **Yes, dismiss**. This exercises a final state using a fictional case.
4. Check History for one dismissal. Verify a second decision is unavailable. Reload to reset.

## Build evidence

[Reviewed commit 003c2c3](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/commit/003c2c342d1bd56d85e99782ccda7e1ddfc9f357) on `test/week22-dashboard-rehearsal`, based on pilot c8185ee. Vercel deployment `dpl_5qTMfe24z2GVEJbwB9NQDNzyNDZc` reached READY. The hosted Case A route returned HTTP 200. To repeat the automated run, redeploy this commit as Preview on the same branch. Check the build log before using the demo.

| Suite | Observed |
| --- | --- |
| test_cases, test_permit_api, test_permit_service | 78 passed in 36.05 s |
| week22, pages, rules | 9 passed across 3 files |
| TypeScript and Vite | Build succeeded |

The Python checks used 3.15.2. FastAPI emitted two deprecations for OpenTelemetry and Starlette TestClient. Vercel selected 3.12 for the function runtime. Align the versions before claiming runtime parity. These are targeted checks, not the full regression suite.

## What the checks establish

The dashboard uses sample IDs in memory. The API tests generate independent IDs in disposable SQLite fixtures and run FastAPI requests with signed test identities. The two runs do not exchange data. The UI fixture illustrates no_record for B. Real permit coverage and model accuracy remain unevaluated.

The API rehearsal checks one case per detection, null confidence after recomputation, analyst denial (403), former reviewer denial (404), repeat decision rejection (409) and one saved decision. It matches the actor and case across the decision, history and captured structured event, checks the decision ID and excludes free text from the event. The logging test captures INFO messages. It does not prove production delivery or durable audit storage.

## Open work in priority order

| Week | Priority | Completion evidence |
| --- | --- | --- |
| 23 | P0 | With Mohamed, persist the decision audit transactionally. Test rollback, retry and retrieval after restart. Coordinate any new migration with Seif and rehearse upgrade, downgrade and upgrade on disposable PostGIS. |
| 24 | P0 | Use isolated hosted PostGIS and staff test identities for a browser-to-API replay. Reconcile IDs and check redaction in reports. Keep production case writes disabled until reviewed. |
| 25 | P1 | With Nada and Rana, validate the forecast version, period, uncertainty and missing-forecast display. Resolve the five pending site identities before considering import. |
| 26 | P1 | Reconcile the release branch with the team, verify deployment routing and rollback, repeat the demo and archive signed-off evidence. |

No schema changes in this rehearsal. The test branch is for review only. Do not promote the sample deployment to Production.
