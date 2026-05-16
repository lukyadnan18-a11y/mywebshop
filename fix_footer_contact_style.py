from pathlib import Path
from datetime import datetime
import re

PROJECT = Path(__file__).resolve().parent
BASE_HTML = PROJECT / "templates" / "base.html"
STYLE_CSS = PROJECT / "static" / "style.css"

WHATSAPP_NUMBER = "6281234567890"  # Ganti ke nomor WA toko kamu. Contoh: 6289512345678
EMAIL_TOKO = "lywbucomputer@gmail.com"  # Ganti email toko kamu
ALAMAT_TOKO = "Indonesia"  # Ganti alamat toko kamu
SHOPEE_LINK = "https://shopee.co.id/"  # Ganti link Shopee toko kamu

def backup(path: Path):
    if path.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = path.with_name(path.name + f".backup_footer_{stamp}")
        backup_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Backup dibuat: {backup_path}")

def replace_footer():
    if not BASE_HTML.exists():
        raise FileNotFoundError("templates/base.html tidak ditemukan.")

    backup(BASE_HTML)
    html = BASE_HTML.read_text(encoding="utf-8")

    new_footer = f'''  <footer class="site-footer new-contact-footer">
    <section class="footer-cta">
      <div class="container footer-cta-inner">
        <div class="footer-cta-small">
          BUTUH<br>KONSULTASI? <span>→</span>
        </div>

        <div class="footer-cta-title">
          <h2>Contact us</h2>
          <div class="footer-title-line"></div>
        </div>

        <a
          class="footer-cta-button"
          href="https://wa.me/{WHATSAPP_NUMBER}?text=Halo%20LYWBU%20Computer,%20saya%20ingin%20konsultasi%20rakit%20PC"
          target="_blank"
          rel="noopener"
          aria-label="Konsultasi WhatsApp">
          →
        </a>
      </div>
    </section>

    <section class="footer-main">
      <div class="container footer-grid">
        <div class="footer-brand">
          <h3>LYWBU<br>Computer<span>®</span></h3>
          <p>Toko PC, mouse, keyboard, dan aksesoris komputer.</p>
        </div>

        <div class="footer-col">
          <h4>KONTAK TOKO</h4>
          <a href="mailto:{EMAIL_TOKO}">{EMAIL_TOKO}</a>
          <a href="https://wa.me/{WHATSAPP_NUMBER}" target="_blank" rel="noopener">+{WHATSAPP_NUMBER}</a>
          <p>{ALAMAT_TOKO}</p>
          <a class="footer-map" href="https://wa.me/{WHATSAPP_NUMBER}" target="_blank" rel="noopener">KONSULTASI WA ↗</a>
        </div>

        <div class="footer-col">
          <h4>BELANJA ONLINE</h4>
          <a href="{SHOPEE_LINK}" target="_blank" rel="noopener">Shopee LYWBU Computer</a>
          <p>Pesan produk, cek stok, dan konsultasi kebutuhan rakit PC.</p>
          <a class="footer-map" href="{SHOPEE_LINK}" target="_blank" rel="noopener">BUKA SHOPEE ↗</a>
        </div>

        <div class="footer-col footer-social">
          <h4>MAU JADI LEBIH GAMPANG<br>RAKIT PC?</h4>
          <a class="footer-newsletter" href="https://wa.me/{WHATSAPP_NUMBER}?text=Halo%20LYWBU%20Computer,%20saya%20ingin%20dibantu%20pilih%20komponen%20PC" target="_blank" rel="noopener">
            CHAT KONSULTASI SEKARANG →
          </a>

          <h4 class="follow-title">FOLLOW US</h4>
          <div class="footer-social-links">
            <a href="{SHOPEE_LINK}" target="_blank" rel="noopener">Shopee</a>
            <a href="https://wa.me/{WHATSAPP_NUMBER}" target="_blank" rel="noopener">WA</a>
            <a href="#" target="_blank" rel="noopener">IG</a>
            <a href="#" target="_blank" rel="noopener">TikTok</a>
          </div>
        </div>
      </div>
    </section>
  </footer>'''

    pattern = re.compile(r'\s*<footer class="site-footer[\s\S]*?</footer>', re.MULTILINE)
    new_html, count = pattern.subn("\n" + new_footer, html, count=1)

    if count == 0:
        marker = '  <script src="{{ url_for(\'static\', filename=\'main.js\') }}"></script>'
        if marker not in html:
            raise RuntimeError("Footer lama dan marker script tidak ditemukan. Tidak bisa patch otomatis.")
        new_html = html.replace(marker, new_footer + "\n\n" + marker)

    BASE_HTML.write_text(new_html, encoding="utf-8")
    print("OK: Footer di templates/base.html sudah diganti.")

