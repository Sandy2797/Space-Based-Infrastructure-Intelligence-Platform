# Security Testing Plan

## Evidence format
Record test ID, precondition, steps, expected result, actual result, pass/fail, severity, evidence reference, and remediation.

## Authentication
| ID | Test | Expected result |
|---|---|---|
| AUTH-01 | Store a test password | Only an Argon2id hash is stored |
| AUTH-02 | Verify correct password | Authentication succeeds |
| AUTH-03 | Verify incorrect password | Authentication fails without revealing secrets |
| AUTH-04 | Missing/malformed credentials | Safe 4xx response; no traceback or secret leakage |
| AUTH-05 | Expired token | Request is rejected |
| AUTH-06 | Invalid signature / malformed token | Request is rejected |
| AUTH-07 | Inspect logs/responses | No passwords, tokens, signing keys or DB credentials |

## Authorization
| ID | Test | Expected result |
|---|---|---|
| RBAC-01 | Unauthenticated protected request | 401 or agreed equivalent |
| RBAC-02 | Authenticated role calls forbidden endpoint | 403 or agreed equivalent |
| RBAC-03 | Change object ID to another user's restricted object | Access denied |
| RBAC-04 | Analyst attempts permit access | Denied unless explicitly authorized |
| RBAC-05 | Direct API call bypassing hidden UI control | Backend still denies access |

## Upload and integrity
| ID | Test | Expected result |
|---|---|---|
| FILE-01 | Approved file | Accepted after validation; SHA-256 recorded |
| FILE-02 | Unsupported extension/content | Rejected |
| FILE-03 | Oversized file | Rejected safely |
| FILE-04 | Malformed file | Rejected without crashing service |
| FILE-05 | Filename/path traversal attempt | Safe generated storage identifier; no path escape |
| INT-01 | Verify unchanged file | Digest matches |
| INT-02 | Modify registered file | Digest mismatch detected; item marked untrusted |
| INT-03 | Missing file | Verification fails safely |
| INT-04 | Wrong file reference | Verification fails without exposing another file |

## API and operational checks
- Validate request schemas and reject unexpected fields where appropriate.
- Review injection risks and excessive data exposure.
- Run Bandit against the actual Python application directory.
- Run pip-audit against the selected environment/dependency lock.
- Run OWASP ZAP only against the team's local test instance with permission; triage alerts rather than treating every alert as confirmed.

## Limitations
The current repository has no application code or endpoints. These are planned test cases, not executed results. Add concrete endpoint names, fixtures, and evidence after backend implementation exists.
