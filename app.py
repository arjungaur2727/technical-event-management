# ...existing code...
# ...existing code...
from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from pathlib import Path

app = Flask(__name__, template_folder="template")
app.secret_key = "change_this_in_real_project"

DB_PATH = Path(__file__).parent / "event_mgmt.db"


def get_db_connection():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin', 'vendor', 'user'))
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            vendor_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            FOREIGN KEY (vendor_id) REFERENCES users(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS cart_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            total_amount REAL NOT NULL,
            payment_method TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Placed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            price_at_purchase REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS item_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cur.execute("SELECT * FROM users WHERE role='admin'")
    admin = cur.fetchone()
    if not admin:
        cur.execute(
            "INSERT OR IGNORE INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
            ("Event Admin", "admin@collegefest.com", "admin123", "admin"),
        )

    conn.commit()
    conn.close()


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return user


@app.route("/")
def index():
    user = current_user()
    if user:
        if user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        elif user["role"] == "vendor":
            return redirect(url_for("vendor_dashboard"))
        else:
            return redirect(url_for("user_portal"))
    return render_template("index.html")


# ---------- AUTH ----------

@app.route("/signup/<role>", methods=["GET", "POST"])
def signup(role):
    role = role.lower()
    if role not in ("admin", "vendor", "user"):
        flash("Invalid role", "danger")
        return redirect(url_for("index"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "").strip()

        if not name or not email or not password:
            flash("All fields are required", "warning")
            return redirect(url_for("signup", role=role))

        conn = get_db_connection()
        existing = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            conn.close()
            flash("Email already registered", "danger")
            return redirect(url_for("signup", role=role))

        conn.execute(
            "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
            (name, email, password, role),
        )
        conn.commit()
        conn.close()
        flash("Signup successful. Please login.", "success")
        return redirect(url_for("login", role=role))

    return render_template("signup.html", role=role)


@app.route("/login/<role>", methods=["GET", "POST"])
def login(role):
    role = role.lower()
    if role not in ("admin", "vendor", "user"):
        flash("Invalid role", "danger")
        return redirect(url_for("index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "").strip()

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE email = ? AND password = ? AND role = ?",
            (email, password, role),
        ).fetchone()
        conn.close()

        if user:
            session.clear()
            session["user_id"] = user["id"]
            flash("Logged in successfully", "success")
            if role == "admin":
                return redirect(url_for("admin_dashboard"))
            elif role == "vendor":
                return redirect(url_for("vendor_dashboard"))
            else:
                return redirect(url_for("user_portal"))
        else:
            flash("Invalid credentials", "danger")

    return render_template("login.html", role=role)


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ---------- USER PORTAL ----------

@app.route("/user")
def user_portal():
    user = current_user()
    if not user or user["role"] != "user":
        flash("Please login as user", "warning")
        return redirect(url_for("login", role="user"))

    conn = get_db_connection()
    products = conn.execute(
        "SELECT p.*, u.name AS vendor_name "
        "FROM products p JOIN users u ON p.vendor_id = u.id "
        "WHERE p.status='active'"
    ).fetchall()
    conn.close()
    return render_template("user_portal.html", user=user, products=products)


@app.route("/cart/add/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    user = current_user()
    if not user or user["role"] != "user":
        flash("Please login as user", "warning")
        return redirect(url_for("login", role="user"))

    try:
        qty = int(request.form.get("quantity", 1))
    except ValueError:
        qty = 1

    conn = get_db_connection()
    existing = conn.execute(
        "SELECT * FROM cart_items WHERE user_id=? AND product_id=?",
        (user["id"], product_id),
    ).fetchone()

    if existing:
        conn.execute(
            "UPDATE cart_items SET quantity = quantity + ? WHERE id = ?",
            (qty, existing["id"]),
        )
    else:
        conn.execute(
            "INSERT INTO cart_items (user_id, product_id, quantity) VALUES (?, ?, ?)",
            (user["id"], product_id, qty),
        )
    conn.commit()
    conn.close()
    flash("Item added to cart", "success")
    return redirect(url_for("user_portal"))


@app.route("/cart")
def view_cart():
    user = current_user()
    if not user or user["role"] != "user":
        flash("Please login as user", "warning")
        return redirect(url_for("login", role="user"))

    conn = get_db_connection()
    items = conn.execute("""
        SELECT c.id, c.quantity, p.name, p.price,
               (c.quantity * p.price) AS total
        FROM cart_items c
        JOIN products p ON c.product_id = p.id
        WHERE c.user_id = ?
    """, (user["id"],)).fetchall()

    total_amount = sum(item["total"] for item in items)
    conn.close()
    return render_template("cart.html", user=user, items=items, total_amount=total_amount)


@app.route("/cart/remove/<int:item_id>")
def remove_from_cart(item_id):
    user = current_user()
    if not user or user["role"] != "user":
        flash("Please login as user", "warning")
        return redirect(url_for("login", role="user"))

    conn = get_db_connection()
    conn.execute("DELETE FROM cart_items WHERE id = ? AND user_id = ?", (item_id, user["id"]))
    conn.commit()
    conn.close()
    flash("Item removed from cart", "info")
    return redirect(url_for("view_cart"))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    user = current_user()
    if not user or user["role"] != "user":
        flash("Please login as user", "warning")
        return redirect(url_for("login", role="user"))

    conn = get_db_connection()
    items = conn.execute("""
        SELECT c.id, c.product_id, c.quantity,
               p.name, p.price, (c.quantity * p.price) AS total
        FROM cart_items c
        JOIN products p ON c.product_id = p.id
        WHERE c.user_id = ?
    """, (user["id"],)).fetchall()

    if request.method == "POST":
        payment_method = request.form.get("payment_method", "Cash")
        if not items:
            conn.close()
            flash("Cart is empty", "warning")
            return redirect(url_for("user_portal"))

        total_amount = sum(item["total"] for item in items)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO orders (user_id, total_amount, payment_method, status) VALUES (?, ?, ?, ?)",
            (user["id"], total_amount, payment_method, "Placed"),
        )
        order_id = cur.lastrowid

        for it in items:
            cur.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, price_at_purchase) VALUES (?, ?, ?, ?)",
                (order_id, it["product_id"], it["quantity"], it["price"]),
            )
            # reduce product quantity
            cur.execute(
                "UPDATE products SET quantity = quantity - ? WHERE id = ?",
                (it["quantity"], it["product_id"]),
            )

        # clear cart
        cur.execute("DELETE FROM cart_items WHERE user_id = ?", (user["id"],))
        conn.commit()
        conn.close()
        flash("Order placed successfully", "success")
        return redirect(url_for("order_status_user"))

    total_amount = sum(item["total"] for item in items)
    conn.close()
    return render_template("checkout.html", user=user, items=items, total_amount=total_amount)


@app.route("/orders")
def order_status_user():
    user = current_user()
    if not user or user["role"] != "user":
        flash("Please login as user", "warning")
        return redirect(url_for("login", role="user"))

    conn = get_db_connection()
    orders = conn.execute("""
        SELECT id, total_amount, payment_method, status, created_at
        FROM orders
        WHERE user_id=?
        ORDER BY created_at DESC
    """, (user["id"],)).fetchall()
    conn.close()
    return render_template("order_status_user.html", user=user, orders=orders)


@app.route("/request-item", methods=["GET", "POST"])
def request_item():
    user = current_user()
    if not user or user["role"] != "user":
        flash("Please login as user", "warning")
        return redirect(url_for("login", role="user"))

    conn = get_db_connection()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        if not title:
            flash("Title is required", "warning")
            conn.close()
            return redirect(url_for("request_item"))

        conn.execute(
            "INSERT INTO item_requests (user_id, title, description) VALUES (?, ?, ?)",
            (user["id"], title, description),
        )
        conn.commit()
        flash("Request submitted", "success")

    requests = conn.execute(
        "SELECT * FROM item_requests WHERE user_id=? ORDER BY created_at DESC",
        (user["id"],),
    ).fetchall()
    conn.close()
    return render_template("request_item.html", user=user, requests=requests)


# ---------- VENDOR PORTAL ----------

@app.route("/vendor")
def vendor_dashboard():
    user = current_user()
    if not user or user["role"] != "vendor":
        flash("Please login as vendor", "warning")
        return redirect(url_for("login", role="vendor"))

    conn = get_db_connection()
    products = conn.execute("SELECT * FROM products WHERE vendor_id=?", (user["id"],)).fetchall()
    conn.close()
    return render_template("vendor_dashboard.html", user=user, products=products)


@app.route("/vendor/products/add", methods=["GET", "POST"])
def add_product():
    user = current_user()
    if not user or user["role"] != "vendor":
        flash("Please login as vendor", "warning")
        return redirect(url_for("login", role="vendor"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        try:
            price = float(request.form.get("price", 0) or 0)
        except ValueError:
            price = 0.0
        try:
            quantity = int(request.form.get("quantity", 0) or 0)
        except ValueError:
            quantity = 0

        if not name or price <= 0 or quantity < 0:
            flash("Invalid product data", "warning")
            return redirect(url_for("add_product"))

        conn = get_db_connection()
        conn.execute(
            "INSERT INTO products (name, description, price, quantity, vendor_id, status) VALUES (?, ?, ?, ?, ?, ?)",
            (name, description, price, quantity, user["id"], "active"),
        )
        conn.commit()
        conn.close()
        flash("Product added", "success")
        return redirect(url_for("vendor_dashboard"))

    return render_template("add_product.html", user=user)


@app.route("/vendor/products/<int:product_id>/edit", methods=["GET", "POST"])
def edit_product(product_id):
    user = current_user()
    if not user or user["role"] != "vendor":
        flash("Please login as vendor", "warning")
        return redirect(url_for("login", role="vendor"))

    conn = get_db_connection()
    product = conn.execute("SELECT * FROM products WHERE id=? AND vendor_id=?", (product_id, user["id"],)).fetchone()

    if not product:
        conn.close()
        flash("Product not found", "danger")
        return redirect(url_for("vendor_dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        try:
            price = float(request.form.get("price", 0) or 0)
        except ValueError:
            price = product["price"]
        try:
            quantity = int(request.form.get("quantity", 0) or 0)
        except ValueError:
            quantity = product["quantity"]
        status = request.form.get("status", "active")

        conn.execute(
            "UPDATE products SET name=?, description=?, price=?, quantity=?, status=? WHERE id=? AND vendor_id=?",
            (name or product["name"], description, price, quantity, status, product_id, user["id"]),
        )
        conn.commit()
        conn.close()
        flash("Product updated", "success")
        return redirect(url_for("vendor_dashboard"))

    conn.close()
    return render_template("edit_product.html", user=user, product=product)


@app.route("/vendor/orders")
def vendor_orders():
    user = current_user()
    if not user or user["role"] != "vendor":
        flash("Please login as vendor", "warning")
        return redirect(url_for("login", role="vendor"))

    conn = get_db_connection()
    orders = conn.execute("""
        SELECT o.id, o.status, o.total_amount, o.created_at, u.name as user_name
        FROM orders o
        JOIN users u ON o.user_id = u.id
        WHERE o.id IN (
            SELECT DISTINCT order_id
            FROM order_items oi
            JOIN products p ON oi.product_id = p.id
            WHERE p.vendor_id = ?
        )
        ORDER BY o.created_at DESC
    """, (user["id"],)).fetchall()
    conn.close()
    return render_template("vendors_order.html", user=user, orders=orders)


# ---------- ADMIN PORTAL ----------

@app.route("/admin")
def admin_dashboard():
    user = current_user()
    if not user or user["role"] != "admin":
        flash("Please login as admin", "warning")
        return redirect(url_for("login", role="admin"))

    conn = get_db_connection()
    stats = {}
    stats["total_users"] = conn.execute("SELECT COUNT(*) FROM users WHERE role='user'").fetchone()[0]
    stats["total_vendors"] = conn.execute("SELECT COUNT(*) FROM users WHERE role='vendor'").fetchone()[0]
    stats["total_products"] = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    stats["total_orders"] = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    conn.close()
    return render_template("admin_dashboard.html", user=user, stats=stats)


@app.route("/admin/users")
def maintain_users():
    user = current_user()
    if not user or user["role"] != "admin":
        flash("Please login as admin", "warning")
        return redirect(url_for("login", role="admin"))

    conn = get_db_connection()
    users = conn.execute("SELECT * FROM users WHERE role='user'").fetchall()
    conn.close()
    return render_template("maintain_users.html", user=user, users=users)


@app.route("/admin/vendors")
def maintain_vendors():
    user = current_user()
    if not user or user["role"] != "admin":
        flash("Please login as admin", "warning")
        return redirect(url_for("login", role="admin"))

    conn = get_db_connection()
    vendors = conn.execute("SELECT * FROM users WHERE role='vendor'").fetchall()
    conn.close()
    return render_template("maintain_vendors.html", user=user, vendors=vendors)


@app.route("/admin/requests", methods=["GET", "POST"])
def manage_requests():
    user = current_user()
    if not user or user["role"] != "admin":
        flash("Please login as admin", "warning")
        return redirect(url_for("login", role="admin"))

    conn = get_db_connection()
    if request.method == "POST":
        req_id = request.form.get("request_id")
        action = request.form.get("action")
        if req_id and action in ("Approve", "Reject"):
            new_status = "Approved" if action == "Approve" else "Rejected"
            conn.execute("UPDATE item_requests SET status=? WHERE id=?", (new_status, req_id))
            conn.commit()
            flash("Request updated", "success")

    requests = conn.execute("""
        SELECT ir.*, u.name AS user_name
        FROM item_requests ir
        JOIN users u ON ir.user_id = u.id
        ORDER BY ir.created_at DESC
    """).fetchall()
    conn.close()
    return render_template("manage_requests.html", user=user, requests=requests)


@app.route("/admin/orders", methods=["GET", "POST"])
def manage_orders():
    user = current_user()
    if not user or user["role"] != "admin":
        flash("Please login as admin", "warning")
        return redirect(url_for("login", role="admin"))

    conn = get_db_connection()
    if request.method == "POST":
        order_id = request.form.get("order_id")
        status = request.form.get("status")
        if order_id and status:
            conn.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
            conn.commit()
            flash("Order status updated", "success")

    orders = conn.execute("""
        SELECT o.*, u.name AS user_name
        FROM orders o
        JOIN users u ON o.user_id = u.id
        ORDER BY o.created_at DESC
    """).fetchall()
    conn.close()
    return render_template("manage_orders.html", user=user, orders=orders)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
# ...existing code...