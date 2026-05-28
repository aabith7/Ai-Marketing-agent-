import csv
import random

PRODUCT_COUNT = 800
OUTPUT_FILE = "products.csv"

sub_categories = ["T-Shirt", "Shirt", "Jeans", "Hoodie", "Jacket", "Shorts", "Suit"]
colors = ["Black", "White", "Blue", "Grey", "Brown", "Green", "Red", "Beige", "Navy", "Maroon"]
sizes = ["XS", "S", "M", "L", "XL", "XXL", "30", "32", "34", "36"]
styles = ["Streetwear", "Casual", "Minimal", "Formal", "Ethnic", "Sporty"]
fits = ["Oversized", "Slim", "Regular", "Relaxed", "Straight"]
fabrics = ["Cotton", "Denim", "Fleece", "Linen", "Polyester", "Rayon"]
genders = ["Men", "Women", "Unisex"]
seasons = ["Summer", "Winter", "All Season", "Festive"]

price_map = {
    "T-Shirt": (399, 999),
    "Hoodie": (999, 2499),
    "Shirt": (699, 1799),
    "Jeans": (999, 2499),
    "Jacket": (1499, 3999),
    "Shorts": (399, 999),
    "Suit": (2999, 9999),
}

rows = []

for i in range(PRODUCT_COUNT):
    sub_category = random.choice(sub_categories)
    color = random.choice(colors)
    size = random.choice(sizes)
    style = random.choice(styles)
    fit = random.choice(fits)
    fabric = random.choice(fabrics)
    gender = random.choice(genders)
    season = random.choice(seasons)

    min_price, max_price = price_map[sub_category]
    price = random.randrange(min_price, max_price, 50)
    cost_price = round(price * random.uniform(0.45, 0.7), 2)
    stock_quantity = random.randint(0, 150)
    is_new_product = random.choice([True, False, False, False])

    name = f"{color} {fit} {sub_category}"

    rows.append({
        "name": name,
        "category": "Clothing",
        "sub_category": sub_category,
        "color": color,
        "size": size,
        "style": style,
        "fit": fit,
        "fabric": fabric,
        "gender": gender,
        "season": season,
        "price": price,
        "cost_price": cost_price,
        "stock_quantity": stock_quantity,
        "is_new_product": is_new_product
    })

with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print(f"{PRODUCT_COUNT} products created in {OUTPUT_FILE}")
