import importlib.util
import json

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools.misc import file_path

from odoo.addons.clickerp_pi_pricing.tests.common import M, PricingCommon

SALESMAN = 'sales_team.group_sale_salesman'
SIGNATURE = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='


class RevisionCommon(PricingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.seller = new_test_user(cls.env, 'revisi_sales', f'base.group_user,{SALESMAN},clickerp_pi_core.group_pi_sales', email='revisi_sales@example.com')
        cls.other = new_test_user(cls.env, 'revisi_lain', f'base.group_user,{SALESMAN}', email='revisi_lain@example.com')
        cls.partner.email = 'pelanggan@example.com'
        cls.term30 = cls.env.ref('account.account_payment_term_30days')

    def setUp(self):
        super().setUp()
        self.product = self.make_product('Mesin Uji Revisi', list_price=20 * M, taxes_id=[(5, 0, 0)])
        self.extra = self.make_product('Kabel Uji Revisi', list_price=1 * M, taxes_id=[(5, 0, 0)])
        self.sheet(self.product, cost=8 * M)
        self.sheet(self.extra, cost=0.1 * M)
        self.order = self.env['sale.order'].with_user(self.seller).create({'partner_id': self.partner.id, 'require_signature': True, 'order_line': [
            Command.create({'product_id': self.product.product_variant_id.id, 'price_unit': 20 * M, 'product_uom_qty': 2})]})
        self.line = self.order.order_line

    def send(self, order=None):
        (order or self.order).with_user(self.seller).action_quotation_sent()

    def diff(self, old, new):
        return self.env['clickerp.quotation.compare'].create({'order_id': old.order_id.id, 'old_id': old.id, 'new_id': new.id}).result_html


@tagged('post_install', '-at_install', 'clickerp_quotation')
class TestRevision(RevisionCommon):

    def test_01_every_sent_version_is_kept(self):
        self.assertFalse(self.order.version_ids, 'draf belum menjadi versi')
        self.send()
        first = self.order.version_ids
        self.assertEqual((first.revision, first.amount_total, first.sent_by, first.is_latest), (0, 40 * M, self.seller, True))
        name = self.order.name
        for number in (1, 2, 3):
            self.order.action_quote_revise()
            self.assertEqual((self.order.state, self.order.quote_revision, self.order.quote_revising), ('draft', number, True))
            self.line.price_unit = (20 - number) * M
            self.send()
        self.assertEqual(self.order.name, name)
        versions = self.order.version_ids.sorted('revision')
        self.assertEqual(versions.mapped('revision'), [0, 1, 2, 3])
        self.assertEqual(versions.mapped('amount_total'), [40 * M, 38 * M, 36 * M, 34 * M])
        self.assertEqual(versions.mapped('is_latest'), [False, False, False, True])
        self.assertFalse(self.order.quote_revising)

    def test_02_sent_content_is_locked(self):
        self.send()
        other = self.env['res.partner'].create({'name': 'Pelanggan Lain'})
        for change in (lambda: self.line.write({'price_unit': 1}), lambda: self.line.write({'product_uom_qty': 5}), lambda: self.line.unlink(),
                       lambda: self.order.write({'payment_term_id': self.term30.id}), lambda: self.order.write({'partner_id': other.id}),
                       lambda: self.order.write({'prepayment_percent': 0.1}), lambda: self.line.write({'tax_ids': [Command.clear(), Command.create({'name': 'x', 'amount': 1})]}),
                       lambda: self.order.write({'order_line': [Command.create({'product_id': self.extra.product_variant_id.id})]})):
            with self.assertRaisesRegex(UserError, 'Buat Revisi'):
                change()
        self.order.write({'client_order_ref': 'PO-7', 'validity_date': fields.Date.add(fields.Date.today(), days=60)})
        self.line.write({'price_unit': self.line.price_unit, 'tax_ids': [Command.set(self.line.tax_ids.ids)]})
        self.order.action_confirm()
        self.assertEqual(self.order.state, 'sale')

    def test_03_versions_cannot_be_changed(self):
        self.send()
        version = self.order.version_ids
        for user in (self.seller, self.env.ref('base.user_admin')):
            with self.assertRaises(AccessError):
                version.with_user(user).write({'amount_total': 1})
            with self.assertRaises(AccessError):
                version.line_ids.with_user(user).write({'price_unit': 1})
            with self.assertRaises(AccessError):
                version.with_user(user).unlink()
            with self.assertRaises(AccessError):
                self.env['clickerp.quotation.version'].with_user(user).create({'order_id': self.order.id})
        with self.assertRaises(AccessError):
            self.order.write({'quote_revision': 0})
        self.order.action_quote_revise()
        with self.assertRaisesRegex(UserError, 'riwayatnya'):
            self.order.sudo().unlink()

    def test_04_compare(self):
        self.send()
        self.order.action_quote_revise()
        self.line.write({'price_unit': 18 * M, 'product_uom_qty': 3})
        self.order.write({'payment_term_id': self.term30.id, 'quote_revision_note': 'Minta tempo',
                          'order_line': [Command.create({'product_id': self.extra.product_variant_id.id, 'price_unit': 1 * M})]})
        now = self.env['clickerp.quotation.compare'].with_user(self.seller).browse(self.order.action_compare_versions()['res_id'])
        self.assertIn('Isi sekarang', now.result_html)
        self.assertIn(self.term30.name, now.result_html)
        self.send()
        old, new = self.order.version_ids.sorted('revision')
        self.assertEqual(new.revision_note, 'Minta tempo')
        html = self.diff(old, new)
        for text in (self.term30.name, 'Berubah', 'Ditambah', 'Kabel Uji Revisi', 'Harga satuan', 'Jumlah'):
            self.assertIn(text, html)
        self.assertIn('Berubah', new.change_html)
        self.assertFalse(old.change_html)
        self.order.action_quote_revise()
        self.order.order_line[-1].unlink()
        self.send()
        self.assertIn('Dihapus', self.order.version_ids.sorted('revision')[-1].change_html)

    def test_05_same_content_has_no_difference(self):
        self.send()
        self.order.action_quote_revise()
        self.order.action_quote_cancel_revision()
        self.assertEqual((self.order.state, self.order.quote_revision, len(self.order.version_ids)), ('sent', 0, 1))
        self.order.action_quote_revise()
        self.line.price_unit = 19 * M
        with self.assertRaisesRegex(UserError, 'sudah berbeda'):
            self.order.action_quote_cancel_revision()

    def test_06_reopened_cancelled_quotation_is_a_revision(self):
        self.send()
        self.order.action_cancel()
        self.order.action_draft()
        self.assertEqual(self.order.quote_revision, 1)
        draft = self.order.copy()
        self.assertFalse(draft.version_ids or draft.quote_revision)
        draft.action_cancel()
        draft.action_draft()
        self.assertFalse(draft.quote_revision, 'belum pernah dikirim')

    def test_07_discount_uses_the_same_path(self):
        self.send()
        wizard = self.env['clickerp.quotation.discount.wizard'].with_user(self.seller).browse(self.order.action_request_discount()['res_id'])
        wizard.line_ids.write({'discount': 5, 'target_price': 19 * M})
        wizard.action_submit()
        self.assertEqual((self.order.state, self.order.quote_revision, self.order.discount_ids.revision), ('draft', 1, 1))
        self.send()
        old, new = self.order.version_ids.sorted('revision')
        self.assertEqual((old.amount_total, new.amount_total), (40 * M, 38 * M))

    def test_08_expired_validity_is_extended(self):
        self.order.validity_date = fields.Date.subtract(fields.Date.today(), days=1)
        self.send()
        self.order.action_quote_revise()
        self.assertGreaterEqual(self.order.validity_date, fields.Date.today())
        self.assertLess(self.order.version_ids.validity_date, fields.Date.today())

    def test_09_no_cost_in_history(self):
        self.send()
        self.assertFalse({'purchase_price', 'margin', 'margin_percent', 'cost', 'floor_price'} & (
            set(self.env['clickerp.quotation.version']._fields) | set(self.env['clickerp.quotation.version.line']._fields)))
        self.assertTrue(self.order.version_ids.with_user(self.seller).line_ids.read())
        with self.assertRaises(AccessError):
            self.order.version_ids.with_user(self.other).check_access('read')

    def test_10_created_or_written_as_sent(self):
        order = self.env['sale.order'].with_user(self.seller).create({'partner_id': self.partner.id, 'state': 'sent', 'order_line': [
            Command.create({'product_id': self.product.product_variant_id.id, 'price_unit': 20 * M})]})
        self.assertEqual(len(order.version_ids), 1)
        low = float(self.calc(self.product)['floor_price']) * 0.5
        with self.assertRaisesRegex(UserError, 'di bawah batas'):
            self.env['sale.order'].with_user(self.seller).create({'partner_id': self.partner.id, 'state': 'sent', 'order_line': [
                Command.create({'product_id': self.product.product_variant_id.id, 'price_unit': low})]})
        with self.assertRaisesRegex(UserError, 'di bawah batas'):
            self.order.write({'state': 'sent', 'order_line': [Command.update(self.line.id, {'price_unit': low})]})

    def test_11_old_payment_does_not_confirm(self):
        provider = self.env['payment.provider'].sudo().search([], limit=1)
        method = self.env['payment.method'].sudo().search([], limit=1)
        if not (provider and method):
            self.skipTest('belum ada cara bayar di database ini')
        self.order.prepayment_percent = 0.5
        self.send()
        make = lambda ref: self.env['payment.transaction'].sudo().create({
            'provider_id': provider.id, 'payment_method_id': method.id, 'reference': ref, 'amount': 40 * M, 'currency_id': self.order.currency_id.id,
            'partner_id': self.partner.id, 'sale_order_ids': [Command.set(self.order.ids)]}).with_context(payment_safe_write=True)
        old = make('uji-lama')
        self.order.action_quote_revise()
        old.state = 'done'
        self.assertFalse(old._check_amount_and_confirm_order())
        self.assertEqual(self.order.state, 'draft')
        self.send()
        self.assertFalse(old._check_amount_and_confirm_order(), 'dibayar untuk versi lama')
        with self.assertRaisesRegex(UserError, 'sudah membayar'):
            self.order.action_quote_revise()
        new = make('uji-baru')
        new.state = 'done'
        self.assertTrue(new._check_amount_and_confirm_order())
        self.assertEqual(self.order.state, 'sale')

    def test_13_history_cannot_be_sidestepped(self):
        """Batal, ubah, lalu tandai terkirim lagi: isinya tidak boleh berbeda dari versi yang tersimpan."""
        self.send()
        self.order.action_cancel()
        self.line.price_unit = 15 * M
        with self.assertRaisesRegex(UserError, 'sudah berbeda'):
            self.order.write({'state': 'sent'})
        self.order.action_draft()
        self.send()
        self.assertEqual(self.order.version_ids.sorted('revision').mapped('amount_total'), [40 * M, 30 * M])

    def test_14_existing_sent_quotation_gets_a_first_version(self):
        self.send()
        self.env.cr.execute('DELETE FROM clickerp_quotation_version WHERE order_id = %s', [self.order.id])
        self.env.invalidate_all()
        path = file_path('clickerp_quotation/migrations/20.0.0.5.0/post-migrate.py')
        spec = importlib.util.spec_from_file_location('migrasi_revisi', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.migrate(self.env.cr, '20.0.0.4.0')
        self.env.invalidate_all()
        self.assertEqual((self.order.version_ids.amount_total, self.order.version_ids.sent_at), (40 * M, False))

    def test_12_letter_shows_down_payment(self):
        self.order.partner_id.lang = 'id_ID'
        self.order.prepayment_percent = 0.3
        html = self.env['ir.actions.report']._render_qweb_html('sale.report_saleorder', self.order.ids)[0].decode()
        self.assertIn('Uang Muka', html)
        self.assertIn('30%', html)


@tagged('post_install', '-at_install', 'clickerp_quotation')
class TestRevisionPortal(RevisionCommon, HttpCase):

    def _page(self):
        return self.url_open(self.order.sudo().get_portal_url())

    def _sign(self, version):
        url = self.order.sudo().get_portal_url(suffix='/accept', query_string=f'&quote_version={version}')
        response = self.url_open(url, data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': {'name': 'Pelanggan', 'signature': SIGNATURE}}),
                                 headers={'Content-Type': 'application/json'})
        return response.json().get('result') or {}

    def test_20_customer_signs_only_the_latest(self):
        self.assertIn('error', self._sign(0), 'draf yang belum dikirim tidak dapat ditandatangani')
        self.send()
        self.assertIn('quote_version=0', self._page().text)
        self.order.action_quote_revise()
        self.line.price_unit = 12_345_678
        page = self._page().text
        self.assertIn('sedang diperbarui', page)
        self.assertNotIn('12,345,678', page.replace('.', ','))
        self.assertIn('sedang diperbarui', self.url_open(self.order.sudo().get_portal_url(report_type='pdf')).text)
        self.assertIn('sedang diperbarui', self._sign(0)['error'])
        self.line.price_unit = 19 * M
        self.send()
        self.assertIn('sudah diperbarui', self._sign(0)['error'])
        self.assertEqual(self.order.state, 'sent')
        self.assertFalse(self.order.signature)
        self.assertTrue(self._sign(1).get('force_refresh'))
        self.order.invalidate_recordset()
        self.assertEqual(self.order.state, 'sale')

    def _pay(self, version):
        url = self.order.sudo().get_portal_url(suffix='/transaction', query_string=f'&quote_version={version}')
        return self.url_open(url, data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': {'access_token': self.order.sudo().access_token}}),
                             headers={'Content-Type': 'application/json'}).text

    def test_21_customer_pays_only_the_latest(self):
        self.order.prepayment_percent = 0.5
        self.send()
        self.order.action_quote_revise()
        self.assertIn('sedang diperbarui', self._pay(0))
        self.send()
        self.assertIn('sudah diperbarui', self._pay(0))
        self.assertNotIn('diperbarui', self._pay(1))
        self.assertFalse(self.order.sudo().transaction_ids)
