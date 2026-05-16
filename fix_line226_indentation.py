from pathlib import Path
import re
import shutil
import sys

APP_PATH = Path("app.py")

if not APP_PATH.exists():
    print("ERROR: app.py tidak ditemukan. Jalankan script ini di folder yang sama dengan app.py")
    sys.exit(1)

text = APP_PATH.read_text(encoding="utf-8")
backup = APP_PATH.with_name("app.py.backup_before_line226_fix")
shutil.copy2(APP_PATH, backup)

# Hapus blok order_columns yang mungkin kepasang di posisi/indentasi salah.
patterns = [
    r"\n[ \t]*order_columns\s*=\s*get_table_columns\(db,\s*[\"']orders[\"']\)\s*\n[ \t]*if\s+[\"']user_id[\"']\s+not\s+in\s+order_columns:\s*\n[ \t]*db\.execute\([\"']ALTER TABLE orders ADD COLUMN user_id INTEGER[\"']\)\s*",
    r"\n[ \t]*order_columns\s*=\s*\[row\[[\"']name[\"']\]\s+for\s+row\s+in\s+db\.execute\([\"']PRAGMA table_info\(orders\)[\"']\)\.fetchall\(\)\]\s*\n[ \t]*if\s+[\"']user_id[\"']\s+not\s+in\s+order_columns:\s*\n[ \t]*db\.execute\([\"']ALTER TABLE orders ADD COLUMN user_id INTEGER[\"']\)\s*",
]

for pattern in patterns:
    text = re.sub(pattern, "\n", text, flags=re.MULTILINE)

fixed_block = (
    '    order_columns = [row["name"] for row in db.execute("PRAGMA table_info(orders)").fetchall()]\n'
    '    if "user_id" not in order_columns:\n'
    '        db.execute("ALTER TABLE orders ADD COLUMN user_id INTEGER")\n\n'
)

# Sisipkan ulang blok order_columns dengan indentasi benar tepat sebelum tabel order_items.
needle = '    db.execute("""\n        CREATE TABLE IF NOT EXISTS order_items'
if needle in text:
    text = text.replace(needle, fixed_block + needle, 1)
else:
    # fallback: cari CREATE TABLE order_items lalu sisipkan sebelum db.execute pembukanya
    match = re.search(r"\n[ \t]*db\.execute\(\"\"\"\s*\n[ \t]*CREATE TABLE IF NOT EXISTS order_items", text)
    if match:
        insert_at = match.start() + 1
        text = text[:insert_at] + fixed_block + text[insert_at:]
    else:
        print("ERROR: Tidak menemukan blok CREATE TABLE IF NOT EXISTS order_items di app.py")
        print(f"Backup tersimpan di: {backup}")
        sys.exit(1)

try:
    compile(text, str(APP_PATH), "exec")
except SyntaxError as exc:
    print("PERINGATAN: masih ada SyntaxError setelah perbaikan otomatis.")
    print(f"Detail: {exc}")
    print(f"Backup tersimpan di: {backup}")
    # tetap tulis file supaya blok line 226 sudah diperbaiki, tapi kasih tahu user.

APP_PATH.write_text(text, encoding="utf-8")
print("Selesai: indentasi order_columns line 226 sudah diperbaiki.")
print(f"Backup app.py lama: {backup}")
print("Sekarang jalankan: python app.py")
