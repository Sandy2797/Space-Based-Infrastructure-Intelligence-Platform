# Security Testing Plan

## Evidence format
Record test ID, precondition, steps, expected result, actual result, pass/fail, severity, evidence reference, and remediation.

## Automated standalone security tests

The security unit-test suite is executed in GitHub Actions using Python 3.13:

```bash
python -m pytest security/tests -q
```

Latest verified result with the dependency-audit workflow enabled:
- **107 passed in 0.84 seconds** on security CI revision `8a9f58bd2bfb1f6575ef82100d6c9e2a76a0982d` (Python 3.13).
- `pip check`: no broken requirements found.
- `pip-audit`: no known vulnerabilities found in the isolated workflow dependency environment.
- Bandit production-code scan step: completed successfully.
- No application/API integration tests are included in this count.

The test suite covers:
- Argon2id password hashing and verification.
- JWT creation, signature validation, expiration, required claims, and unsupported-role rejection.
- Security configuration validation.
- Proposed role/permission helpers and isolated object-scope helper behavior.
- Streaming SHA-256 calculation and integrity verification outcomes.
- Provenance model validation, immutability, and derivative-reference rules.
- Audit-event model validation and structured JSON logging.
- Upload filename, extension, signature, size, stream handling, and upload-policy immutability.

## CI checks

The security workflow runs:
- Python 3.13 test suite.
- `pip check` for installed dependency consistency.
- `pip-audit` against the isolated dependencies installed by this workflow.
- Bandit against `security/`, excluding the test directory.

The workflow's dependency audit covers the security test environment installed in the workflow. It does **not** audit Sandy's separate backend `requirements.txt` while PR #2 remains separate and unmerged.

The Bandit workflow scan covers the standalone `security/` directory only. It is not a scan of the full integrated application.

## Planned integration tests

### Authentication
| ID | Test | Expected result |
|---|---|---|
| AUTH-01 | Store a test password | Only an Argon2id hash is stored |
| AUTH-02 | Verify correct password | Authentication succeeds |
| AUTH-03 | Verify incorrect password | Authentication fails without revealing secrets |
| AUTH-04 | Missing/malformed credentials | Safe 4xx response; no traceback or secret leakage |
| AUTH-05 | Expired token | Request is rejected |
| AUTH-06 | Invalid signature / malformed token | Request is rejected |
| AUTH-07 | Inspect logs/responses | No passwords, tokens, signing keys or DB credentials |
| AUTH-08 | Inactive user | Authentication and protected access are denied |
| AUTH-09 | Refresh-token reuse | Reuse is rejected after rotation |
| AUTH-10 | Logout | The agreed server-side session is revoked |

### Authorization
| ID | Test | Expected result |
|---|---|---|
| RBAC-01 | Unauthenticated protected request | 401 or agreed equivalent |
| RBAC-02 | Authenticated role calls forbidden endpoint | 403 or agreed equivalent |
| RBAC-03 | Change object ID to another user's restricted object | Access denied |
| RBAC-04 | Analyst attempts permit access | Denied unless explicitly authorized |
| RBAC-05 | Direct API call bypassing hidden UI control | Backend still denies access |
| RBAC-06 | Role is changed in the User record | Authorization uses the authoritative current role |

### Upload and integrity
| ID | Test | Expected result |
|---|---|---|
| FILE-01 | Approved raster | Accepted only after full parser validation; SHA-256 recorded |
| FILE-02 | Unsupported extension/content | Rejected |
| FILE-03 | Oversized file | Rejected safely |
| FILE-04 | Malformed raster with plausible signature | Rejected by full Rasterio/GDAL parsing |
| FILE-05 | Filename/path traversal attempt | No path escape; opaque storage identifier used |
| INT-01 | Verify unchanged file | Digest matches |
| INT-02 | Modify registered file | Digest mismatch detected; item marked untrusted |
| INT-03 | Missing file | Verification fails safely |
| INT-04 | Wrong file reference | Verification fails without exposing another file |
| INT-05 | Derivative lineage | Parent and processing history are validated and persisted |

### Audit and operational checks
- Verify the single team-approved audit service records security events.
- Verify sensitive values are excluded from logs and persistent audit records.
- Verify agreed retention and append-only/tamper-resistance controls.
- Run OWASP ZAP only against the team's own authorized local test instance; triage alerts rather than treating every alert as confirmed.
- Run Gitleaks against the latest source tree and full Git history before release.

## Current limitations

The unit tests exercise standalone security modules. They do not establish that authentication, refresh-token rotation, logout, FastAPI route protection, database-backed object authorization, persistent audit records, or image hash/provenance persistence have been integrated into the shared backend.

PR #2 contains the separate FastAPI backend implementation, but it remains an open pull request rather than code merged into `main`. Complete the integration tests after the shared backend and agreed contracts are available.


## Gitleaks verification — 7 December 2026

Gitleaks version: 8.30.1

Scanned commit:
`967576d1da278a4490c19e89ae6c4f3575372f8d`

### Git history scan
- Scope: 86 commits.
- Scanned bytes: approximately 439,497.
- Result: No leaks found.
- Findings: 0.

### Current working-tree scan
- Scope: Project working tree.
- Scanned bytes: approximately 493,261.
- Result: No leaks found.
- Findings: 0.

The local virtual environments `.venv/` and `.venv313/` were excluded because they contain installed third-party dependencies and test data. All default Gitleaks detection rules remained enabled.

The initial unfiltered directory scan reported 422 generic-api-key matches, all located inside those virtual environments. The final source-tree scan excluded those directories rather than disabling any detection rule.

JSON scan reports:
- `security/reports/gitleaks-git-2026-12-07.json`
- `security/reports/gitleaks-dir-2026-12-07.json`

These results apply to the recorded commit and scan scope; they do not certify the complete integrated platform.


## Gitleaks verification — 7 December 2026

Gitleaks version: 8.30.1

Scanned commit:
`967576d1da278a4490c19e89ae6c4f3575372f8d`

### Git history scan
- Commits scanned: 86.
- Scanned bytes: approximately 439,497.
- Findings: 0.
- Result: No leaks found.

### Current working-tree scan
- Scanned bytes: approximately 493,261.
- Findings: 0.
- Result: No leaks found.

The local virtual environments `.venv/` and `.venv313/` were excluded because they contain installed third-party dependencies and test data. All default Gitleaks detection rules remained enabled.

The initial unfiltered directory scan reported 422 generic-api-key matches, all located inside those virtual environments. The final scan excluded those directories rather than disabling any detection rule.

### Evidence files
- `security/reports/gitleaks-git-2026-12-07.json`
- `security/reports/gitleaks-dir-2026-12-07.json`

These results apply to the recorded commit and documented scan scope. They do not certify the complete integrated platform.
