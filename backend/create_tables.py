from app.core.database import engine, Base
from app.models import (
    Product,
    RuleSetVersion,
    PromotionRule,
    Quote,
    QuoteLine,
    PromotionTrace,
    Redemption
)

Base.metadata.create_all(bind=engine)

print("DATABASE TABLES CREATED SUCCESSFULLY!")

for table in Base.metadata.sorted_tables:
    print(f"Created table: {table.name}")