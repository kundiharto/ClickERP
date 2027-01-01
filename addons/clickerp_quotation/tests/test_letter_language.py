import re

from lxml import html

from odoo.tests import tagged

from ..lib.letter import WORDS, amount_in_words, in_english
from ..models.layout import SUBJECTS
from .test_quotation import QuotationCase

# Label yang dulu selalu berbahasa Inggris, dan padanannya.
ENGLISH = ('Sales Quotation', 'Invoice address:', 'Quote Date', 'Quote No.', 'Valid Until', 'Your Reference', 'Salesperson', 'Phone', 'Description', 'Stock Status', 'Qty',
           'WTY', 'Unit Price', 'Disc.%', 'Taxes', 'Amount', 'Total Without Taxes', 'Remarks', 'Payment', 'Down Payment', 'Bank Information', 'General Conditions')
INDONESIAN = ('Penawaran Harga', 'Alamat penagihan:', 'Tanggal Penawaran', 'No. Penawaran', 'Berlaku Sampai', 'Referensi Anda', 'Telepon', 'Uraian', 'Status Stok', 'Jumlah',
              'Garansi', 'Harga Satuan', 'Diskon %', 'Pajak', 'Total Sebelum Pajak', 'Terbilang:', 'Catatan', 'Pembayaran', 'Uang Muka', 'Informasi Rekening', 'Syarat dan Ketentuan')


