"""Menggambar brosur dan katalog dengan reportlab. Hanya menerima isi yang sudah jadi; tidak membaca basis data.

`book`: title, number, layout ('sheet' | 'grid' | 'list'), note, price_label, identity {name, tagline, address [...], contacts [...], logo (isi berkas), color}, labels {specs, product, price, contact},
items [{name, ident, category, text, specs [(nama, nilai)], photos [JPEG], price, price_note}]."""
import io
import re
import unicodedata
from functools import lru_cache
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import BaseDocTemplate, Flowable, Frame, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle

from odoo.tools.misc import file_path

FONT, BOLD = 'ClickSans', 'ClickSans-Bold'
FILES = {FONT: 'web/static/fonts/google/Open_Sans/Open_Sans-Regular.ttf', BOLD: 'web/static/fonts/google/Open_Sans/Open_Sans-SemiBold.ttf'}
# tanda yang tidak ada di hurufnya, atau punya dua kode untuk bentuk yang sama. Rentang \uf0.. adalah poin dan centang dari pengolah kata.
SAME = str.maketrans({'⌀': 'Ø', '∅': 'Ø', '℃': '°C', '℉': '°F', '→': '›', '⇒': '›', '∼': '~', '\u2126': 'Ω', '\u2010': '-', '\u2011': '-', '\u2012': '–', '\u202f': '\u00a0', '\t': ' ',
                      **dict.fromkeys('●▪■◦‣⁃➢➤►▶◆○□❖♦\uf0b7\uf0a7\uf0d8\uf076\uf06c', '•'), **dict.fromkeys('✓✔☑\uf0fc', '√'), **dict.fromkeys('✗✘☒\uf0fb', '×')})
DIGITS = '₀₁₂₃₄₅₆₇₈₉'
LOW = str.maketrans(DIGITS, '0123456789')
INK, SOFT, LINE, PAPER = HexColor('#1F2933'), HexColor('#66727F'), HexColor('#DDE2E7'), HexColor('#F5F7F9')
WIDTH, HEIGHT = A4
MARGIN, TOP, BOTTOM = 16 * mm, 30 * mm, 25 * mm
INNER = WIDTH - 2 * MARGIN
GAP = 4 * mm
CARD = 72 * mm        # tiga baris muat sampai kepala judulnya


# ---------------------------------------------------------------------- huruf dan warna
@lru_cache(maxsize=1)
def glyphs():
    """Daftarkan hurufnya sekali. → tanda yang bisa dicetak."""
    for name, path in FILES.items():
        pdfmetrics.registerFont(TTFont(name, file_path(path)))
    pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=BOLD, italic=FONT, boldItalic=BOLD)
    return frozenset(pdfmetrics.getFont(FONT).face.charToGlyph) & frozenset(pdfmetrics.getFont(BOLD).face.charToGlyph)


def printable(char):
    """Bentuk yang bisa dicetak: tandanya sendiri, padanannya, '' bila memang tidak terlihat, atau None bila hurufnya tidak punya."""
    known = glyphs()
    if char == '\n':
        return char
    if unicodedata.category(char) in ('Cc', 'Cf', 'Mn', 'Me'):
        return ''
    if ord(char) in known or char in DIGITS:
        return char
    other = unicodedata.normalize('NFKC', char)
    return other if all(ord(part) in known for part in other) else None


def plain(text):
    """Hanya tanda yang bisa dicetak. Yang tidak dikenal dibuang; `lost` menyebutkannya saat katalog disusun."""
    return ''.join(printable(char) or '' for char in '\n'.join(str(text or '').splitlines()).translate(SAME))


def lost(text):
    """Tanda yang akan hilang saat dicetak, masing-masing sekali."""
    return ''.join(dict.fromkeys(char for char in str(text or '').translate(SAME) if printable(char) is None))


def tidy(text):
    """Baris uraian yang rapi: tanpa spasi di ujungnya, dan paling banyak satu baris kosong berturut-turut."""
    return re.sub('\n{3,}', '\n\n', '\n'.join(line.strip() for line in plain(text).split('\n'))).strip()