def append_css():
    if not STYLE_CSS.exists():
        raise FileNotFoundError("static/style.css tidak ditemukan.")

    backup(STYLE_CSS)
    css = STYLE_CSS.read_text(encoding="utf-8")

    if "new-contact-footer" in css:
        print("Info: CSS footer baru sudah ada, skip append.")
        return

    new_css = r'''

/* ==================================================
   Footer Contact Style - LYWBU Computer
   ================================================== */

.new-contact-footer {
  background: #0a0a0a;
  color: #ffffff;
  padding: 0;
  text-align: left;
}

.footer-cta {
  background: #ffffff;
  color: #181818;
  padding: clamp(54px, 7vw, 94px) 0;
}

.footer-cta-inner {
  display: grid;
  grid-template-columns: 180px 1fr 104px;
  align-items: center;
  gap: 28px;
}

.footer-cta-small {
  font-size: 15px;
  font-weight: 900;
  letter-spacing: -0.3px;
  line-height: 1.15;
  color: #333333;
}

.footer-cta-small span {
  font-size: 18px;
}

.footer-cta-title h2 {
  font-size: clamp(44px, 6vw, 76px);
  line-height: 0.95;
  letter-spacing: -3px;
  color: #202020;
}

.footer-title-line {
  margin-top: 12px;
  width: min(360px, 90%);
  height: 2px;
  background: var(--primary);
}

.footer-cta-button {
  width: 84px;
  height: 84px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  justify-self: end;
  background: var(--primary);
  color: #ffffff;
  font-size: 34px;
  font-weight: 900;
  transition: transform 0.2s ease, filter 0.2s ease;
}

.footer-cta-button:hover {
  transform: translateX(6px);
  filter: brightness(0.95);
}

.footer-main {
  background: linear-gradient(110deg, #050505, #171717);
  padding: clamp(42px, 6vw, 70px) 0;
}

.footer-grid {
  display: grid;
  grid-template-columns: 1.1fr 1.35fr 1.35fr 1.25fr;
  gap: clamp(26px, 4vw, 58px);
  align-items: start;
}

.footer-brand h3 {
  font-size: clamp(30px, 3.4vw, 48px);
  line-height: 0.94;
  letter-spacing: -2px;
  color: #ffffff;
}

.footer-brand h3 span {
  font-size: 18px;
  vertical-align: top;
}

.footer-brand p {
  margin-top: 18px;
  color: #bdbdbd;
  line-height: 1.6;
  max-width: 260px;
}

.footer-col h4 {
  font-size: 14px;
  line-height: 1.45;
  color: #f3f3f3;
  margin-bottom: 20px;
  font-weight: 900;
  letter-spacing: 0.2px;
}

.footer-col p,
.footer-col a {
  display: block;
  color: #e7e7e7;
  font-size: 15px;
  line-height: 1.55;
  margin-bottom: 7px;
  font-weight: 700;
}

.footer-col a:hover {
  color: var(--primary);
}

.footer-map,
.footer-newsletter {
  margin-top: 22px;
  text-decoration: underline;
  text-underline-offset: 5px;
  font-weight: 900 !important;
}

.follow-title {
  margin-top: 28px;
  margin-bottom: 14px !important;
}

.footer-social-links {
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
  align-items: center;
}

.footer-social-links a {
  margin: 0;
  font-weight: 900;
}

@media (max-width: 920px) {
  .footer-cta-inner {
    grid-template-columns: 1fr auto;
  }

  .footer-cta-small {
    grid-column: 1 / -1;
  }

  .footer-grid {
    grid-template-columns: 1fr 1fr;
  }
}

@media (max-width: 620px) {
  .footer-cta {
    padding: 44px 0;
  }

  .footer-cta-inner {
    grid-template-columns: 1fr;
    text-align: left;
  }

  .footer-cta-button {
    justify-self: start;
    width: 70px;
    height: 70px;
    font-size: 28px;
  }

  .footer-cta-title h2 {
    letter-spacing: -2px;
  }

  .footer-grid {
    grid-template-columns: 1fr;
  }
}
'''
    STYLE_CSS.write_text(css + new_css, encoding="utf-8")
    print("OK: CSS footer baru sudah ditambahkan ke static/style.css.")

def main():
    replace_footer()
    append_css()
    print("\nSelesai. Jalankan ulang Flask:")
    print("python app.py")

if __name__ == "__main__":
    main()
