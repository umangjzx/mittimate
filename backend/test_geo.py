import psycopg2
conn = psycopg2.connect(host="127.0.0.1", port=5433, user="cropuser", password="croppass", dbname="crophealth")
conn.autocommit = False
cur = conn.cursor()
try:
    cur.execute("CREATE TABLE _test3 (id serial, g geometry(POINT,4326))")
    print("CREATE TABLE geometry in transaction: OK")
    cur.execute("DROP TABLE _test3")
    conn.commit()
except Exception as e:
    print("FAILED:", e)
    conn.rollback()

# Test via SQLAlchemy (same as alembic uses)
from sqlalchemy import create_engine, text
engine = create_engine("postgresql://cropuser:croppass@127.0.0.1:5433/crophealth")
with engine.connect() as c:
    try:
        c.execute(text("CREATE TABLE _test4 (id serial, g geometry(POINT,4326))"))
        print("SQLAlchemy CREATE TABLE geometry: OK")
        c.execute(text("DROP TABLE _test4"))
        c.commit()
    except Exception as e:
        print("SQLAlchemy FAILED:", e)
        c.rollback()
conn.close()
