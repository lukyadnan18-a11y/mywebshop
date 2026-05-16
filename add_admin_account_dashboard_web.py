import re
from pathlib import Path
from datetime import datetime

PROJECT = Path(__file__).resolve().parent
APP = PROJECT / "app.py"
TEMPLATES = PROJECT / "templates"
DASHBOARD = TEMPLATES / "admin_dashboard.html"
ACCOUNT_TEMPLATE = TEMPLATES / "admin_account.html"

def backup(path: Path):
    if path.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = path.with_name(path.name + f".backup_admin_web_{stamp}")
        backup_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Backup dibuat: {backup_path.name}")

def patch_default_admin_seed(app_text: str) -> str:
    pattern = re.compile(
        r'''admin\s*=\s*db\.execute\(\s*"SELECT \* FROM admin WHERE username = \?",\s*\("admin",\)\s*\)\.fetchone\(\)\s*
\s*if\s+admin\s+is\s+None:\s*
\s*db\.execute\(\s*
\s*"INSERT INTO admin \(username, password_hash\) VALUES \(\?, \?\)",\s*
\s*\("admin",\s*generate_password_hash\("admin123"\)\)\s*
\s*\)''',
        re.MULTILINE
    )

    replacement = '''total_admins = db.execute("SELECT COUNT(*) AS total FROM admin").fetchone()["total"]

    if total_admins == 0:
        db.execute(
            "INSERT INTO admin (username, password_hash) VALUES (?, ?)",
            ("admin", generate_password_hash("admin123"))
        )'''

    new_text, count = pattern.subn(replacement, app_text)
    if count:
        print("OK: init_db default admin sudah diperbaiki.")
        return new_text

    print("Info: pola default admin tidak ditemukan atau sudah pernah diperbaiki.")
    return app_text

def add_admin_account_route(app_text: str) -> str:
    if 'def admin_account(' in app_text and '@app.route("/admin/account"' in app_text:
        print("Info: route /admin/account sudah ada.")
        return app_text

    route = r'''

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
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username:
            flash("Username admin wajib diisi.", "error")
            return redirect(url_for("admin_account"))

        if not check_password_hash(admin["password_hash"], current_password):
            flash("Password lama admin salah.", "error")
            return redirect(url_for("admin_account"))

        other_admin = db.execute(
            "SELECT id FROM admin WHERE username = ? AND id != ?",
            (username, admin_id)
        ).fetchone()

        if other_admin:
            flash("Username admin sudah dipakai akun admin lain.", "error")
            return redirect(url_for("admin_account"))

        if new_password:
            if len(new_password) < 6:
                flash("Password baru minimal 6 karakter.", "error")
                return redirect(url_for("admin_account"))

            if new_password != confirm_password:
                flash("Konfirmasi password baru tidak sama.", "error")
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

        db.execute("DELETE FROM admin WHERE id != ?", (admin_id,))
        db.commit()

        session["admin_username"] = username
        flash("Login admin berhasil diperbarui. Akun admin lama sudah dinonaktifkan.", "success")
        return redirect(url_for("admin_account"))

    return render_template("admin_account.html", admin=admin)
'''

    marker = '@app.route("/admin/logout")'
    if marker in app_text:
        app_text = app_text.replace(marker, route + "\n\n" + marker, 1)
        print("OK: route /admin/account ditambahkan sebelum admin logout.")
        return app_text

    marker2 = 'if __name__ == "__main__":'
    if marker2 in app_text:
        app_text = app_text.replace(marker2, route + "\n\n" + marker2, 1)
        print("OK: route /admin/account ditambahkan sebelum app.run.")
        return app_text

    raise RuntimeError("Tidak menemukan lokasi aman untuk memasang route admin_account.")

