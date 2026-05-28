from database import SessionLocal, engine
from models import Base, Product

Base.metadata.create_all(bind=engine)

db = SessionLocal()

sample_products = [
    Product(
        name="Black Oversized T-Shirt",
        category="Clothing",
        sub_category="T-Shirt",
        color="Black",
        size="M",
        style="Streetwear",
        fit="Oversized",
        fabric="Cotton",
        gender="Men",
        season="Summer",
        price=799,
        cost_price=400,
        stock_quantity=50,
        is_new_product=False
    ),
    Product(
        name="White Oversized T-Shirt",
        category="Clothing",
        sub_category="T-Shirt",
        color="White",
        size="L",
        style="Streetwear",
        fit="Oversized",
        fabric="Cotton",
        gender="Men",
        season="Summer",
        price=849,
        cost_price=420,
        stock_quantity=35,
        is_new_product=True
    ),
    Product(
        name="Blue Slim Fit Jeans",
        category="Clothing",
        sub_category="Jeans",
        color="Blue",
        size="32",
        style="Casual",
        fit="Slim",
        fabric="Denim",
        gender="Men",
        season="All Season",
        price=1499,
        cost_price=850,
        stock_quantity=20,
        is_new_product=False
    ),
]

db.add_all(sample_products)
db.commit()
db.close()

print("Sample products inserted successfully.")