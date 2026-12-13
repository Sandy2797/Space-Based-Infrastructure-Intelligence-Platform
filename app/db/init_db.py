from app.models.infrastructure_asset import InfrastructureAssetDB
from app.db.database import Base, engine
from app.models.satellite_image import SatelliteImageDB
from app.models.detection import DetectionDB
from app.models.monitoring_area import MonitoringAreaDB
from app.models.case import CaseDB
from app.models.user import UserDB

def initialize_database():
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    initialize_database()
    print("Database tables created successfully.")