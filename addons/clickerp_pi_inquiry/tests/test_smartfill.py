from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.tests.common import PiCommon

WA = """Selamat siang, saya Budi dari PT Maju Jaya Abadi.
Mohon penawaran:
1. Anemometer 0-60 m/s IP65 x 5 pcs
2. Pompa air 2 unit
3. Genset 50 kVA silent
Hubungi 0812-3456-7890 / budi@majujaya.co.id
Terima kasih"""


@tagged('post_install', '-at_install', 'clickerp_pi_inquiry')
class TestInquirySmartFill(PiCommon):
    """Jalur cepat: tempel pesan WA/email → data peminta + baris kebutuhan, dengan sorotan keyakinan rendah dan tanpa menimpa isian manual."""

    def setUp(self):
        super().setUp()
        self.svc = self.env['clickerp.smartfill.service']
        self.inq = self.env['pi.inquiry'].with_user(self.sales).create({'origin': 'customer', 'customer_name': 'Awal Manual'})

    def test_parse_profile_returns_contract_and_low_rows(self):
        res = self.svc.with_user(self.sales).parse_text('pi.inquiry', WA)
        names = {r['cells']['name']['value']: r for r in res['rows']}
        self.assertEqual(set(names), {'Anemometer 0-60 m/s IP65', 'Pompa air', 'Genset 50 kVA silent'})
        self.assertFalse(names['Anemometer 0-60 m/s IP65']['low'])
        self.assertTrue(names['Genset 50 kVA silent']['low'])        # jumlah tak ditemukan → sorot
        self.assertEqual(res['fields']['email_from']['value'], 'budi@majujaya.co.id')
        self.assertEqual(res['fields']['phone']['value'], '+6281234567890')
        self.assertEqual(names['Anemometer 0-60 m/s IP65']['cells']['uom_id']['source'], 'lookup')
        self.assertFalse(res['ai_used'])
        for key in ('email_from', 'phone'):
            self.assertEqual(set(res['fields'][key]) & {'value', 'source', 'confidence'}, {'value', 'source', 'confidence'})
        self.assertNotIn('email', ' '.join(r['raw'] for r in res['rows']))   # baris kontak tidak jadi kebutuhan

    def test_apply_creates_lines_with_meta_and_keeps_manual_fields(self):
        res = self.svc.parse_text('pi.inquiry', WA)
        fields_ = {k: v for k, v in res['fields'].items() if k in ('email_from', 'phone', 'customer_name')}
        out = self.inq.smartfill_apply('pi.inquiry', {'fields': fields_, 'rows': res['rows'], 'source_text': WA})
        self.assertEqual(out['created'], 3)
        import base64  # noqa: PLC0415
        self.inq.smartfill_apply('pi.inquiry', {'attachments': [{'name': 'foto.png', 'mimetype': 'image/png', 'data': base64.b64encode(b'\x89PNG....').decode()}]})
        self.assertEqual(self.env['ir.attachment'].search_count([('res_model', '=', 'pi.inquiry'), ('res_id', '=', self.inq.id), ('name', '=', 'foto.png')]), 1)
        self.inq.smartfill_apply('pi.inquiry', {'applied_meta': {'phone': {'source': 'rule', 'confidence': 'low'}, 'zzz': {'source': 'x', 'confidence': 'high'}}})
        self.assertEqual(self.inq._zf_meta()['phone']['confidence'], 'low')   # meta dari klien dicatat setelah divalidasi
        self.assertNotIn('zzz', self.inq._zf_meta())
        self.inq.write({'phone': None})
        self.assertEqual(out['low'], 1)
        self.assertEqual(self.inq.customer_name, 'Awal Manual')       # tidak ditimpa diam-diam
        self.assertEqual(self.inq.email_from, 'budi@majujaya.co.id')   # yang kosong terisi
        self.assertEqual(self.inq._zf_meta()['email_from']['source'], 'rule')
        self.assertTrue(any(c['field'] == 'customer_name' for c in out['conflicts']))
        genset = self.inq.line_ids.filtered(lambda l: l.name.startswith('Genset'))
        self.assertGreaterEqual(genset.zf_low_count, 1)
        pump = self.inq.line_ids.filtered(lambda l: l.name == 'Pompa air')
        self.assertEqual(pump.qty, 2.0)
        self.assertEqual(pump.zf_low_count, 0)
        self.assertIn('Teks asli', ' '.join(self.inq.message_ids.mapped('body')))   # jejak teks asli
        # mengubah isian secara manual menghapus sorotan
        genset.write({'qty': 3.0})
        self.assertNotIn('qty', genset._zf_meta())             # jumlah diubah manual → sorotan jumlah hilang
        self.assertIn('name', genset._zf_meta())               # nama belum disentuh → tetap ditandai

    def test_apply_rejects_forged_payload(self):
        with self.assertRaises(UserError):
            self.inq.smartfill_apply('pi.inquiry', {'rows': [{'cells': {'name': {'value': 'X', 'source': 'magic', 'confidence': 'high'}}}]})

    def test_closed_inquiry_refuses_paste(self):
        self.inq.action_cancel()
        with self.assertRaises(UserError):
            self.inq.smartfill_apply('pi.inquiry', {'rows': [{'cells': {'name': {'value': 'X', 'source': 'rule', 'confidence': 'high'}}}]})

    def test_existing_partner_is_looked_up_not_duplicated(self):
        self.partner.write({'email': 'beli@pelangganuji.co.id'})
        res = self.svc.parse_text('pi.inquiry', 'Dari: beli@pelangganuji.co.id\nBearing 6204 10 pcs')
        self.assertEqual(res['fields']['partner_id']['value'], self.partner.id)
        self.assertEqual(res['fields']['partner_id']['source'], 'lookup')
        self.assertNotIn('customer_name', res['fields'])

    def test_domain_match_is_only_a_guess(self):
        """Domain email yang sama belum tentu pelanggan yang sama: nama barunya tetap ditawarkan sebagai pilihan lain."""
        other = self.env['res.partner'].create({'name': 'CV Tetangga Serumpun', 'is_company': True, 'email': 'info@contoh-latihan.test'})
        res = self.svc.parse_text('pi.inquiry', 'Saya Rani dari PT Contoh Latihan\nrani@contoh-latihan.test\nBearing 6204 10 pcs')['fields']
        self.assertEqual((res['partner_id']['value'], res['partner_id']['confidence']), (other.id, 'low'))
        self.assertEqual(res['customer_name']['value'], 'PT Contoh Latihan')
        self.assertEqual(res['customer_name']['alternative'], 'partner_id')

    def test_same_name_is_not_a_guess(self):
        """Nama yang persis sama tetap dianggap pelanggan itu, supaya tidak dibuatkan kontak kedua."""
        known = self.env['res.partner'].create({'name': 'PT Contoh Latihan', 'is_company': True})
        text = 'Saya Rani dari PT Contoh Latihan\nBearing 6204 10 pcs'
        res = self.svc.parse_text('pi.inquiry', text)['fields']
        self.assertEqual((res['partner_id']['value'], res['partner_id']['confidence']), (known.id, 'medium'))
        self.assertNotIn('customer_name', res)

        self.env['res.partner'].with_context(skip_dedupe=True).create({'name': 'PT Contoh Latihan', 'is_company': True})
        res = self.svc.parse_text('pi.inquiry', text)['fields']
        self.assertEqual(res['partner_id']['confidence'], 'low', 'dua kontak bernama sama: pengguna yang memilih')
        self.assertIn('customer_name', res)

    def test_similar_name_is_only_a_guess(self):
        self.env['res.partner'].create({'name': 'PT Contoh Latihan Mandiri', 'is_company': True})
        res = self.svc.parse_text('pi.inquiry', 'Saya Rani dari PT Contoh Latihan\nBearing 6204 10 pcs')['fields']
        self.assertEqual(res['partner_id']['confidence'], 'low')
        self.assertEqual(res['customer_name']['value'], 'PT Contoh Latihan')

    def test_internal_profile_has_only_lines(self):
        res = self.svc.parse_text('pi.inquiry.lines', WA)
        self.assertEqual(res['fields'], {})
        self.assertEqual(len(res['rows']), 3)

    def test_preset_apply_and_save_on_inquiry(self):
        channel = self.env['pi.inquiry.channel'].search([], limit=1)
        self.inq.write({'channel_id': channel.id, 'location': 'Cikarang', 'priority': '1'})
        self.inq.action_zf_save_preset()
        other = self.env['pi.inquiry'].with_user(self.sales).create({'origin': 'customer', 'customer_name': 'Lain Lagi'})
        other.action_zf_apply_preset()
        self.assertEqual(other.location, 'Cikarang')
        self.assertEqual(other.priority, '1')
        self.assertEqual(other.channel_id, channel)

    def test_ai_cannot_write_through_smartfill(self):
        from odoo.addons.clickerp_ai.models.ai_tools import METHOD_WHITELIST, WRITE_DENIED_MODELS  # noqa: PLC0415
        # jalur paste ada di sisi pengguna (smartfill_apply lewat tombol "Terapkan"); AI tidak boleh memanggilnya atau menulis model PI
        self.assertIn('pi.offer', WRITE_DENIED_MODELS)
        for model, methods in METHOD_WHITELIST.items():
            self.assertNotIn('smartfill_apply', methods, model)
            self.assertNotIn('action_duplicate_modify', methods, model)
