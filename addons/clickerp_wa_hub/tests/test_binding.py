"""Jenis dokumen yang ditambah admin, dan penawaran pemasok dari Sourcing."""
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, tagged

from .common import ENV, WaCase
from unittest.mock import patch


@tagged('post_install', '-at_install')
class TestBinding(WaCase):

    def setUp(self):
        super().setUp()
        self.Binding = self.env['clickerp.wa.model.binding']
        self.Admin = self.Binding.with_user(self.wa_admin)

    def _model(self, name):
        return self.env['ir.model']._get(name)

    def _payment_model(self):
        return next(m for m in ('purchase.order', 'account.payment', 'calendar.event') if self.Binding._is_selectable(m))

    def test_admin_adds_document_without_technical_name(self):
        name = self._payment_model()
        with Form(self.Admin) as form:
            form.model_id = self._model(name)
            self.assertTrue(form.name, 'Nama terisi sendiri')
            form.inbox_ids.add(self.inbox_cs)
        binding = form.record
        self.assertEqual((binding.res_model, binding.dispatch_mode), (name, 'dry_run'))
        self.assertTrue(binding.sudo().action_id.binding_model_id, 'Menu “Kirim WhatsApp” terpasang di Tindakan')
        self.assertIn(binding, self.inbox_cs.binding_ids)
        self.assertEqual(self.Binding._for_model(name), binding)
        self.assertNotIn(self._model(name), self.Binding.new({}).selectable_model_ids._origin)

    def test_new_document_never_starts_sending(self):
        binding = self.Admin.create({'model_id': self._model(self._payment_model()).id, 'dispatch_mode': 'auto_enabled'})
        self.assertEqual(binding.dispatch_mode, 'dry_run')

    def test_private_and_internal_documents_are_refused(self):
        offered = set(self.Binding.new({}).selectable_model_ids.mapped('model'))
        for name in ('res.users', 'res.partner.bank', 'mail.message', 'hr.employee', 'hr.applicant', 'clickerp.payroll.payslip', 'pi.cost.analysis', 'pi.price.override',
                     'pi.price.recommendation', 'pi.supplier.profile', 'clickerp.approval.request', 'payment.transaction', 'clickerp.wa.dispatch.log', 'account.move.line'):
            if name not in self.env:
                continue
            self.assertNotIn(name, offered)
            with self.assertRaises(ValidationError):
                self.Admin.create({'model_id': self._model(name).id})
            if name.startswith(('pi.', 'clickerp.approval')):
                self.assertFalse(self.Binding._for_model(name), f'{name} juga tidak boleh lewat “Dokumen Lain”')
        self.assertFalse([n for n in offered if n.startswith(('hr.', 'ir.', 'res.', 'pi.cost', 'pi.price'))])

    def test_staff_cannot_add_and_model_is_fixed(self):
        with self.assertRaises(AccessError):
            self.Binding.with_user(self.sales_a).create({'model_id': self._model(self._payment_model()).id})
        with self.assertRaises(ValidationError):
            self.Admin.create({'name': 'Tanpa model', 'res_model': 'hr.employee'})
        with self.assertRaises(ValidationError):
            self.bind_sale.with_user(self.wa_admin).write({'res_model': 'hr.employee'})

    def test_hr_document_only_from_hr_number(self):
        binding = self.Binding.search([('res_model', '=', 'hr.applicant')])
        if binding:
            with self.assertRaises(ValidationError):
                binding.inbox_ids = [(4, self.inbox_cs.id)]

    def test_public_url_alias(self):
        with patch.dict('os.environ', {**ENV, 'PUBLIC_BASE_URL': '', 'CLICKERP_PUBLIC_URL': 'https://alias.uji.test/'}):
            self.assertEqual(self.env['clickerp.wa.config']._public_url(), 'https://alias.uji.test')

    def test_supplier_quotation(self):
        if 'pi.supplier.quotation' not in self.env:
            self.skipTest('Modul Sourcing tidak terpasang')
        self.env['clickerp.wa.model.binding']._seed_conditional()
        binding = self.Binding._for_model('pi.supplier.quotation')
        self.assertEqual(binding.owner_field, 'owner_id')
        vendor = self.env['res.partner'].create({'name': 'Pemasok Uji', 'phone': '081255550001', 'supplier_rank': 1})
        quotation = self.env['pi.supplier.quotation'].create({
            'partner_id': vendor.id, 'supplier_reference': 'PNW-77', 'valid_until_date': '2030-01-31', 'notes': 'rahasia internal',
            'line_ids': [(0, 0, {'product_tmpl_id': self.product.product_tmpl_id.id, 'unit_price': 987654})]})
        data = self.env['clickerp.wa.adapter']._read(quotation)
        self.assertEqual((data['phone'], data['facts']['role'], data['facts']['validity']), ('+6281255550001', 'vendor', 'valid'))
        self.assertEqual(set(data['variables']), {'nama', 'dokumen', 'nomor', 'berlaku_sampai', 'barang', 'perusahaan', 'pengirim'})
        blob = ' '.join(map(str, data['variables'].values()))
        for secret in ('987', '700', 'rahasia', 'margin'):
            self.assertNotIn(secret, blob)
        ranked = self.env['clickerp.wa.template']._rank(binding, data['facts'])
        self.assertEqual(ranked[0][0], self.env.ref('clickerp_wa_hub.template_supplier_followup'))
        before = self.env['clickerp.wa.template'].search_count([])
        self.env['clickerp.wa.model.binding']._seed_conditional()
        self.assertEqual(self.env['clickerp.wa.template'].search_count([]), before, 'Aman diulang')
        quotation.write({'valid_from_date': '2020-01-01', 'valid_until_date': '2020-01-31'})
        expired = self.env['clickerp.wa.adapter']._read(quotation)
        self.assertEqual(self.env['clickerp.wa.template']._rank(binding, expired['facts'])[0][0], self.env.ref('clickerp_wa_hub.template_supplier_renew'))
