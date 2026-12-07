# Asset Inventory — Trusted Data & Access Control

This is a preliminary inventory based on the implementation guide. Owners, actual storage locations, and final classifications must be confirmed with the relevant team members.

| ID | Asset | Examples / contents | Proposed classification | Primary security concern | Owner / contact |
|---|---|---|---|---|---|
| A-01 | Satellite imagery | Original raster scenes and metadata | Restricted until provider terms are checked | Unauthorized disclosure, alteration, misuse | Nada / data owner TBD |
| A-02 | Processed imagery | Crops, tiles, normalized images, derived layers | Same or stricter than source | Loss of lineage, unauthorized modification | Nada / processing owner TBD |
| A-03 | Infrastructure GIS layers | Asset boundaries, coordinates, network layers | Restricted pending data-owner review | Sensitive location disclosure, tampering | Data/GIS owner TBD |
| A-04 | Permit records | Permit identifiers, status, dates, associated entities | Restricted | Unauthorized disclosure or incorrect status interpretation | Mohamed / data owner TBD |
| A-05 | User accounts | User IDs, roles, account status | Confidential | Account takeover, privilege escalation | Sandy / backend owner |
| A-06 | Credentials and secrets | Password hashes, signing keys, DB credentials | Secret | Credential compromise, unauthorized access | Sandy / backend owner |
| A-07 | Cases and reviewer decisions | Case metadata, assignments, comments, decisions | Restricted | Unauthorized reads/changes, repudiation | Mohamed / workflow owner |
| A-08 | AI detections and model outputs | Detection geometry, scores, uncertainty, model version | Internal or restricted pending review | Tampering, misleading certainty, loss of provenance | Nada / AI owner |
| A-09 | Audit/security events | Login, access-denied, role changes, integrity failures | Confidential / restricted | Log tampering, sensitive data leakage | Mohamed / audit owner |
| A-10 | External source references | Provider, acquisition date, dataset IDs, licenses | Internal | Untraceable or unauthorized data use | Data owner TBD |

## Trust boundaries
- TB-01: User browser to backend API.
- TB-02: Backend API to database.
- TB-03: Backend to image/file storage.
- TB-04: Backend to AI/image-processing worker.
- TB-05: Platform to external imagery, GIS, and permit-data providers.
- TB-06: Admin, analyst, and reviewer privileges. Role identifiers are aligned with the initial prototype proposal; the permission matrix and object-level assignments remain subject to team approval.

## Handling rules
- Do not commit restricted imagery, permit records, credentials, or private datasets to Git.
- Use approved or anonymized data; clearly label synthetic samples as mock.
- Access to imagery does not imply access to permit data.
- Apply the most restrictive source classification to derivatives unless the data owner approves a different classification.
- Missing permit data must be labelled unverified/no-record, not interpreted as evidence of illegality.
- Final classification and retention periods are decisions for the data owners, not assumptions made by the security implementation.
