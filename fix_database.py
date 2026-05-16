import os
import sqlite3
from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")
conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS admin (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
)
""")

admin = cur.execute("SELECT id FROM admin WHERE username = ?", ("admin",)).fetchone()
if admin is None:
    cur.execute(
        "INSERT INTO admin (username, password_hash) VALUES (?, ?)",
        ("admin", generate_password_hash("admin123"))
    )
    print("Admin default dibuat: admin / admin123")
else:
    cur.execute(
        "UPDATE admin SET password_hash = ? WHERE username = ?",
        (generate_password_hash("admin123"), "admin")
    )
    print("Password admin direset: admin / admin123")

cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    name TEXT,
    phone TEXT,
    address TEXT,
    email TEXT UNIQUE,
    profile_image TEXT,
    password_hash TEXT,
    created_at TEXT
)
""")

columns = [row[1] for row in cur.execute("PRAGMA table_info(users)").fetchall()]
for column in ["username", "name", "phone", "address", "email", "profile_image", "password_hash", "created_at"]:
    if column not in columns:
        cur.execute(f"ALTER TABLE users ADD COLUMN {column} TEXT")
        print(f"Kolom {column} berhasil ditambahkan.")
    else:
        print(f"Kolom {column} sudah ada, skip.")

cur.execute("UPDATE users SET username = COALESCE(NULLIF(username, ''), email, 'user_' || id) WHERE username IS NULL OR username = ''")
cur.execute("UPDATE users SET name = COALESCE(NULLIF(name, ''), username, email, 'User') WHERE name IS NULL OR name = ''")
cur.execute("UPDATE users SET phone = COALESCE(phone, '') WHERE phone IS NULL")
cur.execute("UPDATE users SET address = COALESCE(address, '') WHERE address IS NULL")
cur.execute("UPDATE users SET profile_image = COALESCE(profile_image, '') WHERE profile_image IS NULL")
cur.execute("UPDATE users SET created_at = COALESCE(NULLIF(created_at, ''), datetime('now')) WHERE created_at IS NULL OR created_at = ''")

try:
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email)")
    print("Index unik email aman.")
except sqlite3.OperationalError as exc:
    print("Index email dilewati:", exc)

try:
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username)")
    print("Index unik username aman.")
except sqlite3.OperationalError as exc:
    print("Index username dilewati:", exc)



# Site/header settings
def upsert_setting(key, value):
    cur.execute("""
        INSERT INTO site_settings (key, value)
        VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
    """, (key, value))

cur.execute("""
CREATE TABLE IF NOT EXISTS site_settings (
    key TEXT PRIMARY KEY,
    value TEXT
)
""")

default_site_settings = {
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

for key, value in default_site_settings.items():
    existing = cur.execute("SELECT value FROM site_settings WHERE key = ?", (key,)).fetchone()
    if existing is None:
        cur.execute("INSERT INTO site_settings (key, value) VALUES (?, ?)", (key, value))
        print(f"Setting {key} dibuat.")
    else:
        print(f"Setting {key} sudah ada, skip.")


# Product Shopee link and order user_id compatibility
cur.execute("""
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
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
""")
product_columns = [row[1] for row in cur.execute("PRAGMA table_info(products)").fetchall()]
if "shopee_link" not in product_columns:
    cur.execute("ALTER TABLE products ADD COLUMN shopee_link TEXT")
    print("Kolom products.shopee_link berhasil ditambahkan.")
else:
    print("Kolom products.shopee_link sudah ada, skip.")

cur.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    address TEXT NOT NULL,
    note TEXT,
    total INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'Baru',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    user_id INTEGER
)
""")
order_columns = [row[1] for row in cur.execute("PRAGMA table_info(orders)").fetchall()]
if "user_id" not in order_columns:
    cur.execute("ALTER TABLE orders ADD COLUMN user_id INTEGER")
    print("Kolom orders.user_id berhasil ditambahkan.")
else:
    print("Kolom orders.user_id sudah ada, skip.")

conn.commit()
print("\nStruktur tabel users sekarang:")
for row in cur.execute("PRAGMA table_info(users)").fetchall():
    print(row)
print("\nSelesai. Jalankan: python app.py")
conn.close()
