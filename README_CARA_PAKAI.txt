CARA PAKAI

1. Extract ZIP ini.
2. Copy semua isinya ke folder project kamu: F:\eror\lywbu_user_register_fixed
   - app.py ganti app.py lama
   - folder templates ganti/merge templates lama
   - folder static ganti/merge static lama
   - fix_database.py taruh sejajar dengan app.py
3. Buka terminal di folder project.
4. Jalankan sekali:
   python fix_database.py
5. Jalankan web:
   python app.py
6. Buka browser:
   http://127.0.0.1:5000/register

CATATAN:
- Error NOT NULL users.username sudah diperbaiki.
- Kalau tabel lama punya kolom username, app.py final otomatis mengisi username=email.
- Admin tetap di /admin/login.
