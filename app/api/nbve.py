from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.detection import DetectionDB
from app.schemas.nbve import NbveInput, Recommendation
from app.services.nbve import evaluate

router = APIRouter(prefix="/api/v1", tags=["NBVE"])


@router.post("/nbve/evaluate", response_model=Recommendation)
def evaluate_inputs(data: NbveInput):
    """Stateless: score any set of inputs. Missing fields are allowed and reported."""
    return evaluate(data)


@router.get("/detections/{detection_id}/recommendation", response_model=Recommendation)
def detection_recommendation(detection_id: str, db: Session = Depends(get_db)):
    """Recommendation computed on the fly from what is stored for a detection today.

    Only confidence and origin are stored so far; every other input is reported as
    missing until asset, permit, evidence and forecast data exist in the backend.
    """
    record = db.get(DetectionDB, detection_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Detection not found")
    return evaluate(
        NbveInput(confidence=record.confidence, origin_category=record.origin_category)
    )
