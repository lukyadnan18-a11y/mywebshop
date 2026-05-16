CARA PASANG FIX STATISTIK HARIAN DASHBOARD ADMIN

1. Copy file fix_daily_dashboard.py ke folder utama project kamu, sejajar dengan app.py.
   Contoh: F:\eror\lywbu_user_register_fixed\fix_daily_dashboard.py

2. Stop Flask dulu kalau sedang jalan: CTRL + C

3. Jalankan:
   python fix_daily_dashboard.py

4. Jalankan ulang web:
   python app.py

HASIL:
- Dashboard Admin punya Pesanan Hari Ini.
- Dashboard Admin punya Total Penghasilan Hari Ini.
- Angka otomatis reset tiap hari karena dihitung dari tanggal hari ini di kolom orders.created_at.
- Data lama tidak dihapus.
- Script otomatis membuat backup app.py dan templates/admin_dashboard.html.
