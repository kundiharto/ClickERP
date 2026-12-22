import re
from pathlib import Path

from odoo.tests import TransactionCase, tagged

# Odoo 20 tidak lagi memuat Font Awesome: ikon memakai class "oi" + data-icon.
IKON_LAMA = re.compile(r"""\bfa-[a-z]|class=["']fa\b""")


@tagged('post_install', '-at_install')
class TestIkon(TransactionCase):

    def test_tidak_ada_ikon_font_awesome(self):
        addons = Path(__file__).resolve().parents[2]
        temuan = [
            '%s:%d' % (path.relative_to(addons), nomor)
            for path in addons.glob('clickerp_*/**/*')
            if path.suffix in ('.xml', '.js')
            for nomor, baris in enumerate(path.read_text().splitlines(), 1)
            if IKON_LAMA.search(baris)
        ]
        self.assertFalse(temuan, "Ikon Font Awesome tidak tampil di Odoo 20: %s" % ', '.join(temuan))
