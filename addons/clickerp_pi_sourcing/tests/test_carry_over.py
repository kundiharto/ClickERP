"""ZF-019: estafet Discovery → Kutipan → Analisis Biaya → Versi tanpa mengetik ulang."""
from datetime import timedelta

from odoo.tests import tagged

from .common import SourcingCommon


@tagged('post_install', '-at_install', 'clickerp_pi_sourcing')
class TestSourcingCarryOver(SourcingCommon):

    def _attach(self, record, name='datasheet.pdf'):
        return self.env['ir.attachment'].create({'name': name, 'raw': b'datasheet', 'res_model': record._name, 'res_id': record.id})

    def _names(self, record):
        return self.env['ir.attachment'].sudo().search([('res_model', '=', record._name), ('res_id', '=', record.id)]).mapped('name')

    def _discovery(self):
        product = self.make_product('Alat Kandidat')
        discovery = self.env['pi.discovery.request'].with_user(self.buyer).create({'requirement_summary': 'Detektor gas portabel\nIP65'})
        option = self.env['pi.discovery.option'].with_user(self.buyer).create(
            {'discovery_id': discovery.id, 'product_tmpl_id': product.id})
        return discovery, option, product

    def test_discovery_receives_inquiry_attachments(self):
        inquiry = self.env['pi.inquiry'].with_user(self.sales).create(
            {'origin': 'customer', 'partner_id': self.partner.id, 'line_ids': [(0, 0, {'name': 'Barang sulit dicari'})]}) \
            if 'pi.inquiry' in self.env else None
        if inquiry is None:
            self.skipTest('modul Inquiry tidak terpasang')
        self._attach(inquiry, 'tor.pdf')
        inquiry.line_ids.with_user(self.sales).action_request_discovery()
        origin = self.env['pi.discovery.origin'].sudo().search([('res_model', '=', 'pi.inquiry.line'), ('res_id', '=', inquiry.line_ids.id)])
        self.assertEqual(self._names(origin.discovery_id), ['tor.pdf'])

    def test_quotation_from_candidate_is_prefilled_and_linked(self):
        _discovery, option, product = self._discovery()
        context = option.action_create_quotation()['context']
        self.assertEqual(context['default_line_ids'][0][2]['product_tmpl_id'], product.id)
        self.assertEqual(context['default_line_ids'][0][2]['description_supplier'], 'Detektor gas portabel')
        quotation = self.env['pi.supplier.quotation'].with_user(self.buyer).with_context(context).create({
            'partner_id': self.supplier.id, 'valid_until_date': self.today + timedelta(days=30),
            'line_ids': [(0, 0, {**context['default_line_ids'][0][2], 'unit_price': 10.0})]})
        self.assertEqual(option.quotation_line_id, quotation.line_ids)

    def test_analysis_from_quotation_line(self):
        quotation = self.make_quotation(verify=False, lines=[
            {'product_tmpl_id': self.make_product('Sensor A').id, 'unit_price': 10.0, 'moq': 5.0}])
        self._attach(quotation, 'penawaran.pdf')
        line = quotation.line_ids.with_user(self.buyer)
        action = line.action_create_analysis()
        analysis = self.env['pi.cost.analysis'].browse(action['res_id'])
        self.assertEqual((analysis.quotation_line_id, analysis.qty), (quotation.line_ids, 5.0))
        self.assertEqual(analysis.valid_until_date, quotation.valid_until_date)
        self.assertEqual(self._names(analysis), ['penawaran.pdf'])
        self.assertEqual(line.action_create_analysis()['res_id'], analysis.id, 'klik dua kali tidak membuat analisis kembar')
        self.assertEqual(self._names(analysis), ['penawaran.pdf'])

    def test_wizard_needs_only_price_and_leaks_no_supplier_file(self):
        quotation = self.make_quotation(verify=True, days=45)
        self._attach(quotation, 'harga_pemasok.pdf')
        analysis = self.approved_analysis(quotation=quotation)
        Wizard = self.env['pi.cost.to.version'].with_user(self.buyer).with_context(default_analysis_id=analysis.id)
        defaults = Wizard.default_get(['valid_until_date', 'warranty_months'])
        self.assertEqual(defaults['valid_until_date'], quotation.valid_until_date)
        self.assertEqual(defaults['warranty_months'], 12)
        analysis_until = self.today + timedelta(days=20)
        self.env.cr.execute('UPDATE pi_cost_analysis SET valid_until_date = %s WHERE id = %s', [analysis_until, analysis.id])
        analysis.invalidate_recordset(['valid_until_date'])
        self.assertEqual(Wizard.default_get(['valid_until_date'])['valid_until_date'], analysis_until, 'batas tersempit')
        version = self.env['pi.offer.version'].browse(Wizard.create({'selling_price': 500.0}).action_create()['res_id'])
        self.assertEqual(version.valid_until_date, analysis_until)
        self.assertEqual(version.warranty_months, 12)
        self.assertFalse(self._names(version), 'berkas harga beli tidak boleh ikut ke versi yang dibaca Penjualan')
