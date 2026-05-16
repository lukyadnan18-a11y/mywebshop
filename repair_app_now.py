from pathlib import Path
from datetime import datetime
import re
import py_compile
import sqlite3

APP = Path('app.py')
DB = Path('database.db')

if not APP.exists():
    raise SystemExit('ERROR: app.py tidak ditemukan. Taruh file ini sejajar dengan app.py lalu jalankan lagi.')

text = APP.read_text(encoding='utf-8')
backup = Path(f'app.py.backup_repair_{datetime.now().strftime("%Y%m%d_%H%M%S")}')
backup.write_text(text, encoding='utf-8')
print(f'Backup app.py dibuat: {backup}')

# 1) Hapus semua blok order_columns/user_id yang kemungkinan nyasar indentasinya.
lines = text.splitlines(True)
out = []
i = 0
removed_blocks = 0

def indent_len(s: str) -> int:
    return len(s) - len(s.lstrip(' \t'))

while i < len(lines):
    line = lines[i]
    if 'order_columns' in line and 'table_info(orders)' in line:
        removed_blocks += 1
        i += 1
        # skip blok if "user_id" not in order_columns dan child db.execute-nya
        while i < len(lines):
            stripped = lines[i].strip()
            if stripped == '':
                i += 1
                continue
            if ('if "user_id" not in order_columns' in stripped or "if 'user_id' not in order_columns" in stripped):
                base = indent_len(lines[i])
                i += 1
                while i < len(lines):
                    stripped2 = lines[i].strip()
                    if stripped2 == '':
                        i += 1
                        continue
                    if indent_len(lines[i]) > base or 'ALTER TABLE orders ADD COLUMN user_id' in stripped2:
                        i += 1
                        continue
                    break
                continue
            if 'ALTER TABLE orders ADD COLUMN user_id' in stripped:
                i += 1
                continue
            break
        continue
    out.append(line)
    i += 1

text = ''.join(out)

# 2) Pasang ulang blok user_id orders di tempat benar: tepat sebelum CREATE TABLE order_items.
correct_order_block = '''\n    order_columns = [row["name"] for row in db.execute("PRAGMA table_info(orders)").fetchall()]\n    if "user_id" not in order_columns:\n        db.execute("ALTER TABLE orders ADD COLUMN user_id INTEGER")\n\n'''

if 'PRAGMA table_info(orders)' not in text:
    marker = '    db.execute("""\n        CREATE TABLE IF NOT EXISTS order_items'
    if marker in text:
        text = text.replace(marker, correct_order_block + marker, 1)
    else:
        # fallback regex marker
        text = re.sub(r'(\n\s*db\.execute\("""\n\s*CREATE TABLE IF NOT EXISTS order_items)', correct_order_block + r'\1', text, count=1)

# 3) Pastikan register mengisi username jika tabel lama punya username NOT NULL.
#    Ini memperbaiki error: NOT NULL constraint failed: users.username
if 'INSERT INTO users (name, phone, address, email, password_hash, created_at)' in text:
    pattern = re.compile(
        r'''(?P<indent>        )cursor\s*=\s*db\.execute\("""\s*\n\s*INSERT INTO users \(name, phone, address, email, password_hash, created_at\)\s*\n\s*VALUES \(\?, \?, \?, \?, \?, \?\)\s*\n\s*""",\s*\(\s*\n\s*name,\s*\n\s*phone,\s*\n\s*address,\s*\n\s*email,\s*\n\s*generate_password_hash\(password\),\s*\n\s*datetime\.now\(\)\.strftime\("%Y-%m-%d %H:%M:%S"\)\s*\n\s*\)\)''',
        re.DOTALL
    )
    replacement = '''        user_columns = [row["name"] for row in db.execute("PRAGMA table_info(users)").fetchall()]
        if "username" in user_columns:
            cursor = db.execute("""
                INSERT INTO users (username, name, phone, address, email, password_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                email,
                name,
                phone,
                address,
                email,
                generate_password_hash(password),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))
        else:
            cursor = db.execute("""
                INSERT INTO users (name, phone, address, email, password_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                name,
                phone,
                address,
                email,
                generate_password_hash(password),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))'''
    text2, n = pattern.subn(replacement, text, count=1)
    if n:
        text = text2
        print('Register user diperbaiki: username otomatis diisi dari email.')
    else:
        print('PERINGATAN: Pola INSERT users lama tidak ketemu. Jika masih error username, kirim app.py terbaru.')
else:
    print('Register user sepertinya sudah tidak memakai INSERT lama tanpa username.')

# 4) Pastikan init_db tidak memakai ALTER TABLE email TEXT UNIQUE yang salah SQLite.
text = text.replace('db.execute("ALTER TABLE users ADD COLUMN email TEXT UNIQUE")', 'db.execute("ALTER TABLE users ADD COLUMN email TEXT")')

APP.write_text(text, encoding='utf-8')

# 5) Perbaiki database users: tambah kolom-kolom penting kalau kurang.
if DB.exists():
    conn = sqlite3.connect(str(DB))
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            name TEXT,
            phone TEXT,
            address TEXT,
            email TEXT,
            password_hash TEXT,
            created_at TEXT
        )
    """)
    cols = [row[1] for row in cur.execute('PRAGMA table_info(users)').fetchall()]
    for col in ['name', 'phone', 'address', 'email', 'password_hash', 'created_at']:
        if col not in cols:
            cur.execute(f'ALTER TABLE users ADD COLUMN {col} TEXT')
            print(f'Kolom users.{col} ditambahkan.')
    cols = [row[1] for row in cur.execute('PRAGMA table_info(users)').fetchall()]
    if 'username' in cols and 'email' in cols:
        cur.execute("UPDATE users SET username = COALESCE(NULLIF(username, ''), email) WHERE username IS NULL OR username = ''")
    try:
        cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email)')
    except sqlite3.OperationalError:
        pass
    conn.commit()
    conn.close()
    print('Database users dicek dan diperbaiki.')
else:
    print('database.db belum ada, akan dibuat otomatis saat app.py jalan.')

# 6) Compile check.
try:
    py_compile.compile(str(APP), doraise=True)
except Exception as e:
    print('\nPERINGATAN: app.py masih belum valid setelah repair.')
    print(e)
    print(f'Backup lama ada di: {backup}')
    raise SystemExit(1)

print('\nOK: app.py sudah valid. Sekarang jalankan: python app.py')
