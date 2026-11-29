# Security Requirements — Draft for Team Review

These requirements translate the preliminary threat model into testable expectations. Confirm them with the team before treating them as approved acceptance criteria.

| ID | Requirement | Verification |
|---|---|---|
| SEC-001 | Authentication must be implemented in the shared backend; no duplicate standalone identity service without team approval. | Architecture and code review |
| SEC-002 | Passwords must be stored using a maintained Argon2id implementation; plaintext and reversible password storage are prohibited. | Unit test and database inspection in a test environment |
| SEC-003 | Signing keys and database credentials must be supplied through secure configuration, not committed to source control. | Repository and deployment configuration review |
| SEC-004 | Tokens/sessions must have agreed expiry, validation, logout/revocation, and secret-rotation behaviour. | Authentication tests and configuration review |
| SEC-005 | Every protected endpoint must enforce authorization server-side and deny by default. | Role-by-endpoint API tests |
| SEC-006 | Authorization must include object-level scope/ownership checks, not only role checks. | Cross-user/object ID tests |
| SEC-007 | Permit records must have an independent authorization policy from imagery and GIS data. | Data-access matrix and API tests |
| SEC-008 | Uploads must be validated for size, allowed type/content, and safe storage handling. | Upload test suite |
| SEC-009 | Original imagery must be retained separately from processed derivatives, with a traceable relationship. | Storage review and provenance tests |
| SEC-010 | SHA-256 must be calculated for registered approved files and rechecked before the file is treated as trusted evidence. | Integrity unit and integration tests |
| SEC-011 | Integrity mismatches must be recorded and the affected item must not be presented as verified/trusted without a warning. | Tamper test and UI/API review |
| SEC-012 | Provenance must identify the source, acquisition/receipt timing, file reference, hash, classification, and processing history where applicable. | Metadata schema validation |
| SEC-013 | Security/audit events must not contain passwords, bearer tokens, signing keys, DB credentials, or unnecessary restricted record contents. | Log review and automated redaction tests |
| SEC-014 | Security-relevant actions and failures must be auditable using a team-approved event vocabulary and retention policy. | Audit integration tests and review |
| SEC-015 | Predictions and detections must communicate uncertainty and support human review; they must not be represented as guaranteed events or legal determinations. | Product/UI review |

## Approval status
All requirements are draft. SEC-001, SEC-004, SEC-007, SEC-012, and SEC-014 depend on decisions or handovers from the backend, data, and audit owners.
