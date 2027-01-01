"""Membuat aset merek ClickERP (logo placeholder orisinal) ke ./brand-assets.
Dijalankan di dalam image (butuh Pillow + font Noto):
  docker run --rm -v "$PWD":/w --entrypoint python clickerp-odoo-web /w/tools/gen_brand_assets.py
Hasilnya ditimpa ke /opt/odoo saat build image (lihat Dockerfile)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path('/w/brand-assets')
IND = (79, 70, 229, 255)
INK = (15, 23, 42, 255)
WHITE = (255, 255, 255, 255)
FONT = '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'
SS = 4  # supersampling


def mark(size, full_bleed=False):
    """Kotak membulat indigo + kursor putih dengan riak klik."""
    s = size * SS
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if full_bleed:
        d.rectangle([0, 0, s, s], fill=IND)
    else:
        d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * .24), fill=IND)
    u = s / 100
    cursor = [(34, 24), (34, 72), (46, 61), (54, 79), (62, 75), (54, 58), (70, 58)]
    d.polygon([(x * u, y * u) for x, y in cursor], fill=WHITE)
    cx, cy, r = 34 * u, 24 * u, 15 * u
    d.arc([cx - r, cy - r, cx + r, cy + r], start=180, end=270, fill=WHITE, width=int(3.2 * u))
    return im.resize((size, size), Image.LANCZOS)


def logo(w, h, text_color):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    m = mark(int(h * .82))
    im.paste(m, (0, (h - m.height) // 2), m)
    x, size = m.width + int(h * .14), int(h * .5)
    while ImageFont.truetype(FONT, size).getlength('ClickERP') > w - x - 2:   # teks harus muat utuh
        size -= 1
    font = ImageFont.truetype(FONT, size)
    d = ImageDraw.Draw(im)
    d.text((x, h // 2), 'ClickERP', font=font, fill=text_color, anchor='lm')
    return im


def save(im, rel, **kw):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    im.save(p, **kw)


img = 'addons/web/static/img/'
save(mark(48), img + 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])
save(mark(192), img + 'odoo-icon-192x192.png')
save(mark(512), img + 'odoo-icon-512x512.png')
save(mark(512, full_bleed=True), img + 'odoo-icon-ios.png')
save(mark(180), img + 'default_icon_app.png')
save(logo(180, 79, INK), img + 'logo.png')
save(logo(300, 131, INK), img + 'logo2.png')
save(logo(627, 206, WHITE), img + 'logo_inverse_white_206px.png')
save(logo(300, 100, INK), 'odoo/addons/base/static/img/res_company_logo.png')
brand = Path('/w/addons/clickerp_brand/static/img')
logo(300, 100, INK).save(brand / 'logo_perusahaan.png')
# Ikon saat dipasang di ponsel. Yang iOS tanpa bagian tembus pandang, karena iOS mewarnainya hitam.
mark(192).save(brand / 'ikon-192x192.png', optimize=True)
mark(512).save(brand / 'ikon-512x512.png', optimize=True)
mark(180, full_bleed=True).convert('RGB').save(brand / 'ikon-ios-180x180.png', optimize=True)
og = Image.new('RGBA', (747, 420), IND)
lg = logo(520, 150, WHITE)
og.paste(lg, ((747 - lg.width) // 2, (420 - lg.height) // 2), lg)
save(og, img + 'og_image.png')

MARK_SVG = ('<rect width="100" height="100" rx="24" fill="#4f46e5"/>'
            '<polygon points="34,24 34,72 46,61 54,79 62,75 54,58 70,58" fill="#fff"/>'
            '<path d="M19 24 A15 15 0 0 1 34 9" fill="none" stroke="#fff" stroke-width="3.2" stroke-linecap="round"/>')


def svg_logo(text_fill):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 100" '
            'width="420" height="100"><title>ClickERP</title>' + MARK_SVG +
            f'<text x="118" y="68" font-family="Inter,Helvetica,Arial,sans-serif" font-size="56" font-weight="700" fill="{text_fill}">ClickERP</text></svg>')


(OUT / img).mkdir(parents=True, exist_ok=True)
(OUT / img / 'odoo-icon.svg').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="512" height="512"><title>ClickERP</title>' + MARK_SVG + '</svg>')
(OUT / img / 'odoo_logo.svg').write_text(svg_logo('#0f172a'))
(OUT / img / 'odoo_logo_dark.svg').write_text(svg_logo('#ffffff'))
bot = OUT / 'addons/mail/static/src/img'
bot.mkdir(parents=True, exist_ok=True)
mark(256).save(bot / 'odoobot.webp')
mark(256).save(bot / 'odoobot_transparent.webp')
ai = Path('/w/addons/clickerp_ai/static/description')
ai.mkdir(parents=True, exist_ok=True)
mark(128).save(ai / 'icon.png')
print('selesai')
