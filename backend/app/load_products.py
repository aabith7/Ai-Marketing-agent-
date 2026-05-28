import csv

from database import SessionLocal
from models import Product

db = SessionLocal()

with open("products.csv", newline='', encoding="utf-8") as csvfile:

    reader = csv.DictReader(csvfile)

    for row in reader:

        product = Product(
            name=row["name"],
            category=row["category"],
            sub_category=row["sub_category"],
            color=row["color"],
            size=row["size"],
            style=row["style"],
            fit=row["fit"],
            fabric=row["fabric"],
            gender=row["gender"],
            season=row["season"],
            price=float(row["price"]),
            cost_price=float(row["cost_price"]),
            stock_quantity=int(row["stock_quantity"]),
            is_new_product=row["is_new_product"] == "True"
        )

        db.add(product)

db.commit()
db.close()

print("Products loaded successfully.")