from pathlib import Path
from datetime import datetime
import re
import shutil
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent
APP = ROOT / "app.py"
TEMPLATES = ROOT / "templates"
STATIC = ROOT / "static"
ADMIN_FORM = TEMPLATES / "admin_product_form.html"
INDEX = TEMPLATES / "index.html"
STYLE = STATIC / "style.css"
DB = ROOT / "database.db"

STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUP = ROOT / f"backup_before_shopee_product_fix_{STAMP}"


def backup_file(path: Path):
    if path.exists():
        target = BACKUP / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        print(f"Backup: {path.relative_to(ROOT)} -> {target.relative_to(ROOT)}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str):
    path.write_text(text, encoding="utf-8")


def patch_database():
    if not DB.exists():
        print("database.db belum ada. Nanti akan dibuat saat app.py dijalankan.")
        return

    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    tables = [row[0] for row in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    if "products" not in tables:
        print("Tabel products belum ada. Nanti akan dibuat saat app.py dijalankan.")
        conn.close()
        return

    columns = [row[1] for row in cur.execute("PRAGMA table_info(products)").fetchall()]
    if "shopee_link" not in columns:
        cur.execute("ALTER TABLE products ADD COLUMN shopee_link TEXT")
        print("Kolom products.shopee_link berhasil ditambahkan.")
    else:
        print("Kolom products.shopee_link sudah ada, skip.")

    conn.commit()
    conn.close()


def patch_app():
    if not APP.exists():
        print("ERROR: app.py tidak ditemukan. Jalankan script ini di folder yang sama dengan app.py.")
        sys.exit(1)

    backup_file(APP)
    text = read(APP)
    original = text

    # 1) Pastikan kolom shopee_link otomatis dibuat untuk database lama dan database baru.
    if "PRAGMA table_info(products)" not in text and "shopee_link" not in text:
        pattern = re.compile(
            r'(db\.execute\("""\s*CREATE TABLE IF NOT EXISTS products \([\s\S]*?created_at TEXT NOT NULL\s*\)\s*"""\)\s*)',
            re.MULTILINE,
        )
        insert = r'''\1

    product_columns = [row["name"] for row in db.execute("PRAGMA table_info(products)").fetchall()]
    if "shopee_link" not in product_columns:
        db.execute("ALTER TABLE products ADD COLUMN shopee_link TEXT")
'''
        text, count = pattern.subn(insert, text, count=1)
        if count:
            print("app.py: migrasi products.shopee_link ditambahkan di init_db().")
        else:
            print("PERINGATAN: Blok CREATE TABLE products tidak ditemukan. Migrasi tetap dilakukan lewat database.db oleh script ini.")
    elif "shopee_link" not in text:
        # Ada PRAGMA products tapi belum ada shopee_link. Tambahkan setelah pengecekan kolom products yang sudah ada.
        marker = 'product_columns = [row["name"] for row in db.execute("PRAGMA table_info(products)").fetchall()]'
        if marker in text:
            snippet = marker + '''
    if "shopee_link" not in product_columns:
        db.execute("ALTER TABLE products ADD COLUMN shopee_link TEXT")'''
            text = text.replace(marker, snippet, 1)
            print("app.py: migrasi shopee_link ditambahkan ke blok product_columns.")

    # 2) Ambil input shopee_link di save_product().
    if 'request.form.get("shopee_link"' not in text and "request.form.get('shopee_link'" not in text:
        text = text.replace(
            '    description = request.form.get("description", "").strip()\n',
            '    description = request.form.get("description", "").strip()\n    shopee_link = request.form.get("shopee_link", "").strip()\n',
            1,
        )
        print("app.py: input shopee_link ditambahkan di save_product().")

    # 3) Tambah shopee_link di INSERT produk.
    text = text.replace(
        """            INSERT INTO products
            (name, category, price, stock, description, image, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        """            INSERT INTO products
            (name, category, price, stock, description, image, shopee_link, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        1,
    )

    text = text.replace(
        """            description,
            image,
            is_active,""",
        """            description,
            image,
            shopee_link,
            is_active,""",
        1,
    )

    # 4) Tambah shopee_link di UPDATE produk.
    text = text.replace(
        """            UPDATE products
            SET name = ?, category = ?, price = ?, stock = ?, description = ?, image = ?, is_active = ?
            WHERE id = ?""",
        """            UPDATE products
            SET name = ?, category = ?, price = ?, stock = ?, description = ?, image = ?, shopee_link = ?, is_active = ?
            WHERE id = ?""",
        1,
    )

    text = text.replace(
        """            description,
            image,
            is_active,
            product_id""",
        """            description,
            image,
            shopee_link,
            is_active,
            product_id""",
        1,
    )

    # 5) Route lama /admin/login tetap aman. Tidak diubah.
    if text != original:
        write(APP, text)
        print("app.py berhasil diedit.")
    else:
        print("app.py tidak berubah, kemungkinan sudah pernah diedit.")


def patch_admin_form():
    if not ADMIN_FORM.exists():
        print("PERINGATAN: templates/admin_product_form.html tidak ditemukan.")
        return

    backup_file(ADMIN_FORM)
    text = read(ADMIN_FORM)
    if 'name="shopee_link"' in text:
        print("admin_product_form.html: field shopee_link sudah ada, skip.")
        return

    field = '''

    <label>Link Shopee Produk</label>
    <input
      type="url"
      name="shopee_link"
      value="{{ product.shopee_link if product and product.shopee_link else '' }}"
      placeholder="https://shopee.co.id/..."
    >
'''

    # Tempat paling aman: sebelum checkbox produk aktif.
    marker = '    <label class="checkbox-label">'
    if marker in text:
        text = text.replace(marker, field + "\n" + marker, 1)
    else:
        text = text.replace("</form>", field + "\n  </form>", 1)

    write(ADMIN_FORM, text)
    print("admin_product_form.html: field Link Shopee Produk ditambahkan.")


def patch_index():
    if not INDEX.exists():
        print("PERINGATAN: templates/index.html tidak ditemukan.")
        return

    backup_file(INDEX)
    text = read(INDEX)
    if "Pesan lewat Shopee" in text and "Checkout lewat Website" in text:
        print("index.html: pilihan Shopee/Website sudah ada, skip.")
        return

    new_block = '''{% if product.stock > 0 %}
            <div class="product-actions">
              <button
                class="btn primary full add-cart-btn"
                type="button"
                data-id="{{ product.id }}"
                data-name="{{ product.name }}"
                data-price="{{ product.price }}"
                data-stock="{{ product.stock }}">
                Checkout lewat Website
              </button>

              {% if product.shopee_link %}
                <a
                  class="btn shopee full"
                  href="{{ product.shopee_link }}"
                  target="_blank"
                  rel="noopener noreferrer">
                  Pesan lewat Shopee
                </a>
              {% else %}
                <button class="btn disabled full" type="button" disabled>Shopee belum tersedia</button>
              {% endif %}
            </div>
          {% else %}
            <button class="btn disabled full" disabled>Stok Habis</button>
          {% endif %}'''

    # Ganti blok tombol produk yang lama.
    pattern = re.compile(
        r'{% if product\.stock > 0 %}[\s\S]*?Tambah ke Checkout[\s\S]*?{% else %}\s*<button class="btn disabled full" disabled>Stok Habis</button>\s*{% endif %}',
        re.MULTILINE,
    )
    text2, count = pattern.subn(new_block, text, count=1)

    if count == 0:
        # Fallback untuk teks tombol yang sudah pernah berubah.
        pattern2 = re.compile(
            r'{% if product\.stock > 0 %}[\s\S]*?class="btn primary full add-cart-btn"[\s\S]*?{% else %}\s*<button class="btn disabled full" disabled>Stok Habis</button>\s*{% endif %}',
            re.MULTILINE,
        )
        text2, count = pattern2.subn(new_block, text, count=1)

    if count == 0:
        print("PERINGATAN: Blok tombol produk di index.html tidak ditemukan. File tidak diubah.")
        return

    write(INDEX, text2)
    print("index.html: pilihan Checkout Website / Shopee ditambahkan.")


def patch_css():
    if not STYLE.exists():
        print("PERINGATAN: static/style.css tidak ditemukan.")
        return

    backup_file(STYLE)
    text = read(STYLE)
    if ".product-actions" in text and ".btn.shopee" in text:
        print("style.css: style product-actions/shopee sudah ada, skip.")
        return

    extra = '''

/* Pilihan checkout produk: Website atau Shopee */
.product-actions {
  display: grid;
  gap: 10px;
  margin-top: 12px;
}

.btn.shopee {
  background: #ee4d2d;
  color: #ffffff;
}

.btn.shopee:hover {
  filter: brightness(0.95);
}
'''
    write(STYLE, text.rstrip() + extra)
    print("style.css: style pilihan Shopee/Website ditambahkan.")


def main():
    print("=== FIX PILIHAN CHECKOUT WEBSITE / SHOPEE PER PRODUK ===")
    BACKUP.mkdir(exist_ok=True)
    patch_database()
    patch_app()
    patch_admin_form()
    patch_index()
    patch_css()
    print("\nSelesai.")
    print("Backup tersimpan di:", BACKUP.name)
    print("Sekarang jalankan: python app.py")


if __name__ == "__main__":
    main()
