from lxml import etree

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'clickerp_brand')
class TestViewText(TransactionCase):

    def test_core_name_not_in_placeholders(self):
        for model in ('res.partner', 'res.company'):
            for lang in ('en_US', 'id_ID'):
                arch = etree.fromstring(self.env[model].with_context(lang=lang).get_view(view_type='form')['arch'])
                texts = arch.xpath('//@placeholder | //@string | //@title')
                self.assertFalse([t for t in texts if 'odoo' in t.lower()], (model, lang))
        self.assertTrue([t for t in arch.xpath('//@placeholder') if 'contoh.com' in t])
