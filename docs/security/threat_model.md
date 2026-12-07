# Security Threat Model

## Scope
This document covers the Trusted Data & Access Control component. It is a first-pass design based on the team implementation guide; update it when backend APIs, storage, datasets, and deployment architecture are confirmed.

## Security objectives
- Confidentiality: restrict permit records, user data, and sensitive infrastructure information to authorized roles.
- Integrity: detect unauthorized changes to registered imagery and provenance metadata.
- Availability: prevent malformed uploads and abusive requests from exhausting resources.
- Accountability: record security-relevant actions without logging passwords, tokens, signing keys, or restricted record contents.

## Assets
| Asset | Security concern | Initial protection |
|---|---|---|
| Satellite imagery and derivatives | Disclosure or alteration | Access classification, provenance, SHA-256 verification |
| Permit records | Sensitive information disclosure | Least privilege, server-side authorization |
| User accounts and credentials | Account takeover | Argon2id password hashing, secure token/session controls |
| Cases and reviewer decisions | Unauthorized changes | Object-level authorization, audit events |
| Model outputs and detections | Misrepresentation or tampering | Provenance, uncertainty, human review |
| Audit events | Repudiation or sensitive-data leakage | Restricted access, redaction |
| GIS layers and external data | Spoofing or stale inputs | Source identification, validation, access controls |

## Trust boundaries
1. Browser/client to backend API.
2. Backend API to database.
3. Backend to file/object storage.
4. Backend to AI/image-processing workers.
5. Platform to external imagery/GIS/data providers.
6. User roles and administrative functions.

## Threat register
| ID | Threat | Impact | Likelihood | Initial mitigation |
|---|---|---:|---:|---|
| T-01 | Stolen or guessed credentials | High | Medium | Argon2id, login throttling, secure token handling |
| T-02 | Privilege escalation / role bypass | High | Medium | Server-side permission checks on every protected endpoint |
| T-03 | Insecure direct object reference | High | Medium | Verify ownership/scope for every object ID |
| T-04 | Permit data exposed to unauthorized role | High | Medium | Least privilege, field-level restrictions, access tests |
| T-05 | Malicious or malformed upload | High | Medium | Size/type/content validation, safe storage names |
| T-06 | Image changed after registration | High | Medium | SHA-256 at registration and re-verification |
| T-07 | Provenance metadata falsified | High | Medium | Controlled metadata creation and audit trail; hash alone does not prove supplier identity |
| T-08 | Secrets disclosed in source control or logs | High | Medium | Environment configuration and secret redaction |
| T-09 | API injection or excessive data exposure | High | Medium | Schema validation, parameterized queries, response allow-lists |
| T-10 | Audit log reveals sensitive information | Medium | Medium | Event allow-list and redaction rules |

## Assumptions and limitations
- Access to imagery does not automatically grant access to permit records; each source has its own authorization policy.
- Only authorized imagery and permit data may be used.
- Use anonymized or clearly labelled mock permit records until real records are approved.
- Missing permit records mean “unverified/no record”; they do not establish illegality.
- Predictions must communicate uncertainty and support human review; they are not guaranteed events or legal decisions.
- The default `main` branch is still the minimal baseline while Sandy's backend PR #2 remains open. PR #2 contains the current FastAPI application, SQLAlchemy models, API schemas, database access and image-registration services; it is not yet merged into `main`. The deployed topology, production storage controls and complete API authorization policy remain unconfirmed.

## Next review inputs
- Confirm backend framework, database, identity source, endpoints, and storage references with Sandy.
- Confirm audit event vocabulary and retention with Mohamed.
- Confirm role-specific frontend behaviours with Rana.
- Confirm dataset permissions and provenance needs with Nada.
