from lxml import etree

from odoo.tests import tagged

from .common import WaCase


@tagged('post_install', '-at_install', 'clickerp_wa_hub')
class TestUi(WaCase):

    def test_buttons_on_documents(self):
        for model, view in (('sale.order', 'sale.view_order_form'), ('account.move', 'account.view_move_form')):
            arch = self.env[model].get_view(self.env.ref(view).id, 'form')['arch']
            self.assertIn('action_wa_compose', arch)
            self.assertIn('action_wa_history', arch)

    def test_no_new_required_field(self):
        """0 field wajib baru di dokumen bisnis."""
        mixin = self.env['clickerp.wa.mixin']
        for model in ('sale.order', 'account.move'):
            added = [f for f in self.env[model]._fields.values() if f._module == 'clickerp_wa_hub' or f.name in mixin._fields and f.name.startswith('wa_')]
            self.assertFalse([f.name for f in added if f.required])

    def test_badge(self):
        self._send(self.order_a, self.sales_a)
        self.assertEqual(self.order_a.with_user(self.sales_a).wa_message_count, 1)

    def test_kanban_cards_have_no_nested_views(self):
        """Peramban mengurai isi tampilan bersarang di kartu sebagai kolom kartu itu sendiri, lalu seluruh layar gagal terbuka."""
        for name in ('view_wa_history_form',):
            arch = etree.fromstring(self.env.ref(f'clickerp_wa_hub.{name}').arch)
            self.assertFalse(arch.xpath('//kanban//field[kanban or list or form]'), name)
