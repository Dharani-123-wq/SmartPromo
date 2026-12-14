from app.core.database import SessionLocal
from app.models import Product

db = SessionLocal()

try:
    product = db.query(Product).filter(Product.id == 1).first()

    if product:
        product.name = "Shirt"
        product.category = "shirts"
        product.price_minor = 20000
    else:
        product = Product(
            id=1,
            name="Shirt",
            category="shirts",
            price_minor=20000
        )
        db.add(product)

    db.commit()

    print("Product added successfully!")
    print("Product ID:", product.id)
    print("Product Name:", product.name)

except Exception as e:
    db.rollback()
    print("Error:", e)

finally:
    db.close()
