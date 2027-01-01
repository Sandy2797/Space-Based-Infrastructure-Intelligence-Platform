# Backend and GIS architecture

This snapshot describes the shared backend at `56fd018` and the separate cloud pilot at `503ac07`. Alembic revision `f031be97a2c4` identifies the shared schema in source. Check each deployment independently. A source revision does not establish the running database revision.

![Browser, FastAPI services and storage](System-Architecture.svg)

The arrows show request direction. The browser talks to FastAPI. The backend enforces role and object scope for protected data. Stored image references and file contents have separate lifecycles. The guest explorer and the signed-in case workflow have different permissions. Keep the pilot write restrictions unchanged.

The team has compared Sentinel-2 imagery separately from the synthetic case workflow. Multispectral ingestion needs the actual file handoff in [PR #48](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/48). A prediction must retain its period and uncertainty. A missing confidence value stays null.

## Database relationships

![Seventeen application tables grouped by workflow](Database-ERD.svg)

The diagram shows selected fields. Open [the editable source](SpaceInfra-Diagrams.drawio) in diagrams.net to edit either page. Keep both SVG previews in sync. Review [model definitions](../../app/models), [Alembic metadata](../../migrations/env.py) and [migrations](../../migrations/versions) before revising.

- The 17 distinct application tables include three asset registry tables. Repeated entities make individual relationships easier to follow. Alembic bookkeeping, PostGIS objects and local staging are outside this count.
- Each detection references two image IDs. The unique detection ID on cases permits at most one case. Automatic case creation is application behavior. No direct foreign key joins a detection to a nearby asset. The service evaluates spatial context.
- A case can be unassigned. Legacy decisions and events can have missing actors. Both the recipient and grantor in user_monitoring_area_access reference users. Rate-limit buckets stand alone.
- Permit checks have a composite primary key of case ID and attempt number. They may reference a source version alone. A matched or mismatched record must belong to that version. See [permit rules](../permit-service.md).
- A source link uses area ID, namespace and feature ID as its key. It references an area, an asset, a unique decision and the importing user. Review decisions alone do not prove import.
- Case history and persistent audit are separate requirements. Invitation persistence and the general audit store are outside this revision. Follow the [migration coordination plan](../contracts/phase25-invitations-audit.md).

## Review and verification

Use the [requirements matrix](TRACEABILITY.md) with [the cloud rehearsal in PR #50](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/50). The diagram and matrix do not require a database change or a deployment.
