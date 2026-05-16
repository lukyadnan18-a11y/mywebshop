from pathlib import Path
from datetime import datetime
from urllib.parse import quote

# ============================================================
# GANTI NOMOR INI DENGAN NOMOR WHATSAPP ADMIN TOKO KAMU.
# Format wajib pakai kode negara, tanpa tanda + dan tanpa spasi.
# Contoh Indonesia: 6281234567890
# ============================================================
WHATSAPP_NUMBER = "6283836883640"
WHATSAPP_MESSAGE = "Halo admin LYWBU Computer, saya ingin konsultasi rakit PC. Budget saya sekitar ... dan kebutuhan saya untuk ..."

PROJECT_ROOT = Path(__file__).resolve().parent
INDEX_PATH = PROJECT_ROOT / "templates" / "index.html"
STYLE_PATH = PROJECT_ROOT / "static" / "style.css"


def backup(path: Path) -> None:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = path.with_name(f"{path.name}.backup_whatsapp_{timestamp}")
    backup_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Backup dibuat: {backup_path.name}")


def build_whatsapp_url() -> str:
    return f"https://wa.me/{WHATSAPP_NUMBER}?text={quote(WHATSAPP_MESSAGE)}"


def patch_index() -> None:
    if not INDEX_PATH.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {INDEX_PATH}")

    html = INDEX_PATH.read_text(encoding="utf-8")
    backup(INDEX_PATH)

    wa_url = build_whatsapp_url()
    block = f'''<!-- WHATSAPP_CONSULT_START -->
<section class="container whatsapp-consult-section">
  <div class="whatsapp-consult-card">
    <div class="whatsapp-consult-text">
      <span class="badge">KONSULTASI RAKIT PC</span>
      <h2>Bingung pilih spek PC?</h2>
      <p>
        Konsultasi dulu lewat WhatsApp. Admin bantu rekomendasi rakitan PC sesuai budget,
        kebutuhan kerja, sekolah, editing, desain, atau gaming.
      </p>
    </div>

    <a
      class="btn primary whatsapp-consult-btn"
      href="{wa_url}"
      target="_blank"
      rel="noopener noreferrer">
      Konsultasi via WhatsApp
    </a>
  </div>
</section>

<a
  class="whatsapp-floating-btn"
  href="{wa_url}"
  target="_blank"
  rel="noopener noreferrer"
  aria-label="Konsultasi Rakit PC via WhatsApp">
  <span>💬</span>
  <strong>WhatsApp</strong>
</a>
<!-- WHATSAPP_CONSULT_END -->'''

    start = "<!-- WHATSAPP_CONSULT_START -->"
    end = "<!-- WHATSAPP_CONSULT_END -->"

    if start in html and end in html:
        before = html.split(start)[0]
        after = html.split(end, 1)[1]
        html = before + block + after
    else:
        marker = '<section class="container filter-box"'
        if marker in html:
            html = html.replace(marker, block + "\n\n" + marker, 1)
        else:
            # fallback: taruh setelah pembuka block content
            marker = "{% block content %}"
            html = html.replace(marker, marker + "\n\n" + block, 1)

    INDEX_PATH.write_text(html, encoding="utf-8")
    print("OK: WhatsApp konsultasi berhasil ditambahkan ke templates/index.html")


def patch_style() -> None:
    if not STYLE_PATH.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {STYLE_PATH}")

    css = STYLE_PATH.read_text(encoding="utf-8")
    backup(STYLE_PATH)

    style_block = '''/* WHATSAPP_CONSULT_STYLE_START */
.whatsapp-consult-section {
  margin-top: 28px;
}

.whatsapp-consult-card {
  background: white;
  border-radius: 22px;
  box-shadow: var(--shadow);
  padding: 22px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 18px;
  border: 1px solid var(--line);
}

.whatsapp-consult-text h2 {
  margin-top: 12px;
  color: var(--dark);
  font-size: 28px;
}

.whatsapp-consult-text p {
  margin-top: 8px;
  color: var(--muted);
  line-height: 1.7;
  max-width: 720px;
}

.whatsapp-consult-btn {
  white-space: nowrap;
}

.whatsapp-floating-btn {
  position: fixed;
  right: 20px;
  bottom: 22px;
  z-index: 50;
  min-height: 48px;
  padding: 0 16px;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  background: #25d366;
  color: white;
  font-weight: 900;
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.22);
}

.whatsapp-floating-btn span {
  font-size: 20px;
}

@media (max-width: 720px) {
  .whatsapp-consult-card {
    flex-direction: column;
    align-items: flex-start;
  }

  .whatsapp-consult-btn {
    width: 100%;
  }

  .whatsapp-floating-btn {
    right: 14px;
    bottom: 14px;
  }
}
/* WHATSAPP_CONSULT_STYLE_END */'''

    start = "/* WHATSAPP_CONSULT_STYLE_START */"
    end = "/* WHATSAPP_CONSULT_STYLE_END */"

    if start in css and end in css:
        before = css.split(start)[0]
        after = css.split(end, 1)[1]
        css = before + style_block + after
    else:
        css = css.rstrip() + "\n\n" + style_block + "\n"

    STYLE_PATH.write_text(css, encoding="utf-8")
    print("OK: Style WhatsApp konsultasi berhasil ditambahkan ke static/style.css")


def main() -> None:
    patch_index()
    patch_style()
    print("\nSELESAI.")
    print("Kalau ingin pakai nomor WhatsApp asli, buka fix_whatsapp_consult.py lalu ganti WHATSAPP_NUMBER, kemudian jalankan script ini lagi.")
    print("Sekarang jalankan: python app.py")


if __name__ == "__main__":
    main()
