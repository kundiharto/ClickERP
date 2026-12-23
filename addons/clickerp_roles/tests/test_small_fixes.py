from odoo.tests import TransactionCase, tagged

from odoo.addons.clickerp_roles.models.core_translation import translate_segments


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestSmallFixes(TransactionCase):

    def test_physical_inventory_filter(self):
        """Staf gudang tanpa tugas hitung melihat semua stok; yang punya tugas tetap melihat tugasnya dulu."""
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Gudang Uji', 'login': 'gudang_uji_hitung', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref('stock.group_stock_user').id])]})
        Quant = self.env['stock.quant'].with_user(user)
        self.assertNotIn('search_default_my_count', Quant.action_view_inventory()['context'])
        product = self.env['product.product'].create({'name': 'Barang Hitung Uji', 'is_storable': True})
        location = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1).lot_stock_id
        self.env['stock.quant'].create({'product_id': product.id, 'location_id': location.id, 'inventory_quantity': 3, 'user_id': user.id})
        self.assertTrue(Quant.action_view_inventory()['context']['search_default_my_count'])

    def test_translate_segments_keeps_markup(self):
        html = '<p title="Dear">Dear <t t-out="object.name">Dear Budi</t>,<br/> Best regards,</p>'
        self.assertEqual(translate_segments(html, {'Dear': 'Yth.', 'Best regards,': 'Salam hormat,'}),
                         '<p title="Dear">Yth. <t t-out="object.name">Dear Budi</t>,<br/> Salam hormat,</p>')

    def test_core_labels_in_indonesian(self):
        self.env['res.lang']._activate_lang('id_ID')
        view = self.env.ref('account.view_account_payment_register_form')
        template = self.env.ref('purchase.email_template_edi_purchase')
        custom = self.env.ref('purchase.email_template_edi_purchase_done')
        custom.with_context(lang='id_ID').body_html = '<p>Teks milik perusahaan</p>'
        memo = self.env['ir.model.fields']._get('account.payment', 'memo')
        self.env.cr.execute("UPDATE ir_model_fields SET field_description = '{\"en_US\": \"Memo\"}' WHERE id = %s", [memo.id])
        self.env.invalidate_all()
        self.env['ir.module.module']._clickerp_complete_translations()
        self.assertEqual([memo.with_context(lang=lang).field_description for lang in ('en_US', 'id_ID')], ['Memo', 'Catatan'])
        self.assertNotIn('Create Payment', view.with_context(lang='id_ID').arch_db)
        self.assertIn('Create Payment', view.with_context(lang='en_US').arch_db)
        self.assertIn('Terlampir permintaan penawaran', str(template.with_context(lang='id_ID').body_html))
        self.assertIn('Here is in attachment', str(template.with_context(lang='en_US').body_html))
        self.assertIn('Teks milik perusahaan', str(custom.with_context(lang='id_ID').body_html), 'templat yang sudah diubah tidak ditimpa')
