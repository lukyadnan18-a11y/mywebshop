from pathlib import Path
from datetime import datetime
import re

PROJECT = Path(__file__).resolve().parent
BASE_HTML = PROJECT / "templates" / "base.html"
STYLE_CSS = PROJECT / "static" / "style.css"

# Ganti link ini sesuai akun toko kamu
INSTAGRAM_LINK = "https://instagram.com/"
WHATSAPP_NUMBER = "6283836883640"
SHOPEE_LINK = "https://shopee.co.id/"

def backup(path: Path):
    if path.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = path.with_name(path.name + f".backup_social_icons_{stamp}")
        backup_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Backup dibuat: {backup_path.name}")

def patch_footer_icons():
    if not BASE_HTML.exists():
        raise FileNotFoundError("templates/base.html tidak ditemukan.")

    backup(BASE_HTML)
    html = BASE_HTML.read_text(encoding="utf-8")

    new_social = f'''<div class="footer-social-links">
            <a class="footer-icon-link" href="{INSTAGRAM_LINK}" target="_blank" rel="noopener" aria-label="Instagram">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <rect x="3" y="3" width="18" height="18" rx="5"></rect>
                <circle cx="12" cy="12" r="4"></circle>
                <circle cx="17.5" cy="6.5" r="1.2"></circle>
              </svg>
              <span>Instagram</span>
            </a>

            <a class="footer-icon-link" href="https://wa.me/{WHATSAPP_NUMBER}" target="_blank" rel="noopener" aria-label="WhatsApp">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M20.5 11.8A8.5 8.5 0 0 1 8 19.3L4 20.4l1.1-3.9A8.5 8.5 0 1 1 20.5 11.8Z"></path>
                <path d="M8.5 8.7c.2-.5.4-.6.7-.6h.5c.2 0 .4.1.5.4l.7 1.6c.1.3.1.5-.1.7l-.4.5c.7 1.2 1.6 2.1 2.9 2.8l.5-.5c.2-.2.5-.2.8-.1l1.5.7c.3.1.4.3.4.6v.4c0 .4-.2.7-.6.9-.5.2-1.1.3-1.7.2-2.9-.4-5.7-3.2-6.2-6.1-.1-.6 0-1.1.2-1.5Z"></path>
              </svg>
              <span>WhatsApp</span>
            </a>

            <a class="footer-icon-link" href="{SHOPEE_LINK}" target="_blank" rel="noopener" aria-label="Shopee">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M6.5 8.5h11l-.8 11h-9.4l-.8-11Z"></path>
                <path d="M9 8.5V7a3 3 0 0 1 6 0v1.5"></path>
                <text x="12" y="16" text-anchor="middle" font-size="7" font-weight="900">S</text>
              </svg>
              <span>Shopee</span>
            </a>
          </div>'''

    pattern = re.compile(r'<div class="footer-social-links">[\s\S]*?</div>', re.MULTILINE)
    new_html, count = pattern.subn(new_social, html, count=1)

    if count == 0:
        raise RuntimeError("Bagian .footer-social-links tidak ditemukan di templates/base.html. Pastikan footer sudah memakai patch sebelumnya.")

    BASE_HTML.write_text(new_html, encoding="utf-8")
    print("OK: Logo Instagram, WhatsApp, Shopee ditambahkan. TikTok dihapus.")

def patch_css():
    if not STYLE_CSS.exists():
        raise FileNotFoundError("static/style.css tidak ditemukan.")

    backup(STYLE_CSS)
    css = STYLE_CSS.read_text(encoding="utf-8")

    marker = "/* Footer social icon fix */"
    if marker in css:
        print("Info: CSS icon footer sudah ada, skip.")
        return

    new_css = r'''

/* Footer social icon fix */
.footer-social-links {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
}

.footer-social-links .footer-icon-link {
  width: 46px;
  height: 46px;
  border: 1px solid rgba(255,255,255,0.22);
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin: 0;
  color: #ffffff;
  background: rgba(255,255,255,0.04);
  transition: transform 0.2s ease, background 0.2s ease, border-color 0.2s ease;
}

.footer-social-links .footer-icon-link:hover {
  transform: translateY(-3px);
  background: var(--primary);
  border-color: var(--primary);
  color: #ffffff;
}

.footer-social-links .footer-icon-link svg {
  width: 22px;
  height: 22px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.footer-social-links .footer-icon-link svg text {
  fill: currentColor;
  stroke: none;
  font-family: Arial, Helvetica, sans-serif;
}

.footer-social-links .footer-icon-link span {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
'''
    STYLE_CSS.write_text(css + new_css, encoding="utf-8")
    print("OK: CSS logo footer ditambahkan.")

def main():
    patch_footer_icons()
    patch_css()
    print("\nSelesai. Jalankan ulang Flask:")
    print("python app.py")

if __name__ == "__main__":
    main()
