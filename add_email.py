import sqlite3

conn = sqlite3.connect("database.db")  # pastikan berada di folder app.py
cursor = conn.cursor()

try:
    cursor.execute("ALTER TABLE users ADD COLUMN email TEXT UNIQUE")
    print("Kolom email berhasil ditambahkan.")
except sqlite3.OperationalError:
    print("Kolom email sudah ada, skip.")

conn.commit()
conn.close()