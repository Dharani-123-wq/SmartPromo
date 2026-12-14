from app.core.database import engine
from sqlalchemy import text

with engine.begin() as connection:
    connection.execute(
        text("""
            ALTER TABLE quotes
            ADD COLUMN IF NOT EXISTS cart_snapshot
            JSON NOT NULL DEFAULT '[]'::json
        """)
    )

print("CART SNAPSHOT COLUMN ADDED SUCCESSFULLY!")
