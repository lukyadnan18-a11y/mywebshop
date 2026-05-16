from pathlib import Path
from datetime import datetime
import re
import py_compile
import sys

ROOT = Path.cwd()
APP = ROOT / "app.py"
TEMPLATES = ROOT / "templates"
STATIC = ROOT / "static"
INDEX = TEMPLATES / "index.html"
PRODUCT_FORM = TEMPLATES / "admin_product_form.html"
STYLE = STATIC / "style.css"
MAIN_JS = STATIC / "main.js"

STAMP = datetime.now().strftime("%Y%m%d_%H%M%S")


def backup(path: Path):
    if path.exists():
        backup_path = path.with_name(path.name + f".backup_gallery_{STAMP}")
        backup_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Backup dibuat: {backup_path}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str):
    path.write_text(text, encoding="utf-8")


def require(path: Path):
    if not path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {path}")


for p in [APP, INDEX, PRODUCT_FORM, STYLE, MAIN_JS]:
    require(p)
    backup(p)

# =========================
# PATCH app.py
# =========================
app = read(APP)

# 1) Add product_images table in init_db before first db.commit() inside init_db
if "CREATE TABLE IF NOT EXISTS product_images" not in app:
    init_match = re.search(r"def init_db\(\):", app)
    if not init_match:
        raise RuntimeError("def init_db() tidak ditemukan di app.py")
    commit_match = re.search(r"\n    db\.commit\(\)", app[init_match.start():])
    if not commit_match:
        raise RuntimeError("db.commit() di dalam init_db tidak ditemukan")
    insert_pos = init_match.start() + commit_match.start()
    product_images_table = r'''

    # Tabel foto tambahan produk untuk gallery/detail produk.
    db.execute("""
        CREATE TABLE IF NOT EXISTS product_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            image TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
        )
    """)
'''
    app = app[:insert_pos] + product_images_table + app[insert_pos:]
    print("OK: tabel product_images ditambahkan ke init_db().")
else:
    print("Skip: tabel product_images sudah ada.")

# 2) Add context processor helper for product gallery
if "def product_gallery(product):" not in app:
    marker = "# =========================\n# USER / PUBLIC AREA\n# ========================="
    helper = r'''

@app.context_processor
def inject_product_gallery_helpers():
    def get_product_extra_images(product_id):
        try:
            return get_db().execute(
                """
                SELECT id, product_id, image, sort_order, created_at
                FROM product_images
                WHERE product_id = ?
                ORDER BY sort_order ASC, id ASC
                """,
                (product_id,)
            ).fetchall()
        except sqlite3.OperationalError:
            return []

    def product_gallery(product):
        images = []
        try:
            main_image = product["image"]
            product_id = product["id"]
        except Exception:
            return images

        if main_image:
            images.append(main_image)

        for row in get_product_extra_images(product_id):
            if row["image"] and row["image"] not in images:
                images.append(row["image"])

        return images

    return {
        "get_product_extra_images": get_product_extra_images,
        "product_gallery": product_gallery,
    }
'''
    if marker in app:
        app = app.replace(marker, helper + "\n\n" + marker, 1)
    else:
        # Fallback: put before first public route
        route_pos = app.find('@app.route("/")')
        if route_pos == -1:
            route_pos = app.find("@app.route('/')")
        if route_pos == -1:
            raise RuntimeError("Tidak menemukan tempat untuk menambah helper gallery")
        app = app[:route_pos] + helper + "\n" + app[route_pos:]
    print("OK: helper product_gallery ditambahkan.")
else:
    print("Skip: helper product_gallery sudah ada.")

