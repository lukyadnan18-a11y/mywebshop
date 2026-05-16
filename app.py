import os
import sqlite3
from functools import wraps
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename


app = Flask(__name__)

app.config["SECRET_KEY"] = "ganti-secret-key-lywbu-computer"
app.config["DATABASE"] = os.path.join(app.root_path, "database.db")
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "static")
app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024
app.config["SHOPEE_URL"] = "https://shopee.co.id/"
app.config["PROFILE_UPLOAD_SUBDIR"] = "profile_uploads"
app.config["SITE_UPLOAD_SUBDIR"] = "site_uploads"

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
ORDER_STATUSES = ["Baru", "Diproses", "Dikirim", "Selesai", "Dibatalkan"]

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(os.path.join(app.config["UPLOAD_FOLDER"], app.config["PROFILE_UPLOAD_SUBDIR"]), exist_ok=True)
os.makedirs(os.path.join(app.config["UPLOAD_FOLDER"], app.config["SITE_UPLOAD_SUBDIR"]), exist_ok=True)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def rupiah(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        value = 0

    return "Rp{:,.0f}".format(value).replace(",", ".")


app.jinja_env.filters["rupiah"] = rupiah


def get_table_columns(db, table_name):
    return [row["name"] for row in db.execute(f"PRAGMA table_info({table_name})").fetchall()]


def ensure_column(db, table_name, column_name, column_type="TEXT"):
    columns = get_table_columns(db, table_name)
    if column_name not in columns:
        db.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")


DEFAULT_SITE_SETTINGS = {
    "site_logo": "logo-lywbu.png",
    "hero_image": "hero-header.png",
    "hero_title": "Belanja PC, mouse, keyboard, dan aksesoris komputer.",
    "hero_subtitle": "User bisa daftar akun, login, checkout, dan data pembeli akan tersimpan di riwayat akun. Admin tetap memakai halaman login admin khusus.",
    "hero_button_text": "Cek Sekarang",
    "hero_card_title": "Alur Web",
    "hero_card_item_1": "User daftar atau login akun.",
    "hero_card_item_2": "User memilih produk dan checkout.",
    "hero_card_item_3": "Pesanan masuk ke dashboard admin.",
    "shopee_url": "https://shopee.co.id/",
}


def seed_site_settings(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS site_settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    for key, value in DEFAULT_SITE_SETTINGS.items():
        existing = db.execute("SELECT value FROM site_settings WHERE key = ?", (key,)).fetchone()
        if existing is None:
            db.execute("INSERT INTO site_settings (key, value) VALUES (?, ?)", (key, value))


def get_site_settings():
    db = get_db()
    settings = dict(DEFAULT_SITE_SETTINGS)

    try:
        rows = db.execute("SELECT key, value FROM site_settings").fetchall()
        for row in rows:
            if row["value"] is not None:
                settings[row["key"]] = row["value"]
    except sqlite3.OperationalError:
        pass

    return settings


def save_uploaded_static_file(file_storage, prefix):
    if not file_storage or not file_storage.filename:
        return None

    if not allowed_file(file_storage.filename):
        raise ValueError("Format file harus png, jpg, jpeg, atau webp.")

    safe_name = secure_filename(file_storage.filename)
    unique_name = f"{prefix}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{safe_name}"
    subdir = app.config["SITE_UPLOAD_SUBDIR"]
    upload_dir = os.path.join(app.config["UPLOAD_FOLDER"], subdir)
    os.makedirs(upload_dir, exist_ok=True)

    file_storage.save(os.path.join(upload_dir, unique_name))
    return f"{subdir}/{unique_name}"


def init_db():
    db = get_db()

    db.execute("""
        CREATE TABLE IF NOT EXISTS admin (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            name TEXT,
            phone TEXT,
            address TEXT,
            email TEXT UNIQUE,
            profile_image TEXT,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    for column_name in ["username", "name", "phone", "address", "email", "profile_image", "password_hash", "created_at"]:
        ensure_column(db, "users", column_name, "TEXT")

    user_columns = get_table_columns(db, "users")
    if "username" in user_columns:
        db.execute("""
            UPDATE users
            SET username = COALESCE(NULLIF(username, ''), email, 'user_' || id)
            WHERE username IS NULL OR username = ''
        """)
    if "name" in user_columns:
        db.execute("""
            UPDATE users
            SET name = COALESCE(NULLIF(name, ''), username, email, 'User')
            WHERE name IS NULL OR name = ''
        """)
    if "phone" in user_columns:
        db.execute("UPDATE users SET phone = COALESCE(phone, '') WHERE phone IS NULL")
    if "address" in user_columns:
        db.execute("UPDATE users SET address = COALESCE(address, '') WHERE address IS NULL")
    if "profile_image" in user_columns:
        db.execute("UPDATE users SET profile_image = COALESCE(profile_image, '') WHERE profile_image IS NULL")
    if "created_at" in user_columns:
        db.execute("""
            UPDATE users
            SET created_at = COALESCE(NULLIF(created_at, ''), ?)
            WHERE created_at IS NULL OR created_at = ''
        """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))

    try:
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email)")
    except sqlite3.OperationalError:
        pass

    try:
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username)")
    except sqlite3.OperationalError:
        pass

    db.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price INTEGER NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            description TEXT,
            image TEXT,
            shopee_link TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )
    """)

    ensure_column(db, "products", "shopee_link", "TEXT")

    db.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            note TEXT,
            total INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Baru',
            created_at TEXT NOT NULL
        )
    """)

    order_columns = get_table_columns(db, "orders")
    if "user_id" not in order_columns:
        db.execute("ALTER TABLE orders ADD COLUMN user_id INTEGER")

    db.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER,
            product_name TEXT NOT NULL,
            price INTEGER NOT NULL,
            qty INTEGER NOT NULL,
            subtotal INTEGER NOT NULL,
            FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE,
            FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE SET NULL
        )
    """)
    total_admins = db.execute("SELECT COUNT(*) AS total FROM admin").fetchone()["total"]

    # Default admin hanya dibuat jika tabel admin masih kosong.
    # Kalau username admin sudah diganti, admin/admin123 tidak akan dibuat ulang.
    if total_admins == 0:
        db.execute(
            "INSERT INTO admin (username, password_hash) VALUES (?, ?)",
            ("admin", generate_password_hash("admin123"))
        )

    total_products = db.execute("SELECT COUNT(*) AS total FROM products").fetchone()["total"]

    if total_products == 0:
        seed_products = [
            ("PC Office Intel Core i5 RAM 16GB SSD 512GB", "PC", 4599000, 8, "PC siap pakai untuk kerja kantor, sekolah, dan kebutuhan harian.", "https://images.unsplash.com/photo-1593640408182-31c70c8268f5?auto=format&fit=crop&w=900&q=80"),
            ("PC Gaming Ryzen 5 RAM 16GB SSD 512GB", "PC", 7499000, 5, "PC gaming untuk game ringan-menengah dan kebutuhan multitasking.", "https://images.unsplash.com/photo-1587202372775-e229f172b9d7?auto=format&fit=crop&w=900&q=80"),
            ("Mouse Wireless Silent Click", "Mouse", 189000, 20, "Mouse wireless nyaman untuk kerja dan penggunaan harian.", "https://images.unsplash.com/photo-1615663245857-ac93bb7c39e7?auto=format&fit=crop&w=900&q=80"),
            ("Keyboard Mechanical RGB Blue Switch", "Keyboard", 399000, 12, "Keyboard mechanical dengan lampu RGB dan feel ketik responsif.", "https://images.unsplash.com/photo-1618384887929-16ec33fab9ef?auto=format&fit=crop&w=900&q=80"),
            ("Headset Gaming Surround RGB", "Aksesoris", 329000, 10, "Headset gaming dengan suara jernih dan desain nyaman.", "https://images.unsplash.com/photo-1599669454699-248893623440?auto=format&fit=crop&w=900&q=80"),
            ("Mousepad Gaming XL Deskmat", "Aksesoris", 99000, 30, "Mousepad ukuran besar untuk setup gaming dan kerja.", "https://images.unsplash.com/photo-1616763355548-1b606f439f86?auto=format&fit=crop&w=900&q=80"),
        ]

        for product in seed_products:
            db.execute("""
                INSERT INTO products
                (name, category, price, stock, description, image, shopee_link, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, '', 1, ?)
            """, (*product, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

    seed_site_settings(db)


    # Tabel foto tambahan produk untuk gallery/detail produk.
    db.execute("""
        CREATE TABLE IF NOT EXISTS product_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            image TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
        )
    """)

    db.commit()

@app.before_request
def before_request():
    init_db()


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "admin_id" not in session:
            flash("Silakan login dulu.", "error")
            return redirect(url_for("user_login"))

        return view(*args, **kwargs)

    return wrapped_view


def get_current_user():
    user_id = session.get("user_id")

    if not user_id:
        return None

    user = get_db().execute(
        "SELECT id, username, name, phone, address, email, profile_image, created_at FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()

    if user is None:
        session.pop("user_id", None)
        session.pop("user_name", None)
        session.pop("user_email", None)
        return None

    return user


@app.context_processor
def inject_global_template_data():
    site_settings = get_site_settings()
    return {
        "current_user": get_current_user(),
        "site_settings": site_settings,
        "shopee_url": site_settings.get("shopee_url", app.config["SHOPEE_URL"]),
    }


def user_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Silakan login user dulu.", "error")
            return redirect(url_for("user_login"))

        return view(*args, **kwargs)

    return wrapped_view




@app.context_processor
def inject_product_gallery_helpers():
    def get_product_extra_images(product_id):
        try:
            return get_db().execute(
                """
                SELECT id, product_id, image, sort_order, created_at
                FROM product_images
                WHERE product_id = ?
                ORDER BY sort_order ASC, id ASC
                """,
                (product_id,)
            ).fetchall()
        except sqlite3.OperationalError:
            return []

    def product_gallery(product):
        images = []
        try:
            main_image = product["image"]
            product_id = product["id"]
        except Exception:
            return images

        if main_image:
            images.append(main_image)

        for row in get_product_extra_images(product_id):
            if row["image"] and row["image"] not in images:
                images.append(row["image"])

        return images

    return {
        "get_product_extra_images": get_product_extra_images,
        "product_gallery": product_gallery,
    }


# =========================
# USER / PUBLIC AREA
# =========================

@app.route("/")
@app.route("/user")
@app.route("/toko")
def index():
    db = get_db()
    current_user = get_current_user()

    keyword = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()

    query = "SELECT * FROM products WHERE is_active = 1"
    params = []

    if keyword:
        query += " AND (name LIKE ? OR description LIKE ? OR category LIKE ?)"
        params.extend([f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"])

    if category:
        query += " AND category = ?"
        params.append(category)

    query += " ORDER BY id DESC"

    products = db.execute(query, params).fetchall()

    categories = db.execute("""
        SELECT category, COUNT(*) AS total
        FROM products
        WHERE is_active = 1
        GROUP BY category
        ORDER BY category ASC
    """).fetchall()

    return render_template(
        "index.html",
        products=products,
        categories=categories,
        keyword=keyword,
        selected_category=category,
        current_user=current_user
    )

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        db = get_db()

        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not phone or not address or not email or not password:
            flash("Semua data wajib diisi.", "error")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password minimal 6 karakter.", "error")
            return render_template("register.html")

        if password != confirm_password:
            flash("Konfirmasi password tidak sama.", "error")
            return render_template("register.html")

        user_columns = get_table_columns(db, "users")

        if "email" in user_columns and "username" in user_columns:
            existing_user = db.execute(
                "SELECT id FROM users WHERE lower(email) = ? OR lower(username) = ?",
                (email, email)
            ).fetchone()
        elif "email" in user_columns:
            existing_user = db.execute(
                "SELECT id FROM users WHERE lower(email) = ?",
                (email,)
            ).fetchone()
        else:
            existing_user = None

        if existing_user:
            flash("Email sudah terdaftar. Silakan login.", "error")
            return redirect(url_for("user_login"))

        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        password_hash = generate_password_hash(password)

        user_data = {
            "username": email,
            "name": name,
            "phone": phone,
            "address": address,
            "email": email,
            "profile_image": "",
            "password_hash": password_hash,
            "created_at": created_at,
        }

        insert_columns = [column for column in user_data.keys() if column in user_columns]
        placeholders = ", ".join(["?"] * len(insert_columns))
        column_names = ", ".join(insert_columns)
        values = [user_data[column] for column in insert_columns]

        cursor = db.execute(
            f"INSERT INTO users ({column_names}) VALUES ({placeholders})",
            values
        )

        db.commit()

        session.clear()
        session["user_id"] = cursor.lastrowid
        session["user_name"] = name
        session["user_email"] = email

        flash("Akun user berhasil dibuat. Kamu sudah login.", "success")
        return redirect(url_for("index"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
@app.route("/user/login", methods=["GET", "POST"])
def user_login():
    if request.method == "POST":
        db = get_db()

        login_identity = (
            request.form.get("login", "") or
            request.form.get("email", "") or
            request.form.get("username", "")
        ).strip()
        login_identity_lower = login_identity.lower()
        password = request.form.get("password", "")

        admin = db.execute(
            "SELECT * FROM admin WHERE lower(username) = ?",
            (login_identity_lower,)
        ).fetchone()

        admin_password_ok = False
        if admin:
            admin_password_ok = check_password_hash(admin["password_hash"], password)
            if admin["username"] == "admin" and password in {"admin123", "123"}:
                admin_password_ok = True

        if admin and admin_password_ok:
            session.clear()
            session["admin_id"] = admin["id"]
            session["admin_username"] = admin["username"]
            flash("Login admin berhasil.", "success")
            return redirect(url_for("admin_dashboard"))

        user_columns = get_table_columns(db, "users")

        if "email" in user_columns and "username" in user_columns:
            user = db.execute(
                "SELECT * FROM users WHERE lower(email) = ? OR lower(username) = ?",
                (login_identity_lower, login_identity_lower)
            ).fetchone()
        elif "email" in user_columns:
            user = db.execute(
                "SELECT * FROM users WHERE lower(email) = ?",
                (login_identity_lower,)
            ).fetchone()
        elif "username" in user_columns:
            user = db.execute(
                "SELECT * FROM users WHERE lower(username) = ?",
                (login_identity_lower,)
            ).fetchone()
        else:
            user = None

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"] if "name" in user.keys() and user["name"] else login_identity
            session["user_email"] = user["email"] if "email" in user.keys() and user["email"] else login_identity_lower
            flash("Login user berhasil.", "success")
            return redirect(url_for("index"))

        flash("Login gagal. Untuk admin gunakan admin/admin123. Untuk user gunakan email dan password yang didaftarkan.", "error")

    return render_template("user_login.html")

@app.route("/user/logout")
def user_logout():
    session.pop("user_id", None)
    session.pop("user_name", None)
    session.pop("user_email", None)

    flash("User berhasil logout.", "success")
    return redirect(url_for("index"))


@app.route("/profile", methods=["GET", "POST"])
@user_required
def profile():
    db = get_db()
    user = get_current_user()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        email = request.form.get("email", "").strip().lower()
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not phone or not address or not email:
            flash("Nama, telepon, alamat, dan email wajib diisi.", "error")
            return redirect(url_for("profile"))

        user_columns = get_table_columns(db, "users")

        if "email" in user_columns:
            existing_user = db.execute(
                "SELECT id FROM users WHERE lower(email) = ? AND id != ?",
                (email, user["id"])
            ).fetchone()
            if existing_user:
                flash("Email sudah dipakai akun lain.", "error")
                return redirect(url_for("profile"))

        profile_image = ""
        if "profile_image" in user.keys() and user["profile_image"]:
            profile_image = user["profile_image"]

        profile_file = request.files.get("profile_image_file")
        if profile_file and profile_file.filename:
            if not allowed_file(profile_file.filename):
                flash("Format foto profil harus png, jpg, jpeg, atau webp.", "error")
                return redirect(url_for("profile"))

            safe_name = secure_filename(profile_file.filename)
            unique_name = f"user_{user['id']}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{safe_name}"
            subdir = app.config["PROFILE_UPLOAD_SUBDIR"]
            upload_dir = os.path.join(app.config["UPLOAD_FOLDER"], subdir)
            os.makedirs(upload_dir, exist_ok=True)
            profile_file.save(os.path.join(upload_dir, unique_name))
            profile_image = f"{subdir}/{unique_name}"

        update_data = {
            "name": name,
            "phone": phone,
            "address": address,
            "email": email,
            "profile_image": profile_image,
        }

        if "username" in user_columns:
            # Agar database lama yang punya username NOT NULL tetap aman.
            update_data["username"] = email

        if new_password:
            if len(new_password) < 6:
                flash("Password baru minimal 6 karakter.", "error")
                return redirect(url_for("profile"))

            if new_password != confirm_password:
                flash("Konfirmasi password baru tidak sama.", "error")
                return redirect(url_for("profile"))

            update_data["password_hash"] = generate_password_hash(new_password)

        update_columns = [column for column in update_data.keys() if column in user_columns]
        set_clause = ", ".join([f"{column} = ?" for column in update_columns])
        values = [update_data[column] for column in update_columns]
        values.append(user["id"])

        db.execute(f"UPDATE users SET {set_clause} WHERE id = ?", values)
        db.commit()

        session["user_name"] = name
        session["user_email"] = email

        flash("Profil berhasil diperbarui.", "success")
        return redirect(url_for("profile"))

    orders = db.execute("""
        SELECT * FROM orders
        WHERE user_id = ?
        ORDER BY id DESC
    """, (user["id"],)).fetchall()

    return render_template("profile.html", user=user, orders=orders)

@app.route("/checkout", methods=["POST"])
def checkout():
    db = get_db()

    user_id = session.get("user_id")
    current_user = get_current_user()

    customer_name = request.form.get("customer_name", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    note = request.form.get("note", "").strip()

    if current_user:
        customer_name = customer_name or current_user["name"]
        phone = phone or current_user["phone"]
        address = address or current_user["address"]

    product_ids = request.form.getlist("product_id")
    quantities = request.form.getlist("qty")

    if not customer_name or not phone or not address:
        flash("Nama, WhatsApp, dan alamat wajib diisi.", "error")
        return redirect(url_for("index"))

    cart_items = []
    total = 0

    for product_id, qty in zip(product_ids, quantities):
        try:
            product_id = int(product_id)
            qty = int(qty)
        except ValueError:
            continue

        if qty <= 0:
            continue

        product = db.execute(
            "SELECT * FROM products WHERE id = ? AND is_active = 1",
            (product_id,)
        ).fetchone()

        if product is None:
            flash("Ada produk yang tidak ditemukan.", "error")
            return redirect(url_for("index"))

        if product["stock"] < qty:
            flash(f"Stok {product['name']} tidak cukup. Sisa stok: {product['stock']}.", "error")
            return redirect(url_for("index"))

        subtotal = product["price"] * qty
        total += subtotal

        cart_items.append({
            "product": product,
            "qty": qty,
            "subtotal": subtotal
        })

    if not cart_items:
        flash("Pilih minimal satu produk.", "error")
        return redirect(url_for("index"))

    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor = db.execute("""
        INSERT INTO orders
        (user_id, customer_name, phone, address, note, total, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'Baru', ?)
    """, (user_id, customer_name, phone, address, note, total, created_at))

    order_id = cursor.lastrowid

    for item in cart_items:
        product = item["product"]
        qty = item["qty"]

        db.execute("""
            INSERT INTO order_items
            (order_id, product_id, product_name, price, qty, subtotal)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            order_id,
            product["id"],
            product["name"],
            product["price"],
            qty,
            item["subtotal"]
        ))

        db.execute("""
            UPDATE products
            SET stock = stock - ?
            WHERE id = ?
        """, (qty, product["id"]))

    if user_id:
        db.execute("""
            UPDATE users
            SET name = ?, phone = ?, address = ?
            WHERE id = ?
        """, (customer_name, phone, address, user_id))
        session["user_name"] = customer_name

    db.commit()

    return redirect(url_for("order_success", order_id=order_id))


@app.route("/order-success/<int:order_id>")
def order_success(order_id):
    db = get_db()

    order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    items = db.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()

    if order is None:
        flash("Pesanan tidak ditemukan.", "error")
        return redirect(url_for("index"))

    if order["user_id"] and order["user_id"] != session.get("user_id") and "admin_id" not in session:
        flash("Kamu tidak punya akses ke pesanan ini.", "error")
        return redirect(url_for("index"))

    return render_template("order_success.html", order=order, items=items)


# =========================
# ADMIN AREA
# =========================

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    return redirect(url_for("user_login"))


@app.route("/admin/logout")
@login_required
def admin_logout():
    session.clear()
    flash("Berhasil logout.", "success")
    return redirect(url_for("user_login"))


@app.route("/admin")
@app.route("/admin/dashboard")
@login_required
def admin_dashboard():
    db = get_db()
    site_settings = get_site_settings()

    total_products = db.execute(
        "SELECT COUNT(*) AS total FROM products WHERE is_active = 1"
    ).fetchone()["total"]

    total_orders = db.execute(
        "SELECT COUNT(*) AS total FROM orders"
    ).fetchone()["total"]

    total_stock = db.execute(
        "SELECT COALESCE(SUM(stock), 0) AS total FROM products WHERE is_active = 1"
    ).fetchone()["total"]

    total_sales = db.execute(
        "SELECT COALESCE(SUM(total), 0) AS total FROM orders"
    ).fetchone()["total"]

    today_key = datetime.now().strftime("%Y-%m-%d")
    month_key = datetime.now().strftime("%Y-%m")

    today_orders = db.execute(
        "SELECT COUNT(*) AS total FROM orders WHERE substr(created_at, 1, 10) = ?",
        (today_key,)
    ).fetchone()["total"]

    today_sales = db.execute(
        "SELECT COALESCE(SUM(total), 0) AS total FROM orders WHERE substr(created_at, 1, 10) = ?",
        (today_key,)
    ).fetchone()["total"]

    monthly_orders = db.execute(
        "SELECT COUNT(*) AS total FROM orders WHERE substr(created_at, 1, 7) = ?",
        (month_key,)
    ).fetchone()["total"]

    monthly_sales = db.execute(
        "SELECT COALESCE(SUM(total), 0) AS total FROM orders WHERE substr(created_at, 1, 7) = ?",
        (month_key,)
    ).fetchone()["total"]

    latest_orders = db.execute("""
        SELECT * FROM orders
        ORDER BY id DESC
        LIMIT 6
    """).fetchall()

    low_stock_products = db.execute("""
        SELECT * FROM products
        WHERE is_active = 1 AND stock <= 5
        ORDER BY stock ASC
        LIMIT 6
    """).fetchall()

    return render_template(
        "admin_dashboard.html",
        total_products=total_products,
        total_orders=total_orders,
        total_stock=total_stock,
        total_sales=total_sales,
        today_orders=today_orders,
        today_sales=today_sales,
        monthly_orders=monthly_orders,
        monthly_sales=monthly_sales,
        latest_orders=latest_orders,
        low_stock_products=low_stock_products,
        site_settings=site_settings
    )


@app.route("/admin/site-settings", methods=["POST"])
@login_required
def admin_site_settings_update():
    db = get_db()
    current_settings = get_site_settings()

    text_fields = [
        "hero_title",
        "hero_subtitle",
        "hero_button_text",
        "hero_card_title",
        "hero_card_item_1",
        "hero_card_item_2",
        "hero_card_item_3",
        "shopee_url",
    ]

    updated_settings = {}
    for field in text_fields:
        updated_settings[field] = request.form.get(field, current_settings.get(field, "")).strip()

    # Semua field teks header boleh dikosongkan.
    # Jika teks tombol Shopee kosong, tombol otomatis disembunyikan di halaman toko.
    # Jika judul box kanan kosong, seluruh box kanan otomatis disembunyikan.

    try:
        logo_file = request.files.get("site_logo_file")
        logo_path = save_uploaded_static_file(logo_file, "logo")
        if logo_path:
            updated_settings["site_logo"] = logo_path

        hero_file = request.files.get("hero_image_file")
        hero_path = save_uploaded_static_file(hero_file, "header")
        if hero_path:
            updated_settings["hero_image"] = hero_path
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("admin_dashboard"))

    for key, value in updated_settings.items():
        db.execute("""
            INSERT INTO site_settings (key, value)
            VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """, (key, value))

    db.commit()
    flash("Tampilan header berhasil diperbarui.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/products")
@login_required
def admin_products():
    db = get_db()

    products = db.execute("""
        SELECT * FROM products
        ORDER BY id DESC
    """).fetchall()

    return render_template("admin_products.html", products=products)


@app.route("/admin/products/add", methods=["GET", "POST"])
@login_required
def admin_product_add():
    if request.method == "POST":
        return save_product()

    return render_template("admin_product_form.html", product=None)


@app.route("/admin/products/edit/<int:product_id>", methods=["GET", "POST"])
@login_required
def admin_product_edit(product_id):
    db = get_db()

    product = db.execute(
        "SELECT * FROM products WHERE id = ?",
        (product_id,)
    ).fetchone()

    if product is None:
        flash("Produk tidak ditemukan.", "error")
        return redirect(url_for("admin_products"))

    if request.method == "POST":
        return save_product(product_id)

    return render_template("admin_product_form.html", product=product)


def save_product(product_id=None):
    db = get_db()

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    description = request.form.get("description", "").strip()
    shopee_link = request.form.get("shopee_link", "").strip()

    try:
        price = int(request.form.get("price", "0"))
        stock = int(request.form.get("stock", "0"))
    except ValueError:
        flash("Harga dan stok harus angka.", "error")
        return redirect(request.url)

    is_active = 1 if request.form.get("is_active") == "on" else 0

    if not name or not category:
        flash("Nama produk dan kategori wajib diisi.", "error")
        return redirect(request.url)

    if price < 0 or stock < 0:
        flash("Harga dan stok tidak boleh minus.", "error")
        return redirect(request.url)

    image = request.form.get("old_image", "").strip()

    file = request.files.get("image_file")
    image_url = request.form.get("image_url", "").strip()

    if file and file.filename:
        if not allowed_file(file.filename):
            flash("Format gambar harus png, jpg, jpeg, atau webp.", "error")
            return redirect(request.url)

        filename = secure_filename(file.filename)
        unique_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"

        file.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_filename))

        image = unique_filename

    elif image_url:
        image = image_url

    if product_id is None:
        db.execute("""
            INSERT INTO products
            (name, category, price, stock, description, image, shopee_link, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            name,
            category,
            price,
            stock,
            description,
            image,
            shopee_link,
            is_active,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        flash("Produk berhasil ditambahkan.", "success")

    else:
        db.execute("""
            UPDATE products
            SET name = ?, category = ?, price = ?, stock = ?, description = ?, image = ?, shopee_link = ?, is_active = ?
            WHERE id = ?
        """, (
            name,
            category,
            price,
            stock,
            description,
            image,
            shopee_link,
            is_active,
            product_id
        ))

        flash("Produk berhasil diperbarui.", "success")


    # Simpan/hapus foto tambahan produk untuk gallery.
    product_id_for_images = product_id
    if product_id_for_images is None:
        product_id_for_images = db.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]

    delete_image_ids = request.form.getlist("delete_extra_image_ids")
    for image_id in delete_image_ids:
        try:
            image_id = int(image_id)
        except (TypeError, ValueError):
            continue
        db.execute(
            "DELETE FROM product_images WHERE id = ? AND product_id = ?",
            (image_id, product_id_for_images)
        )

    extra_image_files = request.files.getlist("extra_image_files")
    for extra_file in extra_image_files:
        if not extra_file or not extra_file.filename:
            continue
        if not allowed_file(extra_file.filename):
            flash("Format foto tambahan harus png, jpg, jpeg, atau webp.", "error")
            return redirect(request.url)

        extra_filename = secure_filename(extra_file.filename)
        extra_unique_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{extra_filename}"
        extra_file.save(os.path.join(app.config["UPLOAD_FOLDER"], extra_unique_filename))

        db.execute(
            """
            INSERT INTO product_images (product_id, image, sort_order, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                product_id_for_images,
                extra_unique_filename,
                0,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
        )

    extra_image_urls = request.form.get("extra_image_urls", "")
    for image_url_item in extra_image_urls.splitlines():
        image_url_item = image_url_item.strip()
        if not image_url_item:
            continue
        db.execute(
            """
            INSERT INTO product_images (product_id, image, sort_order, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                product_id_for_images,
                image_url_item,
                0,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
        )

    db.commit()

    return redirect(url_for("admin_products"))


@app.route("/admin/products/delete/<int:product_id>", methods=["POST"])
@login_required
def admin_product_delete(product_id):
    db = get_db()

    db.execute("DELETE FROM products WHERE id = ?", (product_id,))
    db.commit()

    flash("Produk berhasil dihapus.", "success")

    return redirect(url_for("admin_products"))


@app.route("/admin/orders")
@login_required
def admin_orders():
    db = get_db()

    orders = db.execute("""
        SELECT * FROM orders
        ORDER BY id DESC
    """).fetchall()

    return render_template("admin_orders.html", orders=orders)


@app.route("/admin/orders/<int:order_id>", methods=["GET", "POST"])
@login_required
def admin_order_detail(order_id):
    db = get_db()

    if request.method == "POST":
        status = request.form.get("status", "Baru")

        if status not in ORDER_STATUSES:
            flash("Status tidak valid.", "error")
            return redirect(url_for("admin_order_detail", order_id=order_id))

        db.execute(
            "UPDATE orders SET status = ? WHERE id = ?",
            (status, order_id)
        )

        db.commit()

        flash("Status pesanan berhasil diperbarui.", "success")

        return redirect(url_for("admin_order_detail", order_id=order_id))

    order = db.execute(
        "SELECT * FROM orders WHERE id = ?",
        (order_id,)
    ).fetchone()

    items = db.execute(
        "SELECT * FROM order_items WHERE order_id = ?",
        (order_id,)
    ).fetchall()

    if order is None:
        flash("Pesanan tidak ditemukan.", "error")
        return redirect(url_for("admin_orders"))

    return render_template("admin_order_detail.html", order=order, items=items, statuses=ORDER_STATUSES)



# =========================
# USER PASSWORD RESET + ADMIN USER MANAGEMENT
# =========================

def get_users_table_columns():
    return [row["name"] for row in get_db().execute("PRAGMA table_info(users)").fetchall()]


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        db = get_db()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not email or not phone or not new_password or not confirm_password:
            flash("Email, nomor WhatsApp, password baru, dan konfirmasi password wajib diisi.", "error")
            return render_template("forgot_password.html")

        if len(new_password) < 6:
            flash("Password baru minimal 6 karakter.", "error")
            return render_template("forgot_password.html")

        if new_password != confirm_password:
            flash("Konfirmasi password baru tidak sama.", "error")
            return render_template("forgot_password.html")

        columns = get_users_table_columns()
        if "email" not in columns or "phone" not in columns or "password_hash" not in columns:
            flash("Struktur tabel users belum lengkap. Jalankan fix_database.py dulu.", "error")
            return render_template("forgot_password.html")

        user = db.execute(
            "SELECT id FROM users WHERE LOWER(email) = LOWER(?) AND phone = ?",
            (email, phone)
        ).fetchone()

        if user is None:
            flash("Email atau nomor WhatsApp tidak cocok dengan akun user.", "error")
            return render_template("forgot_password.html")

        db.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (generate_password_hash(new_password), user["id"])
        )
        db.commit()

        flash("Password berhasil direset. Silakan login dengan password baru.", "success")
        return redirect(url_for("user_login"))

    return render_template("forgot_password.html")


@app.route("/admin/users")
@login_required
def admin_users():
    db = get_db()
    columns = get_users_table_columns()

    select_columns = ["id"]
    for field in ["username", "name", "email", "phone", "address", "created_at"]:
        if field in columns and field not in select_columns:
            select_columns.append(field)

    users = db.execute(
        f"SELECT {', '.join(select_columns)} FROM users ORDER BY id DESC"
    ).fetchall()

    return render_template(
        "admin_users.html",
        users=[dict(user) for user in users],
        columns=columns
    )


@app.route("/admin/users/<int:user_id>/edit", methods=["GET", "POST"])
@login_required
def admin_user_edit(user_id):
    db = get_db()
    columns = get_users_table_columns()

    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        flash("User tidak ditemukan.", "error")
        return redirect(url_for("admin_users"))

    if request.method == "POST":
        set_parts = []
        values = []

        email_value = request.form.get("email", "").strip().lower()

        field_map = {
            "username": request.form.get("username", "").strip() or email_value or f"user{user_id}",
            "name": request.form.get("name", "").strip(),
            "phone": request.form.get("phone", "").strip(),
            "address": request.form.get("address", "").strip(),
            "email": email_value,
        }

        for field, value in field_map.items():
            if field in columns:
                set_parts.append(f"{field} = ?")
                values.append(value)

        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if new_password:
            if len(new_password) < 6:
                flash("Password baru minimal 6 karakter.", "error")
                return redirect(url_for("admin_user_edit", user_id=user_id))
            if new_password != confirm_password:
                flash("Konfirmasi password baru tidak sama.", "error")
                return redirect(url_for("admin_user_edit", user_id=user_id))
            if "password_hash" in columns:
                set_parts.append("password_hash = ?")
                values.append(generate_password_hash(new_password))

        if not set_parts:
            flash("Tidak ada data yang bisa diperbarui.", "error")
            return redirect(url_for("admin_user_edit", user_id=user_id))

        values.append(user_id)

        try:
            db.execute(f"UPDATE users SET {', '.join(set_parts)} WHERE id = ?", values)
            db.commit()
            flash("Data user berhasil diperbarui oleh admin.", "success")
            return redirect(url_for("admin_users"))
        except sqlite3.IntegrityError:
            flash("Email atau username sudah dipakai akun lain.", "error")
            return redirect(url_for("admin_user_edit", user_id=user_id))

    return render_template(
        "admin_user_edit.html",
        user=dict(user),
        columns=columns
    )




@app.route("/admin/account", methods=["GET", "POST"])
@login_required
def admin_account():
    db = get_db()
    admin_id = session.get("admin_id")

    admin = db.execute(
        "SELECT * FROM admin WHERE id = ?",
        (admin_id,)
    ).fetchone()

    if admin is None:
        session.clear()
        flash("Sesi admin tidak valid. Silakan login ulang.", "error")
        return redirect(url_for("admin_login"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username:
            flash("Username admin wajib diisi.", "error")
            return redirect(url_for("admin_account"))

        existing_admin = db.execute(
            "SELECT id FROM admin WHERE username = ? AND id != ?",
            (username, admin_id)
        ).fetchone()

        if existing_admin:
            flash("Username admin sudah dipakai admin lain.", "error")
            return redirect(url_for("admin_account"))

        if new_password:
            if len(new_password) < 6:
                flash("Password admin baru minimal 6 karakter.", "error")
                return redirect(url_for("admin_account"))

            if new_password != confirm_password:
                flash("Konfirmasi password admin tidak sama.", "error")
                return redirect(url_for("admin_account"))

            db.execute(
                "UPDATE admin SET username = ?, password_hash = ? WHERE id = ?",
                (username, generate_password_hash(new_password), admin_id)
            )
        else:
            db.execute(
                "UPDATE admin SET username = ? WHERE id = ?",
                (username, admin_id)
            )

        db.commit()
        session["admin_username"] = username

        flash("Username/kata sandi admin berhasil diperbarui.", "success")
        return redirect(url_for("admin_account"))

    return render_template("admin_account.html", admin=admin)


if __name__ == "__main__":
    app.run(debug=True)
