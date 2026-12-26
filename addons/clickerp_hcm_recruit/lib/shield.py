"""Pengaman bantuan AI: berkas diperiksa, data pribadi dibuang, dan isi dokumen dipagari supaya tidak terbaca sebagai perintah. Tanpa kerangka, supaya mudah diuji."""
import io
import re
import secrets

MAX_BYTES, MAX_PAGES, MAX_CHARS = 5 * 1024 * 1024, 10, 12000
MASKS = [(re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+'), '[email]'), (re.compile(r'https?://\S+|www\.\S+|linkedin\.com/\S+', re.I), '[tautan]'), (re.compile(r'\b\d{16}\b'), '[nomor identitas]'),
         (re.compile(r'(?<!\w)(?:\+?62|0)[\s-]?\d{2,4}(?:[\s.-]?\d{2,4}){2,3}(?!\w)'), '[telepon]'), (re.compile(r'\b\d{2}\.\d{3}\.\d{3}\.\d-\d{3}\.\d{3}\b'), '[nomor pajak]'),
         (re.compile(r'(?im)^.*\b(?:tanggal lahir|tempat[,/ ]*(?:dan )?tanggal lahir|ttl|date of birth|agama|religion|status (?:pernikahan|perkawinan)|marital status|jenis kelamin|gender|alamat|address|nik|no\.? ktp|suku)\b.*$'), '[data pribadi]')]


class Refused(Exception):
    pass


def read_document(name, raw):
    """→ teks. Hanya PDF dan teks biasa, diperiksa dari isinya, bukan dari nama berkasnya."""
    if not raw:
        raise Refused('Berkasnya kosong.')
    if len(raw) > MAX_BYTES:
        raise Refused('Berkasnya lebih dari 5 MB.')
    if raw[:5] == b'%PDF-':
        from odoo.tools.pdf import PdfReader  # noqa: PLC0415
        try:
            pages = PdfReader(io.BytesIO(raw), strict=False).pages
            count = len(pages)
            text = '' if count > MAX_PAGES else '\n'.join(page.extract_text() or '' for page in pages)
        except Exception as exc:  # noqa: BLE001 - berkas rusak dari luar bisa gagal dengan cara apa pun
            raise Refused('PDF-nya tidak bisa dibaca.') from exc
        if count > MAX_PAGES:
            raise Refused(f'PDF-nya lebih dari {MAX_PAGES} halaman.')
    elif (name or '').lower().endswith('.txt') and b'\x00' not in raw:
        text = raw.decode('utf-8', 'replace')
    else:
        raise Refused('Hanya PDF atau teks yang bisa dibaca.')
    if len(text.strip()) < 40:
        raise Refused('Tidak ada tulisan yang terbaca. Kemungkinan hasil pindaian.')
    return text


def minimize(text, names=()):
    """Membuang yang tidak dibutuhkan untuk menilai pekerjaan: nama, kontak, nomor identitas, dan keterangan pribadi."""
    for pattern, replacement in MASKS:
        text = pattern.sub(replacement, text)
    for word in {part for name in names if name for part in re.findall(r'\w{3,}', name)}:
        text = re.sub(rf'\b{re.escape(word)}\b', '[nama]', text, flags=re.I)
    return re.sub(r'\n{3,}', '\n\n', text)[:MAX_CHARS]


def fence(text):
    """→ (isi berpagar, penanda). Penandanya acak, jadi dokumen tidak bisa menutup pagarnya sendiri."""
    mark = f'DOKUMEN-{secrets.token_hex(6)}'
    return f'<{mark}>\n{text}\n</{mark}>', mark


def clean(data, shape):
    """Hanya kunci yang diminta, dengan bentuk dan panjang yang diminta. Sisanya dibuang, termasuk skor dan keputusan."""
    out = {}
    for key, kind in shape.items():
        value = (data or {}).get(key) if isinstance(data, dict) else None
        if kind == 'text':
            out[key] = value.strip()[:3000] if isinstance(value, str) else ''
        else:
            out[key] = [item.strip()[:400] for item in value if isinstance(item, str) and item.strip()][:12] if isinstance(value, list) else []
    return out
