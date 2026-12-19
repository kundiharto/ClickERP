"""Mengganti "Odoo" -> "ClickERP" pada terjemahan Indonesia (id.po) semua modul.
Dijalankan saat build image terhadap /opt/odoo (salinan, bukan submodule).

Aturan:
- msgid TIDAK diubah (supaya tetap cocok dengan string sumber, sehingga tetap aman saat inti diperbarui).
- Entri yang sudah punya msgstr: ganti pada msgstr. Entri belum diterjemahkan: msgstr = msgid yang sudah diganti.
- OdooBot -> ClickBot. Tautan <a ...odoo.com...>Odoo</a> -> teks polos "ClickERP".
- Entri hukum/komersial dibiarkan: Odoo S.A., Odoo.sh, Odoo Online, Odoo Enterprise, Odoo Apps, Odoo Studio.
Dapat dijalankan ulang (idempoten)."""
import re
import sys
from pathlib import Path

import polib

SKIP = re.compile(r'Odoo(?:\.sh|\s+S\.?A|\s+Online|\s+Enterprise|\s+Apps|\s+Studio|\s+Community|\s+Partner)', re.I)
ANCHOR = re.compile(r'<a\s[^>]*href="[^"]*odoo\.com[^"]*"[^>]*>\s*(?:<[^>]+>\s*)*Odoo\s*(?:</[^>]+>\s*)*</a>')
WORD = re.compile(r'\bOdoo(?!Bot)\b')


def brand(text):
    text = ANCHOR.sub('ClickERP', text)
    text = text.replace('OdooBot', 'ClickBot')
    return WORD.sub('ClickERP', text)


def main(root):
    changed = skipped = 0
    for path in sorted(Path(root).glob('**/i18n/id.po')):
        po = polib.pofile(str(path))
        dirty = False
        for e in po:
            if 'Odoo' not in e.msgid and 'Odoo' not in e.msgid_plural:
                continue
            if SKIP.search(e.msgid):
                skipped += 1
                continue
            if e.msgid_plural:
                for k in list(e.msgstr_plural):
                    src = e.msgstr_plural[k] or (e.msgid if k == 0 else e.msgid_plural)
                    e.msgstr_plural[k] = brand(src)
            else:
                e.msgstr = brand(e.msgstr or e.msgid)
            if 'fuzzy' in e.flags:
                e.flags.remove('fuzzy')
            dirty = True
            changed += 1
        if dirty:
            po.save(str(path))
    print(f'rebrand_po: {changed} entri diganti, {skipped} dilewati')


main(sys.argv[1] if len(sys.argv) > 1 else '/opt/odoo')
