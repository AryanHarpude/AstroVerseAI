from app.database.database import SessionLocal
from app.database.models import CelestialObject

db = SessionLocal()

try:
    deleted = db.query(CelestialObject).delete()
    db.commit()

    print(f"Deleted {deleted} celestial catalogue objects.")
    print("Other database tables were NOT changed.")

except Exception:
    db.rollback()
    raise

finally:
    db.close()