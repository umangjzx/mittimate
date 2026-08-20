import sys
sys.path.insert(0, '.')

# Simulate what env.py does
from app.core.config import settings
from app.core.database import Base

print("DATABASE_SYNC_URL:", settings.DATABASE_SYNC_URL)

from sqlalchemy import create_engine, text
engine = create_engine(settings.DATABASE_SYNC_URL)
with engine.connect() as c:
    try:
        c.execute(text("CREATE TABLE _test5 (id serial, g geometry(POINT,4326))"))
        print("SQLAlchemy via settings URL: OK")
        c.execute(text("DROP TABLE _test5"))
        c.commit()
    except Exception as e:
        print("FAILED:", e)
        c.rollback()