# 3) Patch save_product to save/delete extra product images
if "extra_image_files" not in app and "delete_extra_image_ids" not in app:
    save_match = re.search(r"def save_product\(product_id=None\):", app)
    if not save_match:
        raise RuntimeError("def save_product(product_id=None) tidak ditemukan")
    save_start = save_match.start()
    # Find db.commit() followed by return redirect(url_for("admin_products")) in save_product block
    commit_match = re.search(r"\n    db\.commit\(\)\n\n    return redirect\(url_for\([\"']admin_products[\"']\)\)", app[save_start:])
    if not commit_match:
        raise RuntimeError("Tidak menemukan posisi db.commit() akhir di save_product")
    insert_pos = save_start + commit_match.start()
    extra_save_code = r'''

    # Simpan/hapus foto tambahan produk untuk gallery.
    product_id_for_images = product_id
    if product_id_for_images is None:
        product_id_for_images = db.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]

    delete_image_ids = request.form.getlist("delete_extra_image_ids")
    for image_id in delete_image_ids:
        try:
            image_id = int(image_id)
        except (TypeError, ValueError):
            continue
        db.execute(
            "DELETE FROM product_images WHERE id = ? AND product_id = ?",
            (image_id, product_id_for_images)
        )

    extra_image_files = request.files.getlist("extra_image_files")
    for extra_file in extra_image_files:
        if not extra_file or not extra_file.filename:
            continue
        if not allowed_file(extra_file.filename):
            flash("Format foto tambahan harus png, jpg, jpeg, atau webp.", "error")
            return redirect(request.url)

        extra_filename = secure_filename(extra_file.filename)
        extra_unique_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{extra_filename}"
        extra_file.save(os.path.join(app.config["UPLOAD_FOLDER"], extra_unique_filename))

        db.execute(
            """
            INSERT INTO product_images (product_id, image, sort_order, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                product_id_for_images,
                extra_unique_filename,
                0,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
        )

    extra_image_urls = request.form.get("extra_image_urls", "")
    for image_url_item in extra_image_urls.splitlines():
        image_url_item = image_url_item.strip()
        if not image_url_item:
            continue
        db.execute(
            """
            INSERT INTO product_images (product_id, image, sort_order, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                product_id_for_images,
                image_url_item,
                0,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
        )
'''
    app = app[:insert_pos] + extra_save_code + app[insert_pos:]
    print("OK: save_product sekarang bisa simpan/hapus foto tambahan.")
else:
    print("Skip: handler foto tambahan di save_product sudah ada.")

write(APP, app)

# =========================
# PATCH admin_product_form.html
# =========================
form = read(PRODUCT_FORM)
if "extra_image_files" not in form:
    # Insert after primary upload input if possible
    primary_input_pattern = r'(<label>Upload Gambar Produk</label>\s*<input type="file" name="image_file" accept="\.png,\.jpg,\.jpeg,\.webp">)'
    extra_form_html = r'''

    <label>Tambah Foto Produk Lainnya</label>
    <input type="file" name="extra_image_files" accept=".png,.jpg,.jpeg,.webp" multiple>
    <small class="muted">Bisa pilih lebih dari satu foto untuk gallery produk.</small>

    <label>Atau Link Foto Produk Lainnya</label>
    <textarea name="extra_image_urls" placeholder="Satu link gambar per baris"></textarea>

    {% if product %}
      <label>Foto Produk Tambahan Saat Ini</label>
      <div class="extra-image-list">
        {% for extra_image in get_product_extra_images(product.id) %}
          <label class="extra-image-item">
            {% if extra_image.image.startswith("http") %}
              <img src="{{ extra_image.image }}" alt="Foto tambahan produk">
            {% else %}
              <img src="{{ url_for('static', filename=extra_image.image) }}" alt="Foto tambahan produk">
            {% endif %}
            <span>
              <input type="checkbox" name="delete_extra_image_ids" value="{{ extra_image.id }}">
              Hapus foto ini
            </span>
          </label>
        {% else %}
          <p class="muted">Belum ada foto tambahan.</p>
        {% endfor %}
      </div>
    {% endif %}
'''
    if re.search(primary_input_pattern, form, flags=re.S):
        form = re.sub(primary_input_pattern, r'\1' + extra_form_html, form, count=1, flags=re.S)
    else:
        # Fallback: insert before "Atau Link Gambar"
        marker = "    <label>Atau Link Gambar</label>"
        if marker not in form:
            raise RuntimeError("Tidak menemukan posisi untuk menambah input foto tambahan di admin_product_form.html")
        form = form.replace(marker, extra_form_html + "\n" + marker, 1)
    print("OK: form tambah/edit produk sekarang punya foto tambahan.")
else:
    print("Skip: form foto tambahan sudah ada.")
write(PRODUCT_FORM, form)

# =========================
# PATCH index.html
# =========================
index = read(INDEX)
if "product-detail-trigger" not in index:
    old = '<div class="product-image">'
    new = '''<div class="product-image product-detail-trigger"
          role="button"
          tabindex="0"
          data-name="{{ product.name }}"
          data-category="{{ product.category }}"
          data-description="{{ product.description }}"
          data-price="{{ product.price|rupiah }}"
          data-stock="{{ product.stock }}"
          data-gallery='{{ product_gallery(product)|tojson }}'>'''
    if old not in index:
        raise RuntimeError('Tidak menemukan <div class="product-image"> di index.html')
    index = index.replace(old, new, 1)
    # Replace all occurrences if loop can repeat at render but template only has one.
    index = index.replace(old, new)
    print("OK: gambar produk sekarang clickable untuk detail/gallery.")
else:
    print("Skip: product-detail-trigger sudah ada di index.html.")

