"""Memeriksa dan mengecilkan foto. Berkas aslinya tidak pernah diubah."""
import io
import re

from PIL import Image, ImageOps, WebPImagePlugin  # noqa: F401  (WebP didaftarkan dulu supaya dikenali)

FORMATS = {'JPEG': 'image/jpeg', 'PNG': 'image/png', 'WEBP': 'image/webp', 'GIF': 'image/gif'}
MAX_PIXELS = 50_000_000     # sama dengan batas gambar di seluruh sistem
SIDE = 1920
MARKER = re.compile(rb'\xff[^\x00\xd0-\xd7\xff]')      # penanda berikutnya di dalam data gambar


class BadPhoto(ValueError):
    """`code`: 'format' (bukan gambar yang dikenal), 'large' (terlalu besar), 'broken' (isinya rusak)."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def same(one, other):
    """Dua berkas yang isinya persis sama. Ukurannya dibandingkan dulu, supaya isinya jarang perlu dibaca."""
    return bool(one and other) and one.size == other.size and one.content == other.content


def whole(content, kind):
    """Berkasnya lengkap sampai akhir? Pembaca gambar di sini memaklumi berkas terpotong dan mengisi sisanya dengan abu-abu, padahal foto seperti itu tidak boleh sampai ke pelanggan."""
    if kind in ('JPEG', 'MPO'):
        place = 2
        while place + 4 <= len(content):        # ikuti penandanya; kamera sering menempelkan video atau data lain di belakang gambarnya
            mark = content[place + 1]
            if content[place] != 0xFF or mark == 0xD9:
                return mark == 0xD9
            if mark == 0xFF:
                place += 1
                continue
            place += 2 + int.from_bytes(content[place + 2:place + 4], 'big')
            if mark == 0xDA:
                after = MARKER.search(content, place)
                place = after.start() if after else len(content)
        return content[place:place + 2] == b'\xff\xd9'
    if kind == 'PNG':
        return b'IEND' in content[-4096:]
    return kind != 'WEBP' or int.from_bytes(content[4:8], 'little') + 8 <= len(content) + 1


def shrink(content, side=SIDE, quality=88, flat=False):
    """→ (isi, jenis). Muat dalam kotak `side`, posisi mengikuti kameranya. PNG tembus pandang tetap PNG, kecuali `flat`."""
    try:
        image = Image.open(io.BytesIO(content), formats=tuple(FORMATS))
    except Exception as error:  # noqa: BLE001 - pembaca gambar melempar banyak jenis galat
        raise BadPhoto('large' if isinstance(error, Image.DecompressionBombError) else 'format') from error
    if image.width * image.height > MAX_PIXELS:
        raise BadPhoto('large')
    if not whole(content, image.format):
        raise BadPhoto('broken')
    try:
        image.draft('RGB', (side, side))        # JPEG besar langsung dibaca pada ukuran yang lebih kecil
        image = ImageOps.exif_transpose(image)
        clear = image.mode in ('RGBA', 'LA', 'PA') or 'transparency' in image.info
        image = image.convert('RGBA' if clear else 'RGB')
        clear = clear and image.getchannel('A').getextrema()[0] < 255        # latar tembus pandang yang tidak dipakai
        image = image if clear else image.convert('RGB')
        image.thumbnail((side, side), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        if clear and not flat:
            image.save(out, 'PNG', optimize=True)
            return out.getvalue(), 'image/png'
        if clear:
            paper = Image.new('RGB', image.size, 'white')
            paper.paste(image, mask=image.getchannel('A'))
            image = paper
        image.save(out, 'JPEG', quality=quality, optimize=True)
        return out.getvalue(), 'image/jpeg'
    except Exception as error:  # noqa: BLE001
        raise BadPhoto('broken') from error
