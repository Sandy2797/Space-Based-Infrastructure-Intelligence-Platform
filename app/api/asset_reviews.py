"""Private Area 9 pilot. Only the pinned, unedited civilian export is trusted."""
import hashlib
import json
import os
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.asset_source import SourceDecision, SourceVersion
from app.models.user import UserDB
from app.services.asset_source import Candidate, _utc, stage, review
from security.authorization.rbac import Role
from security.dependencies import require_roles

router = APIRouter(prefix="/api/v1/asset-reviews", tags=["Asset reviews"])
CHOICES = {"Pending": "Keep for verification", "Held": "Hold", "Excluded": "Exclude"}
LABEL = {v: k for k, v in CHOICES.items()}
LABEL["Approve"] = "Approved"


def catalog():
    try:
        if os.getenv("NAC_STORAGE_READER"):
            from cloud.imagery import read_object
            expected = "af680974a28b2a8094a620e418232d00eb8df3e88e9e9114a54586349f8e1bc8"
            raw = read_object(f"area-9/review/{expected}/Area9-Review.json", expected)
        else:
            with Path(os.environ["AREA9_REVIEW_FILE"]).open("rb") as source:
                raw = source.read(10_000_001)
            expected = os.environ["AREA9_REVIEW_SHA256"].lower()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError()
        data = json.loads(raw)
        if (len(raw) > 10_000_000 or data["format"] != "area9-review-v1"
                or data["history"] != [] or not 1 <= len(data["sites"]) <= 500
                or len({s["id"] for s in data["sites"]}) != len(data["sites"])
                or any(s["initial"] not in ("Pending", "Held") for s in data["sites"])):
            raise ValueError()
        return data
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(503, "Verified review file unavailable.") from None


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    snapshot: str = Field(pattern=r"^[a-f0-9]{64}$")
    id: str = Field(pattern=r"^(node|way|relation)/[0-9]+$", max_length=128)
    status: Literal["Pending", "Held", "Excluded"]
    evidence: str = Field(min_length=1, max_length=1500)
    previous: int = Field(ge=0, strict=True)


def record(db, data, choice, actor):
    site = next((s for s in data["sites"] if s["id"] == choice.id), None)
    if not site or choice.snapshot != data["snapshot"]:
        raise ValueError()
    # stage locks the area until commit, including the first decision for a site.
    version = stage(db, Candidate(
        area_id=9, namespace="osm", feature_id=site["id"], snapshot=data["snapshot"],
        retrieved_at=data["asOf"], attribution=data["attribution"],
        original_name=site["names"][0], asset_type=site["kind"],
        original_crs="EPSG:4326", geometry=site["geometry"],
    ), actor_id=actor)
    last = db.scalar(select(SourceDecision.id).filter_by(version_id=version)
                     .order_by(SourceDecision.id.desc()).limit(1))
    if (last or 0) != choice.previous:
        raise ValueError()
    review(db, version, actor_id=actor, decision=CHOICES[choice.status], evidence=choice.evidence)


def result(db, data, response, *, choice=None, actor=None):
    response.headers["Cache-Control"] = "no-store"
    try:
        if choice is not None:
            record(db, data, choice, actor)
        ids = [s["id"] for s in data["sites"]]
        query = (select(SourceVersion.feature_id, SourceDecision)
                 .join(SourceDecision, SourceDecision.version_id == SourceVersion.id)
                 .where(SourceVersion.area_id == 9, SourceVersion.namespace == "osm",
                        SourceVersion.snapshot == data["snapshot"], SourceVersion.feature_id.in_(ids))
                 .order_by(SourceDecision.id))
        history = [dict(id=key, revision=row.id, reviewer=row.reviewer_id,
                        at=_utc(row.decided_at).isoformat(), evidence=row.evidence,
                        status=LABEL[row.decision]) for key, row in db.execute(query)]
        if choice is not None:
            db.commit()
        return dict(data, history=history)
    except PermissionError:
        db.rollback()
        raise HTTPException(403, "Active administrator required.") from None
    except ValueError:
        db.rollback()
        raise HTTPException(409, "Site or review changed. Reload and check the latest decision.") from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Review storage unavailable. Reload before retrying.") from None


@router.get("/area-9")
def read_reviews(response: Response, db: Session = Depends(get_db),
                 admin: UserDB = Depends(require_roles(Role.ADMIN))):
    return result(db, catalog(), response)


@router.post("/area-9/decisions", status_code=201)
def save_review(body: Choice, response: Response, db: Session = Depends(get_db),
                admin: UserDB = Depends(require_roles(Role.ADMIN))):
    return result(db, catalog(), response, choice=body, actor=admin.id)
