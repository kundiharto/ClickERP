import base64
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import Form, tagged

from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.addons.clickerp_wa_hub.tests.common import WaCase

PDF = b'%PDF-1.4 brosur uji'


@tagged('post_install', '-at_install', 'clickerp_quotation')
class TestBrochure(WaCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner.email = 'sinar@example.com'
        cls.folder = cls.env.ref('clickerp_pi_creative.folder_pi_creative')
        cls.kind = cls.env.ref('clickerp_pi_creative.asset_type_brochure')
        cls.product_b = cls._product('Gilingan Kopi')
        cls.service = cls._product('Jasa Pasang', type='service')
        cls.order = cls._quote(cls.product, cls.product_b, cls.service)

    @classmethod
    def _product(cls, name, **vals):
        return cls.env['product.product'].create({'name': name, 'type': 'consu', 'list_price': 1000, 'taxes_id': [(5, 0, 0)], **vals})

    @classmethod
    def _quote(cls, *products):
        return cls.env['sale.order'].create({'partner_id': cls.partner.id, 'user_id': cls.sales_a.id,
                                             'order_line': [(0, 0, {'product_id': p.id}) for p in products]})

    def _brochure(self, *products, name='Brosur Kopi', state='approved', content=PDF, **vals):
        document = internal(self.env['clickerp.documents.document']).create({
            'name': name, 'folder_id': self.folder.id, 'pi_asset_type_id': self.kind.id, 'datas': base64.b64encode(content).decode(),
            'pi_product_ids': [(6, 0, [p.product_tmpl_id.id for p in products])]})
        internal(document).write({'pi_creative_state': state, 'pi_approved_at': fields.Datetime.now(), **vals})
        return document

    def _reasons(self, order=None):
        return {p.name: why for p, why in (order or self.order)._quotation_brochures()[1]}

    def _mail(self, order, **context):
        action = order.with_user(self.sales_a).with_context(**context).action_quotation_send()
        return Form(self.env['mail.compose.message'].with_user(self.sales_a).with_context(action['context']))

    # ------------------------------------------------------------------ pemilihan
    def test_01_only_fit_brochures(self):
        self.assertEqual(self._reasons(), {'Mesin Kopi': 'belum ada brosur', 'Gilingan Kopi': 'belum ada brosur'}, 'jasa tidak diperiksa')
        document = self._brochure(self.product, state='draft')
        self.assertEqual(self._reasons()['Mesin Kopi'], 'brosur belum disetujui')
        internal(document).write({'pi_creative_state': 'approved'})
        self.assertNotIn('Mesin Kopi', self._reasons())
        yesterday = fields.Date.today() - timedelta(days=2)
        for vals, reason in (({'pi_spec_stale': True}, 'spesifikasi berubah, brosur perlu diperiksa'), ({'pi_usage_until': yesterday}, 'hak guna brosur berakhir')):
            internal(document).write({'pi_spec_stale': False, 'pi_usage_until': False, **vals})
            self.assertEqual(self._reasons()['Mesin Kopi'], reason)
        internal(document).write({'pi_usage_until': False, 'pi_creative_state': 'retired'})
        self.assertEqual(self._reasons()['Mesin Kopi'], 'belum ada brosur')

    def test_02_series_once_and_newest_wins(self):
        self._brochure(self.product, name='Lama', pi_approved_at='2020-01-01 00:00:00')
        series = self._brochure(self.product, self.product_b, name='Seri')
        found, missing = self.order._quotation_brochures()
        self.assertEqual([d for d, _p in found], [series])
        self.assertEqual(len(found[0][1]), 2)
        self.assertFalse(missing)

    def test_03_wrong_file_type_and_other_company(self):
        self._brochure(self.product, name='Palsu.pdf', content=b'<html><script>1</script></html>')
        self.assertEqual(self._reasons()['Mesin Kopi'], 'brosur bukan PDF atau gambar')
        other = self.env['res.company'].create({'name': 'Perusahaan Lain'})
        internal(self._brochure(self.product_b)).write({'company_id': other.id})
        self.assertEqual(self._reasons()['Gilingan Kopi'], 'belum ada brosur')

    # ------------------------------------------------------------------ email
    def test_10_email_attaches_brochure_after_the_quotation(self):
        self._brochure(self.product)
        composer = self._mail(self.order).save()
        self.assertIn('Brosur Kopi.pdf', composer.attachment_ids.mapped('name'))
        self.assertGreaterEqual(len(composer.attachment_ids), 2, 'PDF penawaran tetap ada')
        self.assertEqual(composer.brochure_note, 'Tanpa brosur: Gilingan Kopi (belum ada brosur).')
        composer.action_send_mail()
        message = self.order.message_ids.filtered(lambda m: 'Brosur Kopi.pdf' in m.attachment_ids.mapped('name'))
        self.assertEqual(message.attachment_ids.filtered(lambda a: a.name == 'Brosur Kopi.pdf').raw.content, PDF)

    def test_11_no_brochure_for_proforma_and_confirmed(self):
        self._brochure(self.product)
        self.assertNotIn('Brosur Kopi.pdf', self._mail(self.order, proforma=True).save().attachment_ids.mapped('name'))
        self.order.action_confirm()
        composer = self._mail(self.order).save()
        self.assertNotIn('Brosur Kopi.pdf', composer.attachment_ids.mapped('name'))
        self.assertFalse(composer.brochure_note)

    # ------------------------------------------------------------------ WhatsApp
    def _two(self):
        self._brochure(self.product, name='Brosur A')
        self._brochure(self.product_b, name='Brosur B')

    def test_20_each_brochure_is_its_own_message(self):
        self._two()
        wizard = self._composer(self.order, self.sales_a)
        self.assertEqual(len(wizard.brochure_ids), 2)
        wizard.include_pdf = False
        wizard.action_send()
        wizard.action_send()
        self.assertEqual(len(self._logs(self.order)), 3, 'klik dua kali tidak menggandakan pesan')
        self._work()
        sends = [c['body'] for c in self.omni.sends]
        self.assertEqual([s.get('media', {}).get('filename') for s in sends], [None, 'Brosur A.pdf', 'Brosur B.pdf'])
        self.assertEqual(sends[1]['text'], 'Brosur Mesin Kopi')
        self.assertEqual(self.order.state, 'draft')

    def test_21_unticked_or_no_longer_approved_is_left_out(self):
        self._two()
        wizard = self._composer(self.order, self.sales_a)
        wizard.include_pdf = False
        wizard.brochure_ids.filtered(lambda b: b.name == 'Brosur A').selected = False
        document = self.env['clickerp.documents.document'].browse(wizard.brochure_ids.filtered('selected').document_id)
        internal(document).write({'pi_creative_state': 'retired'})
        wizard.action_send()
        self.assertEqual(len(self._logs(self.order)), 1)

    def test_22_foreign_document_is_ignored(self):
        self._two()
        foreign = self._brochure(self._product('Barang Lain'), name='Rahasia')
        wizard = self._composer(self.order, self.sales_a)
        wizard.include_pdf = False
        wizard.brochure_ids[0].document_id = foreign.id
        wizard.action_send()
        self.assertNotIn('Rahasia', ''.join(self._logs(self.order).mapped(lambda l: l.attachments_snapshot_json or '')))

    def test_23_brochures_wait_for_the_quotation(self):
        self._two()
        wizard = self._composer(self.order, self.sales_a)
        wizard.include_pdf = False
        wizard.action_send()
        main = self._logs(self.order).filtered(lambda l: not l.parent_id)
        self.assertTrue(main.child_ids[0]._hold_until())
        main._apply_status('accepted')
        self.assertFalse(main.child_ids[0]._hold_until())

    def test_24_cancelled_or_failed_quotation_stops_brochures(self):
        self._two()
        for action in (lambda log: log.with_user(self.sales_a).action_cancel(), lambda log: log._apply_status('failed')):
            wizard = self._composer(self.order, self.sales_a)
            wizard.include_pdf = False
            wizard.action_send()
            main = self._logs(self.order).filtered(lambda l: not l.parent_id)[:1]
            children = main.child_ids
            action(main)
            self.env['clickerp.wa.outbox.event'].search([('dispatch_id', '=', main.id)])._close('cancelled')
            self._work()
            self.assertEqual(set(children.mapped('state')), {'cancelled'})
        self.assertFalse(self.omni.sends)

    def test_25_official_template_sends_no_brochure(self):
        self._two()
        wizard = self._composer(self.order, self.sales_a)
        state = {**wizard._analyse(), 'channel_mode': 'official'}
        with patch.object(type(wizard), '_deliver', side_effect=AssertionError('tidak boleh terkirim')):
            wizard._deliver_companions(state, self.env['clickerp.wa.dispatch.log'])

    def test_26_without_public_address_only_a_note(self):
        self._two()
        with patch.dict('os.environ', {'PUBLIC_BASE_URL': ''}):
            wizard = self._composer(self.order, self.sales_a)
            self.assertFalse(wizard.brochure_ids)
            self.assertIn('PUBLIC_BASE_URL', wizard.brochure_note)
