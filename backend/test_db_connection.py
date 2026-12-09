from sqlalchemy import text
from app.core.database import engine

try:
    with engine.connect() as connection:

        result = connection.execute(
            text("SELECT version(), current_database()")
        )

        row = result.fetchone()

        print("DATABASE CONNECTION SUCCESSFUL")
        print("PostgreSQL Version:", row[0])
        print("Database Name:", row[1])

except Exception as e:
    print("DATABASE CONNECTION FAILED")
    print(type(e).__name__, str(e))
    raise

finally:
    engine.dispose()