
from app.core.database import engine
from sqlalchemy import text

try:
    with engine.begin() as connection:
        connection.execute(
            text("""
                ALTER TABLE quotes
                ADD COLUMN IF NOT EXISTS rule_snapshot
                JSON NOT NULL DEFAULT '[]'::json
            """)
        )

    print("RULE SNAPSHOT COLUMN ADDED SUCCESSFULLY!")

except Exception as error:
    print("DATABASE UPDATE FAILED:", error)
