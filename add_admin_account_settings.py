from pathlib import Path
import shutil
import datetime
import py_compile

ROOT = Path.cwd()
APP_PATH = ROOT / "app.py"
TEMPLATES_DIR = ROOT / "templates"
DASHBOARD_PATH = TEMPLATES_DIR / "admin_dashboard.html"
BASE_PATH = TEMPLATES_DIR / "base.html"
ACCOUNT_TEMPLATE_PATH = TEMPLATES_DIR / "admin_account.html"

stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

if not APP_PATH.exists():
    raise SystemExit("ERROR: app.py tidak ditemukan. Jalankan script ini di folder project yang sama dengan app.py.")

TEMPLATES_DIR.mkdir(exist_ok=True)

# Backup utama
shutil.copy2(APP_PATH, ROOT / f"app.py.backup_admin_account_{stamp}")
if DASHBOARD_PATH.exists():
    shutil.copy2(DASHBOARD_PATH, ROOT / f"admin_dashboard.html.backup_admin_account_{stamp}")
if BASE_PATH.exists():
    shutil.copy2(BASE_PATH, ROOT / f"base.html.backup_admin_account_{stamp}")

app_text = APP_PATH.read_text(encoding="utf-8")

ADMIN_ACCOUNT_ROUTE = r'''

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
'''

if 'def admin_account()' not in app_text and '@app.route("/admin/account"' not in app_text:
    marker = 'if __name__ == "__main__":'
    if marker in app_text:
        app_text = app_text.replace(marker, ADMIN_ACCOUNT_ROUTE + "\n\n" + marker, 1)
    else:
        app_text += ADMIN_ACCOUNT_ROUTE

APP_PATH.write_text(app_text, encoding="utf-8")

# Buat template admin_account.html
ACCOUNT_TEMPLATE_PATH.write_text(r'''{% extends "base.html" %}
{% set title = "Ubah Login Admin - LYWBU Computer" %}

{% block content %}

<section class="container admin-section narrow">
  <div class="admin-heading">
    <div>
      <span class="badge">AKSES ADMIN</span>
      <h1>Ubah Login Admin</h1>
      <p>Admin bisa mengganti username dan kata sandi login dari halaman ini.</p>
    </div>
  </div>

  <form method="POST" class="form-card">
    <label>Username Admin</label>
    <input
      type="text"
      name="username"
      required
      value="{{ admin.username }}"
      placeholder="Contoh: admin"
    >

    <label>Password Baru <span class="muted">(opsional)</span></label>
    <input
      type="password"
      name="new_password"
      minlength="6"
      placeholder="Kosongkan kalau tidak ingin mengganti password"
    >

    <label>Konfirmasi Password Baru</label>
    <input
      type="password"
      name="confirm_password"
      minlength="6"
      placeholder="Ulangi password baru"
    >

    <div class="form-actions">
      <button class="btn primary" type="submit">Simpan Login Admin</button>
      <a class="btn light" href="{{ url_for('admin_dashboard') }}">Kembali ke Dashboard</a>
    </div>
  </form>
</section>

{% endblock %}
''', encoding="utf-8")

# Tambahkan tombol di dashboard admin
if DASHBOARD_PATH.exists():
    dash = DASHBOARD_PATH.read_text(encoding="utf-8")
    if "admin_account" not in dash:
        old_primary = '<a class="btn primary" href="{{ url_for(\'admin_product_add\') }}">+ Tambah Produk</a>'
        old_primary2 = '<a class="btn primary" href="{{ url_for("admin_product_add") }}">+ Tambah Produk</a>'
        add_link = '\n    <a class="btn light" href="{{ url_for(\'admin_account\') }}">Ubah Login Admin</a>'
        if old_primary in dash:
            dash = dash.replace(old_primary, old_primary + add_link, 1)
        elif old_primary2 in dash:
            dash = dash.replace(old_primary2, old_primary2 + add_link.replace("url_for('admin_account')", 'url_for("admin_account")'), 1)
        else:
            # Fallback: masukkan sebelum penutup admin-heading pertama
            marker = '</div>\n\n  <div class="stats-grid">'
            if marker in dash:
                dash = dash.replace(marker, '  <a class="btn light" href="{{ url_for(\'admin_account\') }}">Ubah Login Admin</a>\n  </div>\n\n  <div class="stats-grid">', 1)
            else:
                dash = dash.replace('{% block content %}', '{% block content %}\n<section class="container" style="margin-top:16px;"><a class="btn light" href="{{ url_for(\'admin_account\') }}">Ubah Login Admin</a></section>', 1)
        DASHBOARD_PATH.write_text(dash, encoding="utf-8")

# Tambahkan link di navbar admin kalau base.html ada
if BASE_PATH.exists():
    base = BASE_PATH.read_text(encoding="utf-8")
    if "admin_account" not in base:
        target1 = '<a href="{{ url_for(\'admin_dashboard\') }}">Dashboard</a>'
        target2 = '<a href="{{ url_for("admin_dashboard") }}">Dashboard</a>'
        if target1 in base:
            base = base.replace(target1, target1 + '\n          <a href="{{ url_for(\'admin_account\') }}">Login Admin</a>', 1)
        elif target2 in base:
            base = base.replace(target2, target2 + '\n          <a href="{{ url_for("admin_account") }}">Login Admin</a>', 1)
        BASE_PATH.write_text(base, encoding="utf-8")

# Validasi syntax app.py
try:
    py_compile.compile(str(APP_PATH), doraise=True)
except Exception as exc:
    print("PERINGATAN: app.py masih belum valid setelah patch.")
    print(exc)
    print(f"Backup app.py ada di: app.py.backup_admin_account_{stamp}")
    raise SystemExit(1)

print("OK: Fitur ubah username/password admin berhasil ditambahkan.")
print("Buka Dashboard Admin lalu klik tombol: Ubah Login Admin")
print("Atau akses langsung: http://127.0.0.1:5000/admin/account")
