import sqlite3

DB_PATH = "store.db"


def print_table_schema(cursor, table_name):
    print(f"\nTable: {table_name}")
    print("-" * (7 + len(table_name)))

    columns = cursor.execute(f"PRAGMA table_info({table_name})").fetchall()
    print("Columns:")
    for column in columns:
        column_id, name, data_type, not_null, default_value, primary_key = column
        pk_text = " PRIMARY KEY" if primary_key else ""
        required_text = " NOT NULL" if not_null else ""
        default_text = f" DEFAULT {default_value}" if default_value is not None else ""
        print(f"  - {name}: {data_type}{pk_text}{required_text}{default_text}")

    foreign_keys = cursor.execute(f"PRAGMA foreign_key_list({table_name})").fetchall()
    if foreign_keys:
        print("Foreign Keys:")
        for foreign_key in foreign_keys:
            _, _, parent_table, from_column, to_column, *_ = foreign_key
            print(f"  - {from_column} -> {parent_table}.{to_column}")

    row_count = cursor.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
    print(f"Rows: {row_count}")


def main():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    tables = cursor.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name NOT LIKE 'sqlite_%'
        ORDER BY name
        """
    ).fetchall()

    if not tables:
        print("No tables found in the database.")
        conn.close()
        return

    print(f"Database: {DB_PATH}")
    print(f"Tables found: {len(tables)}")

    for (table_name,) in tables:
        print_table_schema(cursor, table_name)

    conn.close()


if __name__ == "__main__":
    main()
