from flask import Flask, render_template_string, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime
import os

app = Flask(__name__)
app.config["SECRET_KEY"] = "test-secret-key"
app.config["DATABASE"] = os.path.join(app.root_path, "test_user.db")


def get_db():
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    return conn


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
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            email TEXT,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    user_columns = [row["name"] for row in db.execute("PRAGMA table_info(users)").fetchall()]

    if "email" not in user_columns:
        db.execute("ALTER TABLE users ADD COLUMN email TEXT")

    try:
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email)")
    except sqlite3.OperationalError:
        pass


init_db()

# ------------------------------
# Templates
# ------------------------------
INDEX_HTML = """
<h1>Welcome to Mini Shop</h1>
{% if session.get('user_id') %}
  <p>Hello, {{ session.get('user_name') }}! <a href="{{ url_for('logout') }}">Logout</a></p>
{% else %}
  <a href="{{ url_for('register') }}">Daftar</a> | <a href="{{ url_for('login') }}">Login</a>
{% endif %}
"""

REGISTER_HTML = """
<h1>Daftar Akun</h1>
<form method="POST">
  Nama: <input type="text" name="name"><br>
  Email: <input type="email" name="email"><br>
  Password: <input type="password" name="password"><br>
  <button type="submit">Daftar</button>
</form>
"""

LOGIN_HTML = """
<h1>Login Akun</h1>
<form method="POST">
  Email: <input type="email" name="email"><br>
  Password: <input type="password" name="password"><br>
  <button type="submit">Login</button>
</form>
"""

# ------------------------------
# Routes
# ------------------------------

@app.route("/")
def index():
    return render_template_string(INDEX_HTML)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        db = get_db()
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not name or not email or not password:
            flash("Semua field wajib diisi", "error")
            return redirect(url_for("register"))

        existing = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            flash("Email sudah terdaftar", "error")
            return redirect(url_for("login"))

        cursor = db.execute(
            "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (name, email, generate_password_hash(password), datetime.now().isoformat())
        )
        db.commit()
        db.close()

        session["user_id"] = cursor.lastrowid
        session["user_name"] = name
        flash("Berhasil daftar, langsung login!", "success")
        return redirect(url_for("index"))

    return render_template_string(REGISTER_HTML)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        db = get_db()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        db.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            flash("Login berhasil!", "success")
            return redirect(url_for("index"))

        flash("Email atau password salah", "error")
        return redirect(url_for("login"))

    return render_template_string(LOGIN_HTML)


@app.route("/logout")
def logout():
    session.clear()
    flash("Logout berhasil", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)