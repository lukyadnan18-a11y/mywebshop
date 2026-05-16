from pathlib import Path
import re
import shutil

# Jalankan file ini dari folder utama project Flask kamu:
# python fix_dashboard_datetime.py

project_dir = Path.cwd()
dashboard_path = project_dir / "templates" / "admin_dashboard.html"

if not dashboard_path.exists():
    raise FileNotFoundError(
        "File templates/admin_dashboard.html tidak ditemukan. "
        "Pastikan file ini dijalankan dari folder project utama."
    )

backup_path = dashboard_path.with_name("admin_dashboard_backup_before_datetime.html")
if not backup_path.exists():
    shutil.copy2(dashboard_path, backup_path)

content = dashboard_path.read_text(encoding="utf-8")

if "Tanggal/Jam:" in content or "Waktu Pesan:" in content:
    print("Tanggal dan jam pesanan sudah ada di Dashboard Admin. Tidak ada perubahan.")
else:
    pattern = re.compile(
        r"<span>\s*#\{\{\s*order\.id\s*\}\}\s*-\s*\{\{\s*order\.customer_name\s*\}\}\s*</span>",
        re.DOTALL,
    )

    replacement = """<span>
            #{{ order.id }} - {{ order.customer_name }}<br>
            <small class=\"muted\">Tanggal/Jam: {{ order.created_at }}</small>
          </span>"""

    new_content, count = pattern.subn(replacement, content, count=1)

    if count == 0:
        # Fallback untuk format HTML yang sedikit berbeda.
        simple_old = "#{{ order.id }} - {{ order.customer_name }}"
        simple_new = "#{{ order.id }} - {{ order.customer_name }}<br><small class=\"muted\">Tanggal/Jam: {{ order.created_at }}</small>"
        if simple_old in content:
            new_content = content.replace(simple_old, simple_new, 1)
            count = 1

    if count == 0:
        raise RuntimeError(
            "Bagian Pesanan Terbaru tidak ditemukan otomatis. "
            "Buka templates/admin_dashboard.html lalu ganti isi loop latest_orders secara manual."
        )

    dashboard_path.write_text(new_content, encoding="utf-8")
    print("Berhasil: Tanggal dan jam pesanan sudah ditambahkan di bagian Pesanan Terbaru.")
    print(f"Backup dibuat di: {backup_path}")
