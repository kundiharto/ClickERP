from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models.ai_provider import ScriptedProvider

from .test_digitize import PNG, extraction
from .test_zero_friction import NO_AI, TEXT


@tagged('post_install', '-at_install', 'clickerp_invoice_ai', 'zf3')
class TestReadConfidence(TransactionCase):
    """Tiap isian hasil baca membawa asal dan keyakinan; yang perlu dicek disebut namanya (ZF-003)."""

    def setUp(self):
        super().setUp()
        self.env.ref('base.IDR').active = True
        self.env.company.clickerp_digitize_mode = 'manual'
        self.env['res.partner'].create({'name': 'PT Pemasok Digital', 'vat': '012345678999000'})
        self.env['account.tax'].create({'name': 'PPN 11% ZF3', 'amount': 11, 'amount_type': 'percent', 'type_tax_use': 'purchase'})

    def _bill(self):
        m = self.env['account.move'].create({'move_type': 'in_invoice'})
        self.env['ir.attachment'].create({'name': 'tagihan.png', 'raw': PNG, 'mimetype': 'image/png', 'res_model': 'account.move', 'res_id': m.id})
        return m

    def _run(self, move, answer):
        with patch(NO_AI, return_value=ScriptedProvider([answer])):
            move.action_clickerp_digitize()

    def test_ai_reading(self):
        m = self._bill()
        self._run(m, extraction())
        meta = m._clickerp_read_meta()
        self.assertEqual(meta['partner_id'], {'source': 'lookup', 'confidence': 'high'})
        self.assertEqual(meta['ref'], {'source': 'ai', 'confidence': 'medium'})
        self.assertIn('Nomor tagihan', m.clickerp_check_fields)
        self.assertNotIn('Vendor', m.clickerp_check_fields)
        self.assertFalse(m.clickerp_needs_review, 'keyakinan sedang tidak boleh menghentikan posting otomatis yang sudah berjalan')

    def test_vendor_by_name_needs_a_look(self):
        m = self._bill()
        self._run(m, extraction(vendor_tax_id=''))
        self.assertEqual(m._clickerp_read_meta()['partner_id']['confidence'], 'medium')
        self.assertIn('Vendor', m.clickerp_check_fields)

    def test_changed_by_hand_is_no_longer_listed(self):
        m = self._bill()
        self._run(m, extraction())
        m.ref = 'INV-DIPERBAIKI'
        self.assertNotIn('Nomor tagihan', m.clickerp_check_fields or '')

    def test_reading_without_ai(self):
        m = self.env['account.move'].create({'move_type': 'in_invoice'})
        self.env['ir.attachment'].create({'name': 't.pdf', 'raw': b'%PDF-1.4 x', 'mimetype': 'application/pdf', 'res_model': 'account.move', 'res_id': m.id})
        with patch(NO_AI, return_value=None), patch.object(type(m), '_clickerp_pdf_text', return_value=TEXT):
            m.action_clickerp_digitize()
        self.assertEqual(m._clickerp_read_meta()['ref']['source'], 'rule')