if "productDetailModal" not in index:
    modal = r'''

<div class="product-detail-modal" id="productDetailModal" aria-hidden="true">
  <div class="product-detail-backdrop" data-close-product-modal></div>
  <div class="product-detail-dialog" role="dialog" aria-modal="true" aria-label="Detail produk">
    <button class="product-detail-close" type="button" data-close-product-modal>×</button>

    <div class="product-detail-gallery">
      <button class="product-detail-nav prev" type="button" id="productDetailPrev">‹</button>
      <img id="productDetailImage" src="" alt="Foto produk">
      <button class="product-detail-nav next" type="button" id="productDetailNext">›</button>
      <div class="product-detail-counter" id="productDetailCounter">1 / 1</div>
    </div>

    <div class="product-detail-info">
      <span class="category" id="productDetailCategory"></span>
      <h2 id="productDetailName"></h2>
      <p id="productDetailDescription"></p>
      <div class="product-detail-meta">
        <strong id="productDetailPrice"></strong>
        <span id="productDetailStock"></span>
      </div>
      <p class="muted">Geser foto dengan tombol kanan/kiri untuk melihat gallery produk.</p>
    </div>
  </div>
</div>
'''
    if "{% endblock %}" not in index:
        raise RuntimeError("Tidak menemukan {% endblock %} di index.html")
    index = index.replace("{% endblock %}", modal + "\n{% endblock %}", 1)
    print("OK: modal detail produk ditambahkan ke index.html.")
else:
    print("Skip: modal detail produk sudah ada.")
write(INDEX, index)

# =========================
# PATCH main.js
# =========================
js = read(MAIN_JS)
if "productDetailModal" not in js:
    modal_js = r'''

// =========================
// Product detail gallery modal
// =========================
(function productDetailGalleryModal() {
  const modal = document.getElementById("productDetailModal");
  if (!modal) return;

  const imageEl = document.getElementById("productDetailImage");
  const counterEl = document.getElementById("productDetailCounter");
  const prevBtn = document.getElementById("productDetailPrev");
  const nextBtn = document.getElementById("productDetailNext");
  const nameEl = document.getElementById("productDetailName");
  const categoryEl = document.getElementById("productDetailCategory");
  const descriptionEl = document.getElementById("productDetailDescription");
  const priceEl = document.getElementById("productDetailPrice");
  const stockEl = document.getElementById("productDetailStock");

  let gallery = [];
  let currentIndex = 0;

  function normalizeImagePath(value) {
    if (!value) return "";
    if (value.startsWith("http://") || value.startsWith("https://") || value.startsWith("/static/")) {
      return value;
    }
    return `/static/${value}`;
  }

  function renderImage() {
    if (!gallery.length) {
      imageEl.removeAttribute("src");
      counterEl.textContent = "0 / 0";
      prevBtn.style.display = "none";
      nextBtn.style.display = "none";
      return;
    }

    imageEl.src = normalizeImagePath(gallery[currentIndex]);
    counterEl.textContent = `${currentIndex + 1} / ${gallery.length}`;
    const hasManyImages = gallery.length > 1;
    prevBtn.style.display = hasManyImages ? "grid" : "none";
    nextBtn.style.display = hasManyImages ? "grid" : "none";
  }

  function openModal(trigger) {
    try {
      gallery = JSON.parse(trigger.dataset.gallery || "[]");
    } catch (error) {
      gallery = [];
    }

    if (!Array.isArray(gallery) || gallery.length === 0) {
      const img = trigger.querySelector("img");
      gallery = img ? [img.getAttribute("src")] : [];
    }

    currentIndex = 0;
    nameEl.textContent = trigger.dataset.name || "Detail Produk";
    categoryEl.textContent = trigger.dataset.category || "";
    descriptionEl.textContent = trigger.dataset.description || "Belum ada deskripsi produk.";
    priceEl.textContent = trigger.dataset.price || "";
    stockEl.textContent = trigger.dataset.stock ? `Stok: ${trigger.dataset.stock}` : "";
    renderImage();

    modal.classList.add("show");
    modal.setAttribute("aria-hidden", "false");
    document.body.classList.add("modal-open");
  }

  function closeModal() {
    modal.classList.remove("show");
    modal.setAttribute("aria-hidden", "true");
    document.body.classList.remove("modal-open");
  }

  function showPrev() {
    if (!gallery.length) return;
    currentIndex = (currentIndex - 1 + gallery.length) % gallery.length;
    renderImage();
  }

  function showNext() {
    if (!gallery.length) return;
    currentIndex = (currentIndex + 1) % gallery.length;
    renderImage();
  }

  document.querySelectorAll(".product-detail-trigger").forEach(trigger => {
    trigger.addEventListener("click", () => openModal(trigger));
    trigger.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        openModal(trigger);
      }
    });
  });

  document.querySelectorAll("[data-close-product-modal]").forEach(button => {
    button.addEventListener("click", closeModal);
  });

  prevBtn.addEventListener("click", showPrev);
  nextBtn.addEventListener("click", showNext);

  document.addEventListener("keydown", event => {
    if (!modal.classList.contains("show")) return;
    if (event.key === "Escape") closeModal();
    if (event.key === "ArrowLeft") showPrev();
    if (event.key === "ArrowRight") showNext();
  });
})();
'''
    js += modal_js
    print("OK: JS modal gallery ditambahkan.")
