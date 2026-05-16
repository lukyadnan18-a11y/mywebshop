from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent
APP = ROOT / "app.py"
TEMPLATES = ROOT / "templates"
TEMPLATES.mkdir(exist_ok=True)

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

def backup(path: Path):
    if path.exists():
        backup_path = path.with_name(path.name + f".backup_before_password_reset_{stamp}")
        backup_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Backup dibuat: {backup_path.name}")

if not APP.exists():
    raise SystemExit("ERROR: app.py tidak ditemukan. Letakkan script ini sejajar dengan app.py lalu jalankan lagi.")

# --------------------------
# PATCH app.py
# --------------------------
text = APP.read_text(encoding="utf-8")
backup(APP)

routes_block = r'''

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
'''

if "def forgot_password():" not in text and "def admin_users():" not in text:
    marker = 'if __name__ == "__main__":'
    marker_alt = "if __name__ == '__main__':"
    if marker in text:
        text = text.replace(marker, routes_block + "\n\n" + marker, 1)
    elif marker_alt in text:
        text = text.replace(marker_alt, routes_block + "\n\n" + marker_alt, 1)
    else:
        text += routes_block
    APP.write_text(text, encoding="utf-8")
    print("Route lupa password dan kelola user admin ditambahkan ke app.py")
else:
    print("Route lupa password / kelola user admin sudah ada, skip patch app.py")

# --------------------------
# CREATE templates
# --------------------------
forgot_template = '''{% extends "base.html" %}
{% set title = "Lupa Kata Sandi - LYWBU Computer" %}

{% block content %}
<section class="auth-section">
  <form method="POST" class="auth-card wide">
    <span class="badge">RESET USER</span>
    <h1>Lupa Kata Sandi</h1>
    <p>Masukkan email dan nomor WhatsApp yang terdaftar untuk membuat password baru.</p>

    <label>Email Akun</label>
    <input type="email" name="email" required placeholder="email@example.com" value="{{ request.form.get('email', '') }}">

    <label>Nomor WhatsApp Terdaftar</label>
    <input type="text" name="phone" required placeholder="08xxxxxxxxxx" value="{{ request.form.get('phone', '') }}">

    <label>Password Baru</label>
    <input type="password" name="new_password" required minlength="6" placeholder="Minimal 6 karakter">

    <label>Konfirmasi Password Baru</label>
    <input type="password" name="confirm_password" required minlength="6" placeholder="Ulangi password baru">

    <button class="btn primary full" type="submit">Reset Password</button>

    <small>
      Sudah ingat password? <a class="text-link" href="{{ url_for('user_login') }}">Login di sini</a>.
    </small>
  </form>
</section>
{% endblock %}
'''

admin_users_template = '''{% extends "base.html" %}
{% set title = "Kelola User - LYWBU Computer" %}

{% block content %}
<section class="container admin-section">
  <div class="admin-heading">
    <div>
      <span class="badge">AKSES ADMIN</span>
      <h1>Kelola User</h1>
      <p>Admin bisa mengubah data login user dan reset kata sandi user.</p>
    </div>
    <a class="btn light" href="{{ url_for('admin_dashboard') }}">Kembali Dashboard</a>
  </div>

  <div class="table-card">
    <table>
      <thead>
        <tr>
          <th>ID</th>
          <th>Username</th>
          <th>Nama</th>
          <th>Email</th>
          <th>WhatsApp</th>
          <th>Tanggal Daftar</th>
          <th>Aksi</th>
        </tr>
      </thead>
      <tbody>
        {% for user in users %}
          <tr>
            <td>#{{ user.get('id', '-') }}</td>
            <td>{{ user.get('username', '-') }}</td>
            <td>{{ user.get('name', '-') }}</td>
            <td>{{ user.get('email', '-') }}</td>
            <td>{{ user.get('phone', '-') }}</td>
            <td>{{ user.get('created_at', '-') }}</td>
            <td>
              <a class="btn small dark" href="{{ url_for('admin_user_edit', user_id=user.get('id')) }}">Reset/Edit</a>
            </td>
          </tr>
        {% else %}
          <tr>
            <td colspan="7">Belum ada user.</td>
          </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</section>
{% endblock %}
'''

