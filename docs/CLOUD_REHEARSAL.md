# Two cases from observation to review

**Audience** — Sandy leads the demo. A second teammate repeats it using the same code revision and a fresh synthetic database. Allow ten minutes after setup. Record each result in [the checklist](cloud-checks.csv).

## 1 · Public check, read only

Open the [pilot](https://space-based-infrastructure-intellig.vercel.app/) in a signed-out browser. Confirm the sign-in page renders. In a fresh private window open the [case list API](https://space-based-infrastructure-intellig.vercel.app/api/v1/cases). Expect 401 and no records. Record UTC time and deployment ID. The root HTML alone does not establish successful login or a working dashboard.

**Stop here on production or any preview sharing pilot data.** The following steps require an approved write-enabled cloud test deployment with a separate disposable PostGIS database, outbound mail disabled and synthetic accounts. Keep production restrictions unchanged. If unavailable, record BLOCKED for these rows.

## 2 · Set up one clean run

Record the frontend and backend SHAs, deployment origin and database revision. The reference backend is `56fd0188d85e012f8c69043b70f59b7925706e74`, head `f031be97a2c4`. Verify the deployed version independently. Use separate browser profiles for admin, analyst and two active reviewers R1 and R2. Use the test site's own authenticated API client under `/api/v1`. Never paste credentials into the run sheet.

1. As admin, use [the synthetic inputs](demo-inputs.json). POST each body to its path in file order. Save the area ID as AREA and grant only the test analyst access to that area through Administration.
2. Replace $AREA with the returned integer in every image and asset. Save the image IDs as EARLIER and LATER. The references are metadata only. No TIFF fetch is expected.
3. Replace $EARLIER and $LATER with integers in A and B. Submit each detection once. If a response is lost, check the case list before retrying. Match by detection ID, record the generated case IDs and require one case per detection. Use the run sheet instead of hard-coded IDs from previous runs.
4. Verify the dashboard and API share the same test origin or an approved browser origin. Do not proceed if any real records appear.

## 3 · Present the workflow

| Time | Demonstrator action | What to explain |
|---|---|---|
| 0–2 min | Admin opens Overview, Case queue and GIS map. Select A at longitude 31.052, latitude 30.053. | “This is a synthetic candidate. The evidence does not establish a change type or calibrated confidence.” |
| 2–4 min | Recompute A with POST /cases/{A}/recompute. Compare detail and signed-in recommendation. | “Confidence remains null. Missing information needs review. A recommendation is separate from a human decision.” |
| 4–6 min | Open B at 31.05, 30.05. Check its footprint, image dates and selected asset. Inspect the forecast on detection detail and compare A. | “The higher-impact asset can be farther away. The 30-day forecast is illustrative and separate from the observed construction example.” |
| 6–8 min | Assign B to R1 and then R2. Refresh each queue. Test the analyst denial before the reviewer acts. | “Assignment determines who can decide. The former reviewer loses access.” |
| 8–10 min | R2 dismisses B once with a synthetic note. Open History and compare GET /cases/{B}/history with the saved decision. | “The case is dismissed. We verify the actor separately against the persistent audit store when available.” |

## 4 · Reproduce and close

Use PATCH /cases/{B}/assignment with `{"reviewer_id":"<R1 or R2 ID>"}`. Resolve IDs through GET /users?role=reviewer. Use POST /cases/{B}/decision with `{"decision":"dismiss","notes":"Synthetic rehearsal only"}`. Substitute the case UUIDs in all paths. For role checks use the actual signed-in identity, including the analyst with area access. A disabled button alone cannot establish API denial.

Check ordinary responses and exports for restricted permit fields. Only run permit fixtures on disposable CI infrastructure. Include all five results, incomplete coverage, stale approvals and a failed lookup. No record cannot establish illegality. Separate missing forecast data from a zero prediction.

Retain redacted evidence by check ID. Record actual results, including failed requests, and link defects to the deployed SHA. Mark unavailable checks BLOCKED. Report a complete pass only after a second teammate repeats the workflow and the persistent audit criteria pass. Dispose only of the isolated test environment under its normal teardown procedure.