@tagged('post_install', '-at_install', 'clickerp_quotation')
class TestLetterLanguage(QuotationCase):
    """Bahasa surat mengikuti pelanggannya, tanpa langkah tambahan bagi sales."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for lang in ('id_ID', 'en_US'):
            cls.env['res.lang']._activate_lang(lang)
        cls.env.ref('base.IDR').active = True
        cls.partner.lang = 'id_ID'
        term = cls.env['account.payment.term'].create({'name': 'Tempo 30', 'note': '<p>30 days net</p>'})
        term.update_field_translations('note', {'id_ID': {'30 days net': 'Tempo 30 hari'}})
        cls.env['clickerp.sales.profile'].search([('user_id', '=', cls.sales.id)]).unlink()
        cls.env['clickerp.sales.profile'].create({'user_id': cls.sales.id, 'phone': '0811-000'})
        pricelist = cls.env['product.pricelist'].create({'name': 'Rupiah Uji', 'currency_id': cls.env.ref('base.IDR').id})
        cls.letter = cls.env['sale.order'].create({
            'partner_id': cls.partner.id, 'user_id': cls.sales.id, 'pricelist_id': pricelist.id, 'date_order': '2026-12-23 03:00:00', 'validity_date': '2027-05-31',
            'client_order_ref': 'REF-7', 'payment_term_id': term.id, 'prepayment_percent': 0.5,
            'order_line': [(0, 0, {'product_id': cls.product.id, 'product_uom_qty': 2, 'price_unit': 1000000, 'discount': 10})]})

    def words(self, order=None, report='sale.report_saleorder'):
        """Teks yang terbaca, satu bagian per simpul; supaya “Jumlah” tidak lolos hanya karena ada di dalam kalimat lain."""
        page = html.fromstring(self._html(order or self.letter, report))
        return [text for node in page.xpath("//*[contains(@class, 'ck_quote')]//text()") if (text := re.sub(r'\s+', ' ', node).strip())]

    def test_same_labels_in_both_languages(self):
        self.assertEqual(WORDS['id'].keys(), WORDS['en'].keys())

    def test_known_phrases_in_english(self):
        cases = {'Ready': 'Ready', 'Indent': 'Indent', 'Ready 2, sisanya Indent': 'Ready 2, balance Indent', 'Indent 1 hari': 'Indent 1 day', 'Indent 2-3 minggu': 'Indent 2-3 weeks',
                 'Ready 2.5, sisanya Indent 3 bulan': 'Ready 2.5, balance Indent 3 months', '12 bln': '12 months', '2 tahun': '2 years', False: '',
                 'Indent 5 hari dari Jepang': 'Indent 5 hari dari Jepang', '12 bulan suku cadang': '12 bulan suku cadang'}
        for text, english in cases.items():
            self.assertEqual(in_english(text), english)

    def test_indonesian_customer(self):
        words = self.words()
        self.assertFalse([label for label in INDONESIAN if label not in words])
        self.assertFalse([label for label in ENGLISH if label in words])
        text = ' '.join(words)
        for part in ('23 Des 2026', '31 Mei 2027', 'Tempo 30 hari', 'Indent 60 hari', '12 bln', 'rupiah'):
            self.assertIn(part, text)

    def test_english_customer(self):
        self.partner.lang = 'en_US'
        words = self.words()
        self.assertFalse([label for label in ENGLISH if label not in words])
        self.assertFalse([label for label in INDONESIAN if label in words])
        text = ' '.join(words)
        for part in ('23 Dec 2026', '31 May 2027', '30 days net', 'Indent 60 days', '12 months'):
            self.assertIn(part, text)
        for part in ('hari', 'bln', 'Mei', 'Terbilang'):
            self.assertNotIn(part, text)
        self.assertIn('In Words:', words)
        self.assertRegex(text, 'In Words: one million, eight hundred thousand rupiah')

    def test_english_letter_while_english_is_not_activated(self):
        """Server Indonesia biasanya hanya mengaktifkan satu bahasa; suratnya tidak boleh setengah-setengah."""
        self.env.ref('base.lang_en').active = False
        self.layout.language = 'en'
        text = ' '.join(self.words())
        for part in ('31 May 2027', '30 days net', 'Indent 60 days', 'one million, eight hundred thousand rupiah'):
            self.assertIn(part, text)

    def test_amount_in_words(self):
        self.assertEqual(amount_in_words(12.5, 'en', 'us dollar'), 'twelve us dollar and 50/100')
        self.assertEqual(amount_in_words(12.5, 'id', 'rupiah'), 'dua belas rupiah lima puluh sen')

    def test_customer_without_language_or_with_another(self):
        self.partner.lang = False
        self.assertIn('Penawaran Harga', self.words())
        self.env['res.lang']._activate_lang('fr_FR')
        self.partner.lang = 'fr_FR'
        self.assertIn('Sales Quotation', self.words())

    def test_partly_ready_in_english(self):
        self.partner.lang = 'en_US'
        line = self.letter.order_line
        line.quote_stock_status = 'Ready 2, sisanya Indent 10 hari kerja'
        self.assertIn('Ready 2, balance Indent 10 working days', ' '.join(self.words()))
        line.quote_stock_status = 'Ready di gudang pemasok'
        self.assertIn('Ready di gudang pemasok', ' '.join(self.words()), 'kalimat sales sendiri tidak diterjemahkan')
        self.assertEqual(line.quote_stock_status, 'Ready di gudang pemasok')

    def test_other_titles(self):
        for lang, proforma, order in (('id_ID', 'Faktur Proforma', 'Pesanan Penjualan'), ('en_US', 'Pro Forma Invoice', 'Sales Order')):
            self.partner.lang = lang
            letter = self.letter.copy()
            self.assertIn(proforma, self.words(letter, 'sale.report_saleorder_pro_forma'))
            letter.sudo().state = 'sale'
            self.assertIn(order, self.words(letter))

    def test_company_can_fix_one_language(self):
        self.layout.language = 'en'
        self.assertIn('Sales Quotation', self.words())
        self.partner.lang = 'en_US'
        self.layout.language = 'id'
        self.assertIn('Penawaran Harga', self.words())

    def test_english_terms_of_the_company(self):
        self.layout.write({'general_conditions_en': 'Condition one'})
        self.layout.remark_ids.write({'name_en': 'Delivery', 'text_en': 'Ex works'})
        text = ' '.join(self.words())
        self.assertIn('Ketentuan satu', text)
        self.assertNotIn('Condition one', text)
        self.partner.lang = 'en_US'
        text = ' '.join(self.words())
        for part in ('Condition one', 'Delivery', 'Ex works'):
            self.assertIn(part, text)
        for part in ('Ketentuan satu', '50% di muka'):
            self.assertNotIn(part, text)
        self.layout.write({'general_conditions_en': False})
        self.layout.remark_ids.write({'name_en': False, 'text_en': False})
        text = ' '.join(self.words())
        self.assertIn('Ketentuan satu', text, 'tanpa versi Inggris, yang dicetak tetap yang ada')
        self.assertIn('50% di muka', text)

    # ------------------------------------------------------------------ judul email umum
    def subject(self, template, order=None):
        order = order or self.letter
        return self.env.ref(template)._render_field('subject', order.ids, compute_lang=True)[order.id]

    def test_email_subject(self):
        for xmlid, (core, _subject) in SUBJECTS.items():
            self.env.ref(xmlid).update_field_translations('subject', {'en_US': core[0], 'id_ID': core[-1]})
        self.env['clickerp.quotation.layout']._name_email_subjects()
        name, company = self.letter.name, self.company.name
        self.assertEqual(self.subject('sale.email_template_edi_sale'), f'Penawaran {name} dari {company} (REF-7)')
        self.assertEqual(self.subject('sale.email_template_proforma'), f'Faktur Proforma {name} dari {company}')
        self.partner.lang = 'en_US'
        self.assertEqual(self.subject('sale.email_template_edi_sale'), f'{company} Quotation {name} (REF-7)', 'judul Inggrisnya tidak ikut berubah')
        self.partner.lang = 'id_ID'
        self.letter.sudo().state = 'sale'
        self.assertEqual(self.subject('sale.email_template_edi_sale'), f'Pesanan {name} dari {company} (REF-7)')
        self.assertEqual(self.subject('sale.mail_template_sale_confirmation'), f'Pesanan {name} dari {company} (REF-7)')

    def test_english_subject_survives_while_english_is_not_activated(self):
        template, (core, _subject) = self.env.ref('sale.email_template_edi_sale'), SUBJECTS['sale.email_template_edi_sale']
        template.update_field_translations('subject', {'en_US': core[0], 'id_ID': core[0]})
        self.env['res.users'].search([('lang', '=', 'en_US')]).lang = 'id_ID'
        self.env.ref('base.lang_en').active = False
        self.env['clickerp.quotation.layout']._name_email_subjects()
        self.assertIn('Penawaran', template.with_context(lang='id_ID').subject)
        self.assertEqual(template.with_context(lang='en_US').subject, core[0])

    def test_own_subject_is_kept(self):
        template = self.env.ref('sale.email_template_edi_sale').with_context(lang='id_ID')
        template.subject = 'Judul kami {{ object.name }}'
        self.env['clickerp.quotation.layout']._name_email_subjects()
        self.assertEqual(template.subject, 'Judul kami {{ object.name }}')
