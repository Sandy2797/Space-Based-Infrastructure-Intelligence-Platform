# Requirements and verification evidence

The identifiers follow the 23 December 2026 SUT BRD. This review covers shared backend 56fd018. C01–C25 refer to [the proposed checklist in PR #50](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/50/files). A test link identifies a place to look for evidence. It does not certify a pass on the current deployment.

## Functional requirements

| ID | Capability | Code or evidence | Remaining acceptance work |
|---|---|---|---|
| FR-01 | Authentication and scope | [Assignment](../../test/test_assignment.py), [access rules](../phase4-security-readiness.md) | C02 returned 401 on the pilot. Repeat C12–C16 across reviewer and analyst sessions. |
| FR-02 | Account administration | [Recovery](../../test/test_password_reset_confirmation.py), [invitation contract](../contracts/phase25-invitations-audit.md) | Test one-time redemption, simultaneous requests, stale delivery failure and C21 rollback once persistence lands. |
| FR-03 | Imagery and provenance | [Image model](../../app/models/satellite_image.py) | C06 covers metadata. Verify real digests, dates, version lineage and authorized previews separately. |
| FR-04 | Change detection and origin | [Detection tests](../../test/test_detections.py) | C07–C08 check case creation and mapping. Score held-out detection and origin labels separately. |
| FR-05 | Evidence quality | [Case tests](../../test/test_cases.py) | C09 must preserve null confidence and explain missing evidence. |
| FR-06 | Impact | [Asset tests](../../test/test_infrastructure_assets.py), [ranking](../../test/test_week23b.py) | C10 plus unrated, absent and out-of-area asset fixtures. |
| FR-07 | Prediction | [Detection model](../../app/models/detection.py) | C11 checks presentation. Compare actual forecasts against persistence using later observations. |
| FR-08 | Permit lookup | [Service](../../test/test_permit_service.py), [API](../../test/test_permit_api.py) | C22–C24 using synthetic records. Verify all five outcomes, stale data and redaction before using approved records. |
| FR-09 | Recommendation | [Engine](../../test/test_nbve_engine.py) | Compare effort and findings with a fixed policy. Verify effort labels separately from probability. |
| FR-10 | GIS and filters | [Browser access](../../test/test_dashboard_cors.py) | C03 and C08 plus search, clear filters, selected map features and export scope. |
| FR-11 | Decisions and feedback | [Workflow](../../test/test_cases.py) | C12–C19 and feedback review. A saved decision does not demonstrate learning. |
| FR-12 | Integrity, audit and reports | [Primitives](../../test/test_security_primitives.py), [history](../../app/models/case.py) | C19–C21 and C24. Verify durable events, altered-file detection and restricted fields in exports. |

## Non-functional acceptance criteria

These are targets. Save the workload, results, UTC time and deployment revisions with each run.

| ID | Verification method | Evidence still needed |
|---|---|---|
| NFR-01 | Four of five new users complete review unaided within five minutes. | Timed usability sessions |
| NFR-02 | At least 99% availability over seven days excluding planned maintenance. | Time series with exclusions. C01 alone is insufficient. |
| NFR-03 | 20 concurrent users and 1,000 synthetic cases. | Controlled test meeting NFR-05 |
| NFR-04 | Authenticate and authorize protected operations and verify password storage. | C02 and C12–C16 plus credential storage review |
| NFR-05 | At least 95% of standard reads within two seconds across at least 100 requests. | Latency distribution and error counts |
| NFR-06 | Chrome, Edge and Firefox across widths 320–1920 pixels. | C03 repeated across the browser matrix |
| NFR-07 | Verify source references and detect every intentional file alteration. | Controlled fixtures and digest checks |
| NFR-08 | Trace each assignment, decision and access change to an actor and time. | C19–C21 plus grant and revocation history |
| NFR-09 | Reproduce setup, migrations and critical tests. | C04–C05 and second-operator C25 |
| NFR-10 | Restore to an isolated database in 30 minutes with verified rows and relationships. | Timed restore and reconciliation |
| NFR-11 | Explain each recommendation and relevant uncertainty. | C09–C11 plus reviewer confirmation |

## Consistency review

The earlier synthetic demonstration, the two HTTP observations on the pilot and the image annotation exercise have separate evidence. The pilot returned HTML at the root and denied an anonymous case read. The remaining 23 checklist rows were unverified in that run. Neither imagery agreement nor valid polygon counts measure model accuracy.

For any new release record the tested SHA, deployment, migration head and actual results. Do not run the synthetic write workflow on a preview that shares pilot data. Use a separate disposable database. Keep tokens, individual annotations, private imagery and permit references out of version control.
