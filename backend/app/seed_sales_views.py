import random
import sqlite3
from datetime import datetime, timedelta


DB_PATH = r"C:\Users\aabit\OneDrive\Documents\ai-marketing-agent\backend\app\store.db"
RANDOM_SEED = 42
RESET_EXISTING = False


DEMAND_BY_SUB_CATEGORY = {
    "T-Shirt": 1.25,
    "Shirt": 1.05,
    "Jeans": 1.15,
    "Hoodie": 0.95,
    "Jacket": 0.8,
    "Shorts": 0.9,
    "Suit": 0.65,
}

SEASON_BY_SUB_CATEGORY = {
    "T-Shirt": ["Summer", "All Season"],
    "Shirt": ["All Season", "Summer"],
    "Jeans": ["All Season", "Winter"],
    "Hoodie": ["Winter"],
    "Jacket": ["Winter"],
    "Shorts": ["Summer"],
    "Suit": ["Festive", "All Season"],
}


def seasonal_multiplier(product_season, sale_date):
    month = sale_date.month

    if product_season == "Summer" and month in [3, 4, 5, 6, 7]:
        return 1.35
    if product_season == "Winter" and month in [11, 12, 1, 2]:
        return 1.35
    if product_season == "Festive" and month in [9, 10, 11, 12]:
        return 1.3
    if product_season == "All Season":
        return 1.1

    return 0.85


def style_multiplier(style):
    return {
        "Streetwear": 1.2,
        "Casual": 1.15,
        "Minimal": 1.0,
        "Formal": 0.9,
        "Ethnic": 0.85,
        "Sporty": 1.05,
    }.get(style, 1.0)


def clear_existing(cursor):
    cursor.execute("DELETE FROM sales")
    cursor.execute("DELETE FROM product_views")


def main():
    random.seed(RANDOM_SEED)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    sales_count = cursor.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
    views_count = cursor.execute("SELECT COUNT(*) FROM product_views").fetchone()[0]

    if (sales_count or views_count) and not RESET_EXISTING:
        print("Sales/view data already exists. Set RESET_EXISTING = True to recreate it.")
        print(f"sales rows: {sales_count}")
        print(f"product_views rows: {views_count}")
        conn.close()
        return

    if RESET_EXISTING:
        clear_existing(cursor)

    products = cursor.execute(
        """
        SELECT id, sub_category, price, stock_quantity, style, season, is_new_product
        FROM products
        """
    ).fetchall()

    today = datetime.utcnow()
    sales_rows = []
    view_rows = []

    for product in products:
        product_id, sub_category, price, stock_quantity, style, season, is_new_product = product
        base_demand = DEMAND_BY_SUB_CATEGORY.get(sub_category, 1.0)
        product_factor = random.uniform(0.55, 1.55)
        novelty_factor = 1.15 if is_new_product else 1.0

        for week in range(26):
            sale_date = today - timedelta(days=week * 7 + random.randint(0, 6))
            demand_score = (
                base_demand
                * product_factor
                * novelty_factor
                * style_multiplier(style)
                * seasonal_multiplier(season, sale_date)
            )

            views = max(5, int(random.gauss(85 * demand_score, 25)))
            view_rows.append((product_id, sale_date.isoformat(), views))

            conversion_rate = random.uniform(0.025, 0.085) * demand_score
            quantity_sold = int(views * conversion_rate)

            if quantity_sold <= 0:
                continue

            quantity_sold = min(quantity_sold, max(1, int(stock_quantity * 0.35)))
            discount = random.choice([0, 0, 0.05, 0.1, 0.15])
            selling_price = round(float(price) * (1 - discount), 2)
            revenue = round(quantity_sold * selling_price, 2)

            sales_rows.append((product_id, sale_date.isoformat(), quantity_sold, selling_price, revenue))

    cursor.executemany(
        """
        INSERT INTO sales (product_id, sale_date, quantity_sold, selling_price, revenue)
        VALUES (?, ?, ?, ?, ?)
        """,
        sales_rows,
    )

    cursor.executemany(
        """
        INSERT INTO product_views (product_id, view_date, view_count)
        VALUES (?, ?, ?)
        """,
        view_rows,
    )

    conn.commit()
    conn.close()

    print(f"Inserted {len(sales_rows)} sales rows.")
    print(f"Inserted {len(view_rows)} product view rows.")


if __name__ == "__main__":
    main()
