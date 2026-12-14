"""Create data/enterprise_ops.db with sample customers, products, inventory and orders."""

import sqlite3
from pathlib import Path

DB = Path(__file__).with_name("enterprise_ops.db")

CUSTOMERS = [
    (1, "Ava Thompson", "ava@example.com", "Seattle", "2024-02-11"),
    (2, "Noah Patel", "noah@example.com", "Portland", "2024-03-02"),
    (3, "Mia Chen", "mia@example.com", "Seattle", "2024-04-19"),
    (4, "Liam Garcia", "liam@example.com", "Tacoma", "2024-05-07"),
    (5, "Sofia Ali", "sofia@example.com", "Spokane", "2024-06-23"),
    (6, "Ethan Brooks", "ethan@example.com", "Bellevue", "2024-07-30"),
    (7, "Amara Okafor", "amara@example.com", "Seattle", "2024-08-14"),
    (8, "Lucas Kim", "lucas@example.com", "Everett", "2024-09-01"),
]
PRODUCTS = [
    (1, "Laptop Stand", "Accessories", 49.99),
    (2, "USB-C Dock", "Accessories", 129.00),
    (3, "27in Monitor", "Displays", 279.50),
    (4, "Mechanical Keyboard", "Peripherals", 89.95),
    (5, "Wireless Mouse", "Peripherals", 34.99),
    (6, "Noise-Cancel Headset", "Audio", 159.00),
    (7, "Webcam 1080p", "Video", 69.00),
    (8, "Desk Lamp", "Office", 39.50),
]
INVENTORY = [(1, 120, "WH-SEA"), (2, 35, "WH-SEA"), (3, 12, "WH-PDX"), (4, 60, "WH-SEA"),
             (5, 200, "WH-PDX"), (6, 8, "WH-SEA"), (7, 0, "WH-PDX"), (8, 75, "WH-SEA")]
ORDERS = [
    (1001, 1, 3, 2, "2024-10-01", "shipped"), (1002, 2, 1, 1, "2024-10-03", "delivered"),
    (1003, 3, 6, 1, "2024-10-04", "delivered"), (1004, 1, 5, 3, "2024-10-08", "shipped"),
    (1005, 4, 2, 1, "2024-10-09", "processing"), (1006, 5, 4, 2, "2024-10-12", "delivered"),
    (1007, 6, 7, 1, "2024-10-15", "cancelled"), (1008, 7, 3, 1, "2024-10-18", "shipped"),
    (1009, 8, 8, 4, "2024-10-21", "delivered"), (1010, 3, 2, 2, "2024-10-25", "processing"),
    (1011, 2, 6, 1, "2024-10-28", "shipped"), (1012, 7, 1, 2, "2024-11-02", "delivered"),
]


def build(path: Path = DB) -> Path:
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.executescript(
        """
        CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT, city TEXT, signup_date TEXT);
        CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT, unit_price REAL);
        CREATE TABLE inventory (product_id INTEGER PRIMARY KEY REFERENCES products(id), quantity INTEGER, warehouse TEXT);
        CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id),
                             product_id INTEGER REFERENCES products(id), quantity INTEGER, order_date TEXT, status TEXT);
        """
    )
    con.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", CUSTOMERS)
    con.executemany("INSERT INTO products VALUES (?,?,?,?)", PRODUCTS)
    con.executemany("INSERT INTO inventory VALUES (?,?,?)", INVENTORY)
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?)", ORDERS)
    con.commit()
    con.close()
    return path


if __name__ == "__main__":
    print(f"Wrote {build()}")
