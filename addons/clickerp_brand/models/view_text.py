import re

from odoo import api, models

SITE = re.compile(r'(?<![\w.-])((?:https?://)?(?:www\.)?)odoo\.com\b')
# Nama produk dan perusahaan pihak lain tetap apa adanya
NAME = re.compile(r'\bOdoo\b(?!\s+(?:S\.?A|Online|Enterprise|Apps|Studio|Community)|\.)')
ATTRIBUTES = ('placeholder', 'string', 'title', 'help', 'confirm')


class Base(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """Contoh isian dan label bawaan memakai nama ClickERP, di layar mana pun."""
        arch, view = super()._get_view(view_id, view_type, **options)
        for node in arch.xpath('//*[%s]' % ' or '.join("contains(@%s, 'doo')" % name for name in ATTRIBUTES)):
            for name in ATTRIBUTES:
                text = node.get(name)
                if text:
                    node.set(name, NAME.sub('ClickERP', SITE.sub(r'\1contoh.com', text)))
        return arch, view
