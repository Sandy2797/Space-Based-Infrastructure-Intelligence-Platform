"""Create cases for detections stored before cases existed.

Run from the repository root: python -m scripts.backfill_cases
"""

from sqlalchemy import select

from app.db.database import SessionLocal
from app.models.case import CaseDB
from app.models.detection import DetectionDB
import app.models.monitoring_area  # noqa: F401  (register related tables)
from app.services.case_service import create_case


def main() -> None:
    with SessionLocal() as db:
        detections = db.scalars(
            select(DetectionDB).where(
                DetectionDB.id.not_in(select(CaseDB.detection_id))
            )
        ).all()
        for detection in detections:
            create_case(db, detection)
        db.commit()

    print(f"Created {len(detections)} case(s).")


if __name__ == "__main__":
    main()
