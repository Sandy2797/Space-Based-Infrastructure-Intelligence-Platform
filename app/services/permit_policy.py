"""Server-side approval of immutable versions for scoped case summaries."""
import os
import re
from datetime import datetime, timezone

from sqlalchemy import select

from app.models.case import CaseDB
from app.models.permit import PermitCheckDB, PermitSourceVersionDB

CONCLUSIVE = ("matched", "mismatch", "no_record")


def approved_versions() -> frozenset[str]:
    """Exact IDs only. Empty, oversize or malformed configuration disables use."""
    raw = os.getenv("PERMIT_APPROVED_VERSION_IDS", "")
    if len(raw) > 4096:
        return frozenset()
    values = [item.strip() for item in raw.split(",")]
    if len(values) > 100 or not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,35}", v)
                                    for v in values):
        return frozenset()
    return frozenset(values)


def withheld_expression():
    """Use the same visibility rule for results, counts, filters and ordering."""
    required = CaseDB.permit_status.in_(CONCLUSIVE)
    versions = approved_versions()
    if not versions:
        return required
    source, check = PermitSourceVersionDB, PermitCheckDB
    now = datetime.now(timezone.utc)
    # Never filter out a newer attempt before deciding which one is current.
    latest = (
        select(check.attempt_no)
        .where(check.case_id == CaseDB.id)
        .order_by(check.attempt_no.desc()).limit(1)
        .correlate(CaseDB).scalar_subquery()
    )
    current = (
        select(check.case_id)
        .join(source, source.id == check.source_version_id)
        .where(check.case_id == CaseDB.id, check.attempt_no == latest,
               check.status == CaseDB.permit_status, check.checked_at.is_not(None),
               source.id.in_(sorted(versions)), source.is_complete.is_(True),
               source.refreshed_at <= check.checked_at, check.checked_at <= now,
               source.fresh_until > now)
        .correlate(CaseDB).exists()
    )
    return required & ~current


def withheld_recommendation(snapshot):
    return {"status": "needs_more_information", "engine_version": snapshot["engine_version"],
            "missing": ["current_permit_verification"]}


def historical_details(details):
    # Old recommendation JSON has no independently verifiable source linkage.
    result = dict(details)
    for key in ("recommendation", "previous_recommendation"):
        snapshot = result.get(key)
        if isinstance(snapshot, dict) and snapshot.get("permit_status") in CONCLUSIVE:
            result[key] = withheld_recommendation(snapshot)
    return result
