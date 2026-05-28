import sqlite3

DB_PATH = r"C:\Users\aabit\OneDrive\Documents\ai-marketing-agent\backend\app\store.db"

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Disable foreign key checks temporarily
cursor.execute("PRAGMA foreign_keys = OFF;")

# Get all table names
cursor.execute("""
    SELECT name FROM sqlite_master
    WHERE type='table';
""")

tables = cursor.fetchall()

# Delete all tables
for table in tables:

    table_name = table[0]

    # Skip SQLite internal tables
    if table_name.startswith("sqlite_"):
        continue

    print(f"Dropping table: {table_name}")

    cursor.execute(f"DROP TABLE IF EXISTS {table_name}")

conn.commit()

# Enable foreign keys again
cursor.execute("PRAGMA foreign_keys = ON;")

conn.close()

print("\nAll tables deleted successfully.")