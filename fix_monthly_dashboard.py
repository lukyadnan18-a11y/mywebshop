from pathlib import Path
from datetime import datetime
import shutil
import re

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT

# Kalau script diletakkan langsung di folder project, pakai folder itu.
# Kalau script diletakkan di subfolder, user bisa copy script ini ke folder utama project.
app_path = PROJECT / "app.py"
template_path = PROJECT / "templates" / "admin_dashboard.html"

if not app_path.exists():
    raise SystemExit("ERROR: app.py tidak ditemukan. Taruh fix_monthly_dashboard.py di folder utama project yang sama dengan app.py, lalu jalankan lagi: python fix_monthly_dashboard.py")

if not template_path.exists():
    raise SystemExit("ERROR: templates/admin_dashboard.html tidak ditemukan. Pastikan folder templates ada di project kamu.")

ts = datetime.now().strftime("%Y%m%d%H%M%S")
shutil.copy2(app_path, app_path.with_suffix(f".backup_monthly_{ts}.py"))
shutil.copy2(template_path, template_path.with_suffix(f".backup_monthly_{ts}.html"))

app_text = app_path.read_text(encoding="utf-8")

monthly_block = '''\n    # Statistik otomatis untuk bulan berjalan.\n    # Ini tidak menghapus data lama; angka akan otomatis mulai dari 0 saat bulan berganti.\n    current_month_orders = db.execute("""\n        SELECT COUNT(*) AS total\n        FROM orders\n        WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now', 'localtime')\n    """).fetchone()["total"]\n\n    current_month_sales = db.execute("""\n        SELECT COALESCE(SUM(total), 0) AS total\n        FROM orders\n        WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now', 'localtime')\n    """).fetchone()["total"]\n\n    month_names_id = [\n        "Januari", "Februari", "Maret", "April", "Mei", "Juni",\n        "Juli", "Agustus", "September", "Oktober", "November", "Desember"\n    ]\n    current_month_label = f"{month_names_id[datetime.now().month - 1]} {datetime.now().year}"\n'''

if "current_month_orders" not in app_text:
    marker = "    latest_orders = db.execute(\"\"\""
    if marker not in app_text:
        raise SystemExit("ERROR: Tidak bisa menemukan posisi latest_orders di function admin_dashboard(). Kirim app.py terbaru agar bisa dipatch manual.")
    app_text = app_text.replace(marker, monthly_block + "\n" + marker, 1)

if "current_month_orders=current_month_orders" not in app_text:
    # Sisipkan parameter render_template setelah total_sales=total_sales,
    app_text = app_text.replace(
        "        total_sales=total_sales,\n",
        "        total_sales=total_sales,\n        current_month_orders=current_month_orders,\n        current_month_sales=current_month_sales,\n        current_month_label=current_month_label,\n",
        1,
    )

app_path.write_text(app_text, encoding="utf-8")

html = template_path.read_text(encoding="utf-8")

monthly_cards = '''\n\n    <div class="stat-card">\n      <span>Pesanan Bulan Ini</span>\n      <strong>{{ current_month_orders or 0 }}</strong>\n      <small>{{ current_month_label }}</small>\n    </div>\n\n    <div class="stat-card">\n      <span>Penjualan Bulan Ini</span>\n      <strong>{{ current_month_sales|rupiah }}</strong>\n      <small>{{ current_month_label }}</small>\n    </div>'''

if "Pesanan Bulan Ini" not in html:
    # Coba sisipkan setelah card Total Penjualan.
    pattern = re.compile(
        r'(\s*<div class="stat-card">\s*<span>Total Penjualan</span>\s*<strong>\{\{\s*total_sales\|rupiah\s*\}\}</strong>\s*</div>)',
        re.DOTALL,
    )
    if pattern.search(html):
        html = pattern.sub(r'\1' + monthly_cards, html, count=1)
    else:
        # Fallback: sisipkan sebelum penutup stats-grid pertama.
        fallback = "  </div>"
        idx = html.find(fallback, html.find('class="stats-grid"'))
        if idx == -1:
            raise SystemExit("ERROR: Tidak bisa menemukan area stats-grid di admin_dashboard.html. Kirim file admin_dashboard.html terbaru agar bisa dipatch manual.")
        html = html[:idx] + monthly_cards + "\n" + html[idx:]

# Tambahan CSS kecil inline agar label bulan rapi tanpa wajib edit style.css
if ".stat-card small" not in html:
    html = html.replace(
        "{% block content %}",
        "{% block content %}\n<style>\n  .stat-card small { display:block; margin-top:6px; color:#6b7280; font-weight:700; }\n</style>",
        1,
    )

template_path.write_text(html, encoding="utf-8")

print("Selesai: Dashboard Admin sekarang punya Pesanan Bulan Ini dan Penjualan Bulan Ini.")
print("Catatan: Angka otomatis reset saat bulan berganti karena query hanya mengambil data bulan berjalan.")
print("Backup app.py dan admin_dashboard.html lama sudah dibuat otomatis.")
print("Sekarang jalankan: python app.py")