else:
    print("Skip: JS modal gallery sudah ada.")
write(MAIN_JS, js)

# =========================
# PATCH style.css
# =========================
css = read(STYLE)
if "product-detail-modal" not in css:
    modal_css = r'''

/* Product detail gallery modal */
body.modal-open {
  overflow: hidden;
}

.product-detail-trigger {
  cursor: zoom-in;
  position: relative;
}

.product-detail-trigger::after {
  content: "Klik untuk detail";
  position: absolute;
  left: 12px;
  bottom: 12px;
  background: rgba(8, 13, 15, 0.78);
  color: white;
  padding: 7px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 900;
}

.product-detail-modal {
  position: fixed;
  inset: 0;
  z-index: 999;
  display: none;
  align-items: center;
  justify-content: center;
  padding: 22px;
}

.product-detail-modal.show {
  display: flex;
}

.product-detail-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(0, 0, 0, 0.72);
}

.product-detail-dialog {
  position: relative;
  z-index: 1;
  width: min(980px, 96vw);
  max-height: 92vh;
  overflow: auto;
  background: white;
  border-radius: 24px;
  box-shadow: 0 24px 80px rgba(0, 0, 0, 0.32);
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 0;
}

.product-detail-close {
  position: absolute;
  right: 14px;
  top: 14px;
  z-index: 3;
  width: 42px;
  height: 42px;
  border-radius: 50%;
  border: none;
  background: var(--dark);
  color: white;
  font-size: 28px;
  cursor: pointer;
}

.product-detail-gallery {
  min-height: 480px;
  background: #f3f4f6;
  display: grid;
  place-items: center;
  position: relative;
  border-radius: 24px 0 0 24px;
  overflow: hidden;
}

.product-detail-gallery img {
  width: 100%;
  height: 100%;
  max-height: 620px;
  object-fit: contain;
}

.product-detail-nav {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 46px;
  height: 46px;
  border-radius: 50%;
  border: none;
  background: rgba(8, 13, 15, 0.78);
  color: white;
  display: grid;
  place-items: center;
  font-size: 36px;
  cursor: pointer;
  z-index: 2;
}

.product-detail-nav.prev {
  left: 14px;
}

.product-detail-nav.next {
  right: 14px;
}

.product-detail-counter {
  position: absolute;
  left: 50%;
  bottom: 14px;
  transform: translateX(-50%);
  background: rgba(8, 13, 15, 0.78);
  color: white;
  padding: 8px 12px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 900;
}

.product-detail-info {
  padding: 34px 28px;
}

.product-detail-info h2 {
  margin-top: 10px;
  color: var(--dark);
  font-size: 30px;
  line-height: 1.2;
}

.product-detail-info p {
  margin-top: 14px;
  color: var(--muted);
  line-height: 1.75;
}

.product-detail-meta {
  display: flex;
  justify-content: space-between;
  gap: 14px;
  align-items: center;
  margin-top: 18px;
  padding-top: 18px;
  border-top: 1px solid var(--line);
}

.product-detail-meta strong {
  color: var(--primary);
  font-size: 22px;
}

.extra-image-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
  gap: 12px;
  margin-top: 10px;
}

.extra-image-item {
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 10px;
  display: grid !important;
  gap: 8px;
  margin: 0 !important;
  font-weight: 700 !important;
}

.extra-image-item img {
  width: 100%;
  height: 90px;
  object-fit: cover;
  border-radius: 12px;
}

.extra-image-item input {
  width: auto;
}

@media (max-width: 820px) {
  .product-detail-dialog {
    grid-template-columns: 1fr;
  }

  .product-detail-gallery {
    min-height: 320px;
    border-radius: 24px 24px 0 0;
  }
}
'''
    css += modal_css
    print("OK: CSS modal gallery/admin extra images ditambahkan.")
else:
    print("Skip: CSS modal gallery sudah ada.")
write(STYLE, css)

# Final syntax check
try:
    py_compile.compile(str(APP), doraise=True)
except Exception as exc:
    print("\nPERINGATAN: app.py belum valid setelah patch.")
    print(exc)
    print("Backup file lama tetap ada. Kalau ini terjadi, kirim log terbaru.")
    sys.exit(1)

print("\nSELESAI ✅")
print("Fitur gallery/detail produk sudah ditambahkan.")
print("Jalankan: python app.py")