admin_user_edit_template = '''{% extends "base.html" %}
{% set title = "Edit User - LYWBU Computer" %}

{% block content %}
<section class="container admin-section narrow">
  <div class="admin-heading">
    <div>
      <span class="badge">AKSES ADMIN</span>
      <h1>Edit / Reset User</h1>
      <p>Ubah data login user atau reset password user.</p>
    </div>
  </div>

  <form method="POST" class="form-card">
    {% if 'username' in columns %}
      <label>Username</label>
      <input type="text" name="username" value="{{ user.get('username', '') }}" placeholder="Username user">
    {% endif %}

    {% if 'name' in columns %}
      <label>Nama Lengkap</label>
      <input type="text" name="name" value="{{ user.get('name', '') }}" placeholder="Nama user">
    {% endif %}

    {% if 'email' in columns %}
      <label>Email Login</label>
      <input type="email" name="email" value="{{ user.get('email', '') }}" placeholder="email@example.com">
    {% endif %}

    {% if 'phone' in columns %}
      <label>Nomor WhatsApp</label>
      <input type="text" name="phone" value="{{ user.get('phone', '') }}" placeholder="08xxxxxxxxxx">
    {% endif %}

    {% if 'address' in columns %}
      <label>Alamat</label>
      <textarea name="address" placeholder="Alamat user">{{ user.get('address', '') }}</textarea>
    {% endif %}

    <label>Password Baru User <span class="muted">(opsional)</span></label>
    <input type="password" name="new_password" minlength="6" placeholder="Isi hanya kalau ingin reset password">

    <label>Konfirmasi Password Baru</label>
    <input type="password" name="confirm_password" minlength="6" placeholder="Ulangi password baru">

    <div class="form-actions">
      <button class="btn primary" type="submit">Simpan / Reset</button>
      <a class="btn light" href="{{ url_for('admin_users') }}">Batal</a>
    </div>
  </form>
</section>
{% endblock %}
'''

files_to_write = {
    TEMPLATES / "forgot_password.html": forgot_template,
    TEMPLATES / "admin_users.html": admin_users_template,
    TEMPLATES / "admin_user_edit.html": admin_user_edit_template,
}

for path, content in files_to_write.items():
    backup(path)
    path.write_text(content, encoding="utf-8")
    print(f"Template dibuat/diperbarui: {path}")

# --------------------------
# PATCH user_login.html link
# --------------------------
user_login_path = TEMPLATES / "user_login.html"
if user_login_path.exists():
    user_login_text = user_login_path.read_text(encoding="utf-8")
    if "forgot_password" not in user_login_text:
        backup(user_login_path)
        forgot_link = '''\n    <p style="margin-top:12px;text-align:center;">\n      <a class="text-link" href="{{ url_for('forgot_password') }}">Lupa kata sandi?</a>\n    </p>\n'''
        user_login_text = user_login_text.replace("</form>", forgot_link + "</form>", 1)
        user_login_path.write_text(user_login_text, encoding="utf-8")
        print("Link lupa kata sandi ditambahkan ke user_login.html")
    else:
        print("Link lupa kata sandi sudah ada, skip user_login.html")
else:
    print("PERINGATAN: templates/user_login.html tidak ditemukan. Template forgot_password tetap dibuat.")

# --------------------------
# PATCH admin_dashboard.html button
# --------------------------
admin_dashboard_path = TEMPLATES / "admin_dashboard.html"
if admin_dashboard_path.exists():
    dash_text = admin_dashboard_path.read_text(encoding="utf-8")
    if "admin_users" not in dash_text:
        backup(admin_dashboard_path)
        button = '\n    <a class="btn dark" href="{{ url_for(\'admin_users\') }}">Kelola User</a>'
        # Try inserting after Tambah Produk button, otherwise before closing first admin-heading div.
        if "+ Tambah Produk</a>" in dash_text:
            dash_text = dash_text.replace("+ Tambah Produk</a>", "+ Tambah Produk</a>" + button, 1)
        elif "</div>\n</section>" in dash_text:
            dash_text = dash_text.replace("</div>\n</section>", button + "\n</div>\n</section>", 1)
        else:
            dash_text += "\n" + button + "\n"
        admin_dashboard_path.write_text(dash_text, encoding="utf-8")
        print("Tombol Kelola User ditambahkan ke admin_dashboard.html")
    else:
        print("Tombol Kelola User sudah ada, skip admin_dashboard.html")
else:
    print("PERINGATAN: templates/admin_dashboard.html tidak ditemukan. Route /admin/users tetap bisa dibuka manual.")

# --------------------------
# Syntax check
# --------------------------
import py_compile
try:
    py_compile.compile(str(APP), doraise=True)
    print("\nOK: Fitur lupa kata sandi dan kelola user admin berhasil dipasang.")
    print("Jalankan: python app.py")
    print("User reset password: /forgot-password")
    print("Admin kelola/reset user: /admin/users")
except py_compile.PyCompileError as exc:
    print("\nPERINGATAN: app.py masih belum valid setelah patch.")
    print(exc)
    print("Backup sudah dibuat. Kirim log error terbaru kalau masih muncul.")
