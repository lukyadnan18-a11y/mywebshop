from pathlib import Path
from datetime import datetime
import re
import sqlite3
import getpass

try:
    from werkzeug.security import generate_password_hash
except Exception as exc:
    raise SystemExit("Werkzeug belum terinstall. Jalankan dulu: pip install werkzeug flask") from exc

ROOT = Path(__file__).resolve().parent
APP_PATH = ROOT / "app.py"
DB_PATH = ROOT / "database.db"

if not APP_PATH.exists():
    raise SystemExit("app.py tidak ditemukan. Letakkan script ini sejajar dengan app.py lalu jalankan lagi.")

if not DB_PATH.exists():
    print("PERINGATAN: database.db belum ada. Script tetap akan membuat/mengatur tabel admin saat dijalankan.")

# 1) Patch app.py supaya default admin/admin123 TIDAK dibuat lagi kalau sudah ada admin lain.
text = APP_PATH.read_text(encoding="utf-8")
backup_path = ROOT / f"app.py.backup_admin_single_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
backup_path.write_text(text, encoding="utf-8")

old_block_pattern = re.compile(
    r'''\n\s*admin\s*=\s*db\.execute\(\s*"SELECT \* FROM admin WHERE username = \?",\s*\("admin",\)\s*\)\.fetchone\(\)\s*\n\s*\n\s*if admin is None:\s*\n\s*db\.execute\(\s*\n\s*"INSERT INTO admin \(username, password_hash\) VALUES \(\?, \?\)",\s*\n\s*\("admin",\s*generate_password_hash\("admin123"\)\)\s*\n\s*\)''',
    re.MULTILINE,
)

new_block = '''
    total_admins = db.execute("SELECT COUNT(*) AS total FROM admin").fetchone()["total"]

    # Default admin hanya dibuat jika tabel admin masih kosong.
    # Kalau username admin sudah diganti, admin/admin123 tidak akan dibuat ulang.
    if total_admins == 0:
        db.execute(
            "INSERT INTO admin (username, password_hash) VALUES (?, ?)",
            ("admin", generate_password_hash("admin123"))
        )'''

text2, count = old_block_pattern.subn(new_block, text, count=1)

if count == 0:
    # Fallback lebih longgar: ganti bagian SELECT username admin sampai sebelum total_products.
    fallback_pattern = re.compile(
        r'''\n\s*admin\s*=\s*db\.execute\([\s\S]*?generate_password_hash\("admin123"\)\)\s*\n\s*\)\s*\n\s*\n(?=\s*total_products\s*=)''',
        re.MULTILINE,
    )
    text2, count = fallback_pattern.subn(new_block + "\n\n", text, count=1)

if count > 0:
    APP_PATH.write_text(text2, encoding="utf-8")
    print(f"app.py dipatch. Backup dibuat: {backup_path.name}")
else:
    print("PERINGATAN: blok default admin di app.py tidak ditemukan. Lanjut memperbaiki database admin saja.")
    print(f"Backup tetap dibuat: {backup_path.name}")

# 2) Minta admin login baru, lalu hapus semua admin lama dan sisakan 1 admin saja.
print("\nMasukkan login admin yang AKAN DIPAKAI mulai sekarang.")
new_username = input("Username admin baru: ").strip()
if not new_username:
    raise SystemExit("Username tidak boleh kosong.")

while True:
    new_password = getpass.getpass("Password admin baru: ")
    confirm_password = getpass.getpass("Ulangi password admin baru: ")
    if not new_password:
        print("Password tidak boleh kosong.")
        continue
    if new_password != confirm_password:
        print("Password tidak sama, ulangi lagi.")
        continue
    break

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
cur.execute("""
    CREATE TABLE IF NOT EXISTS admin (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL
    )
""")
cur.execute("DELETE FROM admin")
cur.execute(
    "INSERT INTO admin (username, password_hash) VALUES (?, ?)",
    (new_username, generate_password_hash(new_password)),
)
conn.commit()

admins = cur.execute("SELECT id, username FROM admin ORDER BY id").fetchall()
conn.close()

print("\nOK: semua admin lama sudah dihapus.")
print("Admin yang aktif sekarang:")
for row in admins:
    print(f"- id={row[0]}, username={row[1]}")

print("\nSekarang jalankan:")
print("python app.py")
print("\nCoba login admin dengan username/password baru. admin/admin123 harus sudah tidak bisa.")