def patch_dashboard():
    TEMPLATES.mkdir(exist_ok=True)

    html = '''{% extends "base.html" %}
{% set title = "Ubah Login Admin - LYWBU Computer" %}

{% block content %}

<section class="container admin-section narrow">
  <div class="admin-heading">
    <div>
      <span class="badge">AKSES ADMIN</span>
      <h1>Ubah Login Admin</h1>
      <p>Ganti username dan password admin langsung dari dashboard web.</p>
    </div>
  </div>

  <form method="POST" class="form-card">
    <label>Username Admin Baru</label>
    <input type="text" name="username" required value="{{ admin.username }}" placeholder="Username admin">

    <label>Password Lama Admin</label>
    <input type="password" name="current_password" required placeholder="Masukkan password lama untuk konfirmasi">

    <label>Password Baru <span class="muted">(opsional)</span></label>
    <input type="password" name="new_password" minlength="6" placeholder="Kosongkan kalau tidak ingin ganti password">

    <label>Konfirmasi Password Baru</label>
    <input type="password" name="confirm_password" minlength="6" placeholder="Ulangi password baru">

    <div class="form-actions">
      <button class="btn primary" type="submit">Simpan Login Admin</button>
      <a class="btn light" href="{{ url_for('admin_dashboard') }}">Kembali ke Dashboard</a>
    </div>

    <small class="muted">
      Setelah disimpan, akun admin lama seperti <strong>admin/admin123</strong> akan dihapus otomatis jika masih ada.
    </small>
  </form>
</section>

{% endblock %}
'''
    ACCOUNT_TEMPLATE.write_text(html, encoding="utf-8")
    print("OK: templates/admin_account.html dibuat/diperbarui.")

    if DASHBOARD.exists():
        backup(DASHBOARD)
        dash = DASHBOARD.read_text(encoding="utf-8")
        if "admin_account" not in dash:
            target = '<a class="btn primary" href="{{ url_for(\'admin_product_add\') }}">+ Tambah Produk</a>'
            replacement = '''<div class="form-actions">
      <a class="btn primary" href="{{ url_for('admin_product_add') }}">+ Tambah Produk</a>
      <a class="btn dark" href="{{ url_for('admin_products') }}">Kelola Produk</a>
      <a class="btn light" href="{{ url_for('admin_account') }}">Ubah Login Admin</a>
    </div>'''
            if target in dash:
                dash = dash.replace(target, replacement, 1)
            else:
                dash = dash.replace(
                    '</div>\n\n  <div class="stats-grid">',
                    '''</div>

  <div class="form-actions" style="margin-bottom: 18px;">
    <a class="btn light" href="{{ url_for('admin_account') }}">Ubah Login Admin</a>
  </div>

  <div class="stats-grid">''',
                    1
                )
            DASHBOARD.write_text(dash, encoding="utf-8")
            print("OK: tombol Ubah Login Admin ditambahkan ke dashboard.")
        else:
            print("Info: tombol admin_account sudah ada di dashboard.")
    else:
        print("PERINGATAN: templates/admin_dashboard.html tidak ditemukan. Route tetap bisa diakses di /admin/account.")

def main():
    if not APP.exists():
        raise FileNotFoundError("app.py tidak ditemukan. Taruh script ini sejajar dengan app.py.")

    backup(APP)
    app_text = APP.read_text(encoding="utf-8")
    app_text = patch_default_admin_seed(app_text)
    app_text = add_admin_account_route(app_text)
    APP.write_text(app_text, encoding="utf-8")

    patch_dashboard()

    try:
        compile(APP.read_text(encoding="utf-8"), str(APP), "exec")
        print("\nOK: app.py valid.")
        print("Sekarang jalankan: python app.py")
        print("Buka dashboard admin, lalu klik tombol Ubah Login Admin.")
        print("Atau buka langsung: http://127.0.0.1:5000/admin/account")
    except SyntaxError as e:
        print("\nPERINGATAN: app.py masih belum valid.")
        print(e)
        print("Backup sudah dibuat. Kirim error terbaru kalau masih muncul.")

if __name__ == "__main__":
    main()