def clip(text, limit):
    text = ' '.join(plain(text).split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + '…'


def first_line(text):
    return next((line for line in (text or '').splitlines() if line.strip()), '')


def markup(text):
    return re.sub('[₀-₉]+', lambda m: f'<sub>{m[0].translate(LOW)}</sub>', escape(text)).replace('\n', '<br/>')


def accent(value):
    """Warna perusahaan, digelapkan bila terlalu terang untuk tulisan di atas putih."""
    if not re.fullmatch('#[0-9a-fA-F]{6}', value or ''):
        value = '#1F4E79'
    red, green, blue = (int(value[i:i + 2], 16) / 255 for i in (1, 3, 5))
    while .299 * red + .587 * green + .114 * blue > .55:
        red, green, blue = red * .85, green * .85, blue * .85
    return HexColor('#%02x%02x%02x' % tuple(round(part * 255) for part in (red, green, blue)))


class Styles:
    def __init__(self, color):
        def style(size, leading, font=FONT, ink=INK, **more):
            return ParagraphStyle(f'{font}{size}{ink}', fontName=font, fontSize=size, leading=leading, textColor=ink, **more)
        self.color = color
        self.title = style(20, 25, BOLD)
        self.book = style(17, 22, BOLD)
        self.kicker = style(8, 11, BOLD, color)
        self.ident = style(9.5, 13, ink=SOFT)
        self.body = style(9.5, 14.5)
        self.head = style(10.5, 15, BOLD, color, spaceBefore=4, spaceAfter=3)
        self.key = style(8.5, 11.5, ink=SOFT)
        self.value = style(8.5, 11.5, BOLD)
        self.price = style(15, 20, BOLD, color)
        self.note = style(8, 11, ink=SOFT)
        self.card = style(8.5, 10.5, BOLD)
        self.small = style(7, 9.2, ink=SOFT)
        self.cell = style(8, 10.8)
        self.cost = style(9.5, 12, BOLD, color)


# ---------------------------------------------------------------------- bagian halaman
class Picture(Flowable):
    """Foto utuh di tengah bingkai putih, karena foto produk umumnya berlatar putih. Tanpa foto, huruf depan produknya."""

    def __init__(self, data, width, height, name='', pad=2.5 * mm, frame=True):
        super().__init__()
        self.data, self.width, self.height, self.name, self.pad, self.frame = data, width, height, name, pad, frame

    def wrap(self, *_available):
        return self.width, self.height

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(white if self.data else PAPER)
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(.6)
        canvas.roundRect(0, 0, self.width, self.height, 2 * mm, stroke=int(bool(self.data and self.frame)), fill=1)
        if self.data:
            place(canvas, self.data, self.pad, self.pad, self.width - 2 * self.pad, self.height - 2 * self.pad)
        else:
            letters = ''.join(word[0] for word in re.findall(r'\w+', plain(self.name))[:2]).upper()
            size = min(self.height * .38, 42)
            canvas.setFillColor(HexColor('#C5CDD6'))
            canvas.setFont(BOLD, size)
            canvas.drawCentredString(self.width / 2, self.height / 2 - size * .36, letters)


def place(canvas, data, x, y, width, height, align='c'):
    image = ImageReader(io.BytesIO(data))
    wide, high = image.getSize()
    scale = min(width / wide, height / high)
    wide, high = wide * scale, high * scale
    canvas.drawImage(image, x + (width - wide) / 2 if align == 'c' else x, y + (height - high) / 2, wide, high, mask='auto')


class Card(Flowable):
    """Satu petak katalog, tingginya tetap. Isinya dicetak dari atas sampai ruangnya habis; harga selalu di bawah."""

    def __init__(self, item, styles, width, height=CARD):
        super().__init__()
        self.item, self.styles, self.width, self.height = item, styles, width, height

    def wrap(self, *_available):
        return self.width, self.height

    def draw(self):
        canvas, item, styles, pad = self.canv, self.item, self.styles, 2.5 * mm
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(.6)
        canvas.roundRect(0, 0, self.width, self.height, 2 * mm, stroke=1, fill=0)
        wide, floor = self.width - 2 * pad, pad
        photo = Picture(item['photos'][0] if item['photos'] else None, wide, 34 * mm, item['name'], pad=.5 * mm, frame=False)
        photo.drawOn(canvas, pad, self.height - pad - photo.height)
        if item['price']:
            cost = Paragraph(markup(plain(item['price'])), styles.cost)
            floor += cost.wrap(wide, 20 * mm)[1] + 1
            cost.drawOn(canvas, pad, pad)
        top = self.height - pad - photo.height - 1.5 * mm
        rows = [(clip(item['name'], 95), styles.card), (clip(item['ident'], 60), styles.small)]
        rows += [(f'{clip(name, 34)}: {clip(value, 34)}', styles.small) for name, value in item['specs']] or [(clip(first_line(item['text']), 170), styles.small)]
        for text, style in rows:
            if not text:
                continue
            row = Paragraph(markup(text), style)
            tall = row.wrap(wide, top)[1]
            if top - tall < floor:
                break
            top -= tall
            row.drawOn(canvas, pad, top)
            top -= 1


class Contact(Flowable):
    """Kotak kontak di dasar lembar produk. Bila ruangnya tidak cukup, tidak dicetak; kontaknya tetap ada di kaki halaman."""
    TALL = 19 * mm

    def __init__(self, title, contacts, color):
        super().__init__()
        self.title, self.contacts, self.color = title, contacts, color

    def wrap(self, width, height):
        self.width, self.height = width, height - 1 if height > self.TALL + 6 * mm else 0
        return self.width, self.height

    def draw(self):
        if not self.height:
            return
        canvas = self.canv
        canvas.setFillColor(self.color)
        canvas.roundRect(0, 2 * mm, self.width, self.TALL, 2 * mm, stroke=0, fill=1)
        canvas.setFillColor(white)
        canvas.setFont(BOLD, 11)
        canvas.drawString(6 * mm, 13.5 * mm, clip(self.title, 80))
        canvas.setFont(FONT, 9.5)
        canvas.drawString(6 * mm, 7.5 * mm, clip('   ·   '.join(self.contacts), 105))


class Numbered(Canvas):
    """Nomor halaman baru bisa ditulis setelah jumlahnya diketahui."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._waiting = []

    def showPage(self):
        self._waiting.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._waiting)
        for page in self._waiting:
            self.__dict__.update(page)
            if total > 1:
                self.setFont(FONT, 7.5)
                self.setFillColor(SOFT)
                self.drawRightString(WIDTH - MARGIN, 11 * mm, f'{self._pageNumber} / {total}')
            super().showPage()
        super().save()


# ---------------------------------------------------------------------- tata letak
def frame_page(book, color):
    """Kepala dan kaki halaman: identitas yang sama dengan surat penawaran."""
    who = book['identity']
    address = clip(', '.join(who['address']), 130)
    contacts = clip('  ·  '.join(who['contacts']), 130)

    def draw(canvas, _document):
        canvas.saveState()
        base = HEIGHT - 24 * mm
        logo = who.get('logo')
        if logo:
            place(canvas, logo, MARGIN, base + 2 * mm, 62 * mm, 13 * mm, align='l')
        else:
            canvas.setFont(BOLD, 14)
            canvas.setFillColor(color)
            canvas.drawString(MARGIN, base + 5.5 * mm, clip(who['name'], 45))
        canvas.setFont(FONT, 8.5)
        canvas.setFillColor(SOFT)
        canvas.drawRightString(WIDTH - MARGIN, base + 6 * mm, clip(who['tagline'] or book['title'], 60))
        canvas.setStrokeColor(color)
        canvas.setLineWidth(1.4)
        canvas.line(MARGIN, base, WIDTH - MARGIN, base)
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(.6)
        canvas.line(MARGIN, 21 * mm, WIDTH - MARGIN, 21 * mm)
        canvas.setFont(BOLD, 8.5)
        canvas.setFillColor(INK)
        canvas.drawString(MARGIN, 16.5 * mm, clip(who['name'], 70))
        canvas.setFont(FONT, 7.5)
        canvas.setFillColor(SOFT)
        lines = [line for line in (address, contacts) if line]
        for number, line in enumerate(lines):
            canvas.drawString(MARGIN, 12.8 * mm - number * 3.6 * mm, line)
        canvas.drawRightString(WIDTH - MARGIN, 16.5 * mm, book['number'])
        canvas.restoreState()
    return draw


def spec_table(specs, styles):
    """Dua lajur bila banyak, dibaca ke bawah dulu. Tidak ada yang dibuang; sisanya bersambung ke halaman berikutnya."""
    pair = lambda row: [Paragraph(markup(clip(row[0], 90)), styles.key), Paragraph(markup(clip(row[1], 300)), styles.value)] if row else ['', '']
    if len(specs) > 7:
        half = (len(specs) + 1) // 2
        rows = [[*pair(specs[n]), '', *pair(specs[n + half] if n + half < len(specs) else None)] for n in range(half)]
        side = (INNER - 6 * mm) / 2
        table, spans = Table(rows, colWidths=[side * .5, side * .5, 6 * mm, side * .5, side * .5]), ((0, 1), (3, 4))
    else:
        table, spans = Table([pair(row) for row in specs], colWidths=[INNER * .38, INNER * .62]), ((0, 1),)
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
                               ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                               *(('LINEBELOW', (a, 0), (b, -1), .4, LINE) for a, b in spans)]))
    return table


def photo_block(item):
    photos = item['photos']
    if len(photos) == 1:
        return Picture(photos[0], INNER, 92 * mm, item['name'], pad=4 * mm)
    side = 44 * mm
    extras = photos[1:4]
    slots = max(2, len(extras))
    small = (92 * mm - (slots - 1) * GAP) / slots
    stack = []
    for photo in extras:
        stack += [Picture(photo, side, small, pad=1.5 * mm), Spacer(1, GAP)]
    table = Table([[Picture(photos[0], INNER - side - GAP, 92 * mm, item['name'], pad=4 * mm), stack[:-1]]], colWidths=[INNER - side, side])
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), *((edge, (0, 0), (-1, -1), 0) for edge in ('LEFTPADDING', 'RIGHTPADDING', 'TOPPADDING', 'BOTTOMPADDING'))]))
    return table


def sheets(book, styles):
    story = []
    for item in book['items']:
        if story:
            story.append(PageBreak())
        if item['category']:
            story.append(Paragraph(markup(clip(item['category'], 80).upper()), styles.kicker))
        story.append(Paragraph(markup(clip(item['name'], 160)), styles.title))
        if item['ident']:
            story.append(Paragraph(markup(clip(item['ident'], 120)), styles.ident))
        story.append(Spacer(1, 5 * mm))
        if item['photos']:
            story += [photo_block(item), Spacer(1, 6 * mm)]
        if item['price']:
            story += [Paragraph(markup(plain(item['price'])), styles.price), Paragraph(markup(plain(item['price_note'])), styles.note), Spacer(1, 4 * mm)]
        if item['text']:
            story += [Paragraph(markup(tidy(item['text'])), styles.body), Spacer(1, 4 * mm)]
        if item['specs']:
            story += [Paragraph(markup(book['labels']['specs']), styles.head), spec_table(item['specs'], styles)]
        if book['identity']['contacts']:
            story.append(Contact(book['labels']['contact'], book['identity']['contacts'], styles.color))
    return story


def opening(book, styles):
    story = [Paragraph(markup(clip(book['title'], 120)), styles.book)]
    if book['note']:
        story.append(Paragraph(markup(plain(book['note'])), styles.note))
    return [*story, Spacer(1, 4 * mm)]


def grid(book, styles):
    width, items = (INNER - 2 * GAP) / 3, book['items']
    rows = []
    for start in range(0, len(items), 3):
        cards = [Card(item, styles, width) for item in items[start:start + 3]]
        cards += [''] * (3 - len(cards))
        rows.append([cards[0], '', cards[1], '', cards[2]])
    table = Table(rows, colWidths=[width, GAP, width, GAP, width], rowHeights=[CARD + 3 * mm] * len(rows))
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), *((edge, (0, 0), (-1, -1), 0) for edge in ('LEFTPADDING', 'RIGHTPADDING', 'TOPPADDING', 'BOTTOMPADDING'))]))
    return [*opening(book, styles), table]


def listing(book, styles):
    priced = any(item['price'] for item in book['items'])
    head = ['', book['labels']['product'], book['labels']['specs'], *([book['labels']['price']] if priced else [])]
    rows = [[Paragraph(markup(text), styles.value) for text in head]]
    for item in book['items']:
        specs = [f'{clip(name, 60)}: {clip(value, 80)}' for name, value in item['specs'][:8]] or [clip(first_line(item['text']), 320)]
        row = [Picture(item['photos'][0] if item['photos'] else None, 24 * mm, 19 * mm, item['name'], pad=1 * mm),
               [Paragraph(markup(clip(item['name'], 140)), styles.value), Paragraph(markup(clip(item['ident'], 80)), styles.small)],
               [Paragraph(markup(line), styles.cell) for line in specs if line]]
        if priced:
            row.append([Paragraph(markup(plain(item['price'])), styles.cost), Paragraph(markup(plain(item['price_note'])), styles.small)])
        rows.append(row)
    widths = [27 * mm, 58 * mm, INNER - (118 if priced else 85) * mm, *([33 * mm] if priced else [])]
    table = Table(rows, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 6), ('TOPPADDING', (0, 0), (-1, -1), 5),
                               ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('LINEBELOW', (0, 0), (-1, 0), .9, styles.color), ('LINEBELOW', (0, 1), (-1, -1), .4, LINE)]))
    return [*opening(book, styles), table]


LAYOUTS = {'sheet': sheets, 'grid': grid, 'list': listing}


def render(book):
    glyphs()
    color, out = accent(book['identity'].get('color')), io.BytesIO()
    document = BaseDocTemplate(out, pagesize=A4, title=book['title'], author=book['identity']['name'])
    frame = Frame(MARGIN, BOTTOM, INNER, HEIGHT - TOP - BOTTOM, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    document.addPageTemplates(PageTemplate('main', [frame], onPage=frame_page(book, color)))
    document.build(LAYOUTS[book['layout']](book, Styles(color)), canvasmaker=Numbered)
    return out.getvalue()
