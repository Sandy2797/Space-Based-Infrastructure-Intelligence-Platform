
from fastapi import APIRouter

from app.schemas.nbve import NbveInput, Recommendation
from app.services.nbve import evaluate

router = APIRouter(prefix="/api/v1", tags=["NBVE"])


@router.post("/nbve/evaluate", response_model=Recommendation)
def evaluate_inputs(data: NbveInput):
    """Stateless evaluation of supplied NBVE inputs."""
    return evaluate(data)