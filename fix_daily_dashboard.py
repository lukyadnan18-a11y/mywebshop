from pathlib import Path
from datetime import datetime
import shutil
import re

PROJECT = Path(__file__).resolve().parent
app_path = PROJECT / "app.py"
template_path = PROJECT / "templates" / "admin_dashboard.html"

if not app_path.exists():
    raise SystemExit("ERROR: app.py tidak ditemukan. Taruh fix_daily_dashboard.py di folder utama project yang sama dengan app.py, lalu jalankan: python fix_daily_dashboard.py")

if not template_path.exists():
    raise SystemExit("ERROR: templates/admin_dashboard.html tidak ditemukan. Pastikan folder templates ada di project kamu.")

ts = datetime.now().strftime("%Y%m%d%H%M%S")
shutil.copy2(app_path, app_path.with_suffix(f".backup_daily_{ts}.py"))
shutil.copy2(template_path, template_path.with_suffix(f".backup_daily_{ts}.html"))

app_text = app_path.read_text(encoding="utf-8")

# Pastikan datetime tersedia untuk label tanggal harian.
if "from datetime import datetime" not in app_text:
    app_text = app_text.replace("import sqlite3\n", "import sqlite3\nfrom datetime import datetime\n", 1)

# Blok statistik harian. Ini otomatis reset setiap hari karena query hanya mengambil tanggal hari ini.
daily_block = '''\n    # Statistik otomatis untuk hari berjalan.\n    # Ini tidak menghapus data lama; angka otomatis mulai dari 0 saat tanggal berganti.\n    current_day_orders = db.execute("""\n        SELECT COUNT(*) AS total\n        FROM orders\n        WHERE date(created_at) = date('now', 'localtime')\n    """).fetchone()["total"]\n\n    current_day_income = db.execute("""\n        SELECT COALESCE(SUM(total), 0) AS total\n        FROM orders\n        WHERE date(created_at) = date('now', 'localtime')\n    """).fetchone()["total"]\n\n    current_day_label = datetime.now().strftime("%d-%m-%Y")\n'''

if "current_day_income" not in app_text:
    # Sisipkan sebelum latest_orders agar masih berada di dalam admin_dashboard().
    marker = "    latest_orders = db.execute(\"\"\""
    if marker not in app_text:
        raise SystemExit("ERROR: Tidak bisa menemukan posisi latest_orders di function admin_dashboard(). Kirim app.py terbaru agar bisa dipatch manual.")
    app_text = app_text.replace(marker, daily_block + "\n" + marker, 1)

# Tambahkan variable ke render_template admin_dashboard.
if "current_day_income=current_day_income" not in app_text:
    insertion = (
        "        current_day_orders=current_day_orders,\n"
        "        current_day_income=current_day_income,\n"
        "        current_day_label=current_day_label,\n"
    )
    if "        current_month_orders=current_month_orders,\n" in app_text:
        app_text = app_text.replace("        current_month_orders=current_month_orders,\n", insertion + "        current_month_orders=current_month_orders,\n", 1)
    elif "        total_sales=total_sales,\n" in app_text:
        app_text = app_text.replace("        total_sales=total_sales,\n", "        total_sales=total_sales,\n" + insertion, 1)
    else:
        raise SystemExit("ERROR: Tidak bisa menemukan bagian render_template admin_dashboard untuk menambah variable harian.")

app_path.write_text(app_text, encoding="utf-8")

html = template_path.read_text(encoding="utf-8")

daily_cards = '''\n\n    <div class="stat-card">\n      <span>Pesanan Hari Ini</span>\n      <strong>{{ current_day_orders or 0 }}</strong>\n      <small>{{ current_day_label }}</small>\n    </div>\n\n    <div class="stat-card">\n      <span>Total Penghasilan Hari Ini</span>\n      <strong>{{ current_day_income|rupiah }}</strong>\n      <small>{{ current_day_label }}</small>\n    </div>'''

if "Total Penghasilan Hari Ini" not in html:
    # Prioritas: sisipkan setelah Penjualan Bulan Ini kalau statistik bulanan sudah ada.
    pattern_monthly = re.compile(
        r'(\s*<div class="stat-card">\s*<span>Penjualan Bulan Ini</span>\s*<strong>\{\{\s*current_month_sales\|rupiah\s*\}\}</strong>\s*<small>\{\{\s*current_month_label\s*\}\}</small>\s*</div>)',
        re.DOTALL,
    )
    if pattern_monthly.search(html):
        html = pattern_monthly.sub(r'\1' + daily_cards, html, count=1)
    else:
        # Kalau belum ada statistik bulanan, sisipkan setelah Total Penjualan.
        pattern_total_sales = re.compile(
            r'(\s*<div class="stat-card">\s*<span>Total Penjualan</span>\s*<strong>\{\{\s*total_sales\|rupiah\s*\}\}</strong>\s*</div>)',
            re.DOTALL,
        )
        if pattern_total_sales.search(html):
            html = pattern_total_sales.sub(r'\1' + daily_cards, html, count=1)
        else:
            # Fallback: sisipkan sebelum penutup stats-grid pertama.
            idx = html.find("  </div>", html.find('class="stats-grid"'))
            if idx == -1:
                raise SystemExit("ERROR: Tidak bisa menemukan area stats-grid di admin_dashboard.html. Kirim file admin_dashboard.html terbaru agar bisa dipatch manual.")
            html = html[:idx] + daily_cards + "\n" + html[idx:]

# CSS kecil untuk label tanggal.
if ".stat-card small" not in html:
    html = html.replace(
        "{% block content %}",
        "{% block content %}\n<style>\n  .stat-card small { display:block; margin-top:6px; color:#6b7280; font-weight:700; }\n</style>",
        1,
    )

template_path.write_text(html, encoding="utf-8")

print("Selesai: Dashboard Admin sekarang punya Pesanan Hari Ini dan Total Penghasilan Hari Ini.")
print("Catatan: Angka otomatis reset setiap hari karena query hanya mengambil data tanggal hari ini.")
print("Backup app.py dan admin_dashboard.html lama sudah dibuat otomatis.")
print("Sekarang jalankan: python app.py")
