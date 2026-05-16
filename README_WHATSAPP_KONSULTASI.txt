FITUR WHATSAPP KONSULTASI RAKIT PC

Yang ditambahkan:
1. Section konsultasi rakit PC di halaman toko.
2. Tombol "Konsultasi via WhatsApp".
3. Tombol WhatsApp floating di pojok kanan bawah.

Cara pasang:
1. Copy file fix_whatsapp_consult.py ke folder project utama:
   F:\eror\lywbu_user_register_fixed

2. Buka fix_whatsapp_consult.py.

3. Ganti nomor WhatsApp pada baris:
   WHATSAPP_NUMBER = "6281234567890"

   Format nomor:
   - Pakai kode negara.
   - Tanpa tanda +.
   - Tanpa spasi.
   Contoh: 6281234567890

4. Jalankan:
   python fix_whatsapp_consult.py
   python app.py

Catatan:
- Script otomatis membuat backup index.html dan style.css.
- Kalau ingin mengganti nomor WhatsApp, ubah WHATSAPP_NUMBER lalu jalankan script lagi.
