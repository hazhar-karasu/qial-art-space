
import sqlite3
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

def get_db():
    conn = sqlite3.connect("shop.db")
    conn.row_factory = sqlite3.Row
    return conn

conn = get_db()

conn.execute("""
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    price REAL NOT NULL,
    stock INTEGER NOT NULL
)
""")

count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]

if count == 0:
    conn.executemany(
        "INSERT INTO products (name, price, stock) VALUES (?, ?, ?)",
        [
            ("Milk", 520, 10),
            ("Bread", 250, 1),
            ("Cheese", 2100, 3)
        ]
    )

conn.commit()
conn.close()

class Product(BaseModel):
    name: str
    price: float
    stock: int

@app.get("/products")
def get_products(max_price: float = None):
    conn = get_db()

    if max_price is not None:
        products = conn.execute(
            "SELECT * FROM products WHERE price <= ?",
            (max_price,)
        ).fetchall()
    else:
        products = conn.execute(
            "SELECT * FROM products"
        ).fetchall()

    conn.close()
    return [dict(p) for p in products]

@app.get("/products/total")
def get_total():
    conn = get_db()

    result = conn.execute(
        "SELECT SUM(price * stock) AS total_value FROM products"
    ).fetchone()

    conn.close()

    return {
        "total_value": result["total_value"] or 0
    }

@app.get("/products/{product_id}")
def get_product(product_id: int):
    conn = get_db()

    product = conn.execute(
        "SELECT * FROM products WHERE id = ?",
        (product_id,)
    ).fetchone()

    conn.close()

    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    return dict(product)

@app.post("/products")
def add_product(product: Product):
    conn = get_db()

    cursor = conn.execute(
        "INSERT INTO products (name, price, stock) VALUES (?, ?, ?)",
        (product.name, product.price, product.stock)
    )

    conn.commit()

    new_product = conn.execute(
        "SELECT * FROM products WHERE id = ?",
        (cursor.lastrowid,)
    ).fetchone()

    conn.close()
    return dict(new_product)

@app.put("/products/{product_id}/sell")
def sell_product(product_id: int):
    conn = get_db()

    product = conn.execute(
        "SELECT * FROM products WHERE id = ?",
        (product_id,)
    ).fetchone()

    if product is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Product not found")

    if product["stock"] == 0:
        conn.close()
        raise HTTPException(status_code=400, detail="Out of stock")

    new_stock = product["stock"] - 1

    conn.execute(
        "UPDATE products SET stock = ? WHERE id = ?",
        (new_stock, product_id)
    )

    conn.commit()
    conn.close()

    return {
        "message": "Sold",
        "stock_left": new_stock
    }
