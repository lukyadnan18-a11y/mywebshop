from pathlib import Path
from datetime import datetime
import py_compile
import re
import sys

APP = Path('app.py')

if not APP.exists():
    print('ERROR: app.py tidak ditemukan. Jalankan script ini di folder yang sama dengan app.py')
    sys.exit(1)

text = APP.read_text(encoding='utf-8')
lines = text.splitlines()

backup = APP.with_name(f"app.py.backup_indent_fix_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
backup.write_text(text, encoding='utf-8')
print(f'Backup dibuat: {backup.name}')

# 1) Hapus semua blok user_id/order_columns yang pernah kepasang salah.
new_lines = []
i = 0
removed = 0
while i < len(lines):
    line = lines[i]
    stripped = line.strip()

    is_order_columns = (
        stripped.startswith('order_columns =') and (
            'PRAGMA table_info(orders)' in stripped or 'get_table_columns(db, "orders")' in stripped or "get_table_columns(db, 'orders')" in stripped
        )
    )

    if is_order_columns:
        removed += 1
        i += 1
        # Hapus baris if user_id dan isi db.execute setelahnya jika ada.
        if i < len(lines) and lines[i].strip().startswith('if "user_id" not in order_columns'):
            i += 1
            if i < len(lines) and 'ALTER TABLE orders ADD COLUMN user_id' in lines[i]:
                i += 1
        continue

    # Hapus juga orphan if user_id yang tersisa.
    if stripped.startswith('if "user_id" not in order_columns'):
        removed += 1
        i += 1
        if i < len(lines) and 'ALTER TABLE orders ADD COLUMN user_id' in lines[i]:
            i += 1
        continue

    new_lines.append(line)
    i += 1

lines = new_lines

# 2) Cari blok CREATE TABLE orders di dalam init_db.
orders_start = None
for idx, line in enumerate(lines):
    if 'CREATE TABLE IF NOT EXISTS orders' in line:
        orders_start = idx
        break

if orders_start is None:
    print('ERROR: Tidak menemukan CREATE TABLE IF NOT EXISTS orders di app.py')
    sys.exit(1)

orders_end = None
for idx in range(orders_start, len(lines)):
    if lines[idx].strip() == '""")':
        orders_end = idx
        break

if orders_end is None:
    print('ERROR: Tidak menemukan penutup db.execute untuk tabel orders')
    sys.exit(1)

# 3) Sisipkan blok yang benar tepat setelah CREATE TABLE orders.
block = [
    '',
    '    order_columns = [row["name"] for row in db.execute("PRAGMA table_info(orders)").fetchall()]',
    '    if "user_id" not in order_columns:',
    '        db.execute("ALTER TABLE orders ADD COLUMN user_id INTEGER")',
]

lines = lines[:orders_end + 1] + block + lines[orders_end + 1:]

fixed = '\n'.join(lines) + '\n'
APP.write_text(fixed, encoding='utf-8')

# 4) Cek syntax Python.
try:
    py_compile.compile(str(APP), doraise=True)
    print('OK: Indentasi app.py sudah diperbaiki dan syntax Python valid.')
    print('Sekarang jalankan: python app.py')
except Exception as e:
    print('PERINGATAN: app.py masih belum valid setelah patch.')
    print(e)
    print('Backup file lama tetap ada. Kirim log error terbaru kalau masih muncul.')
    sys.exit(2)
