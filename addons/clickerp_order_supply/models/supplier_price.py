"""Satu baris harga pemasok memuat seluruh dasar pembeliannya: ongkir, asal barang, garansi, dan bukti penawarannya."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.addons.clickerp_roles.models.cost_privacy import COST_OPERATIONAL

UNITS = [('days', 'hari'), ('months', 'bulan'), ('years', 'tahun')]
STATES = [('open', 'Tanpa batas waktu'), ('later', 'Belum mulai'), ('valid', 'Berlaku'), ('soon', 'Segera berakhir'), ('past', 'Lewat')]
SOON, HISTORY = 30, 15


class SupplierEvidence(models.Model):
    _name = 'clickerp.supplier.evidence'
    _description = 'Bukti Penawaran Pemasok'
    _order = 'sequence, id'

    price_id = fields.Many2one('product.supplierinfo', 'Harga Pemasok', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='price_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    name = fields.Char('Nama', required=True)
    mimetype = fields.Char('Jenis Berkas')
    file = fields.Binary('Berkas', attachment=True, required=True)


class SupplierPrice(models.Model):
    _inherit = 'product.supplierinfo'

    # pengiriman
    ship_cost = fields.Float('Ongkos Kirim', digits='Product Price', groups=COST_OPERATIONAL, help='Ongkos mendatangkan barang dari pemasok ini, seperti yang tertulis di penawarannya.')
    ship_currency_id = fields.Many2one('res.currency', 'Mata Uang Ongkir', compute='_compute_ship_currency_id', store=True, readonly=False, help='Ekspedisi lokal biasanya rupiah walau barangnya dibeli dalam mata uang lain.')
    ship_by_id = fields.Many2one('clickerp.expedition', 'Kurir', ondelete='restrict', help='Dipilih dari daftar. Belum ada? Minta Manajer Penjualan atau Manajer Pembelian menambahkannya.')
    origin_country_id = fields.Many2one('res.country', 'Negara Asal', help='Dari mana barangnya dikirim.')
    origin_street = fields.Char('Alamat Asal')
    origin_street2 = fields.Char('Patokan Asal')
    origin_zip = fields.Char('Kode Pos Asal')
    origin_city = fields.Char('Kota Asal')
    origin_city_id = fields.Many2one('res.city', 'Kota Asal (master)')
    origin_state_id = fields.Many2one('res.country.state', 'Provinsi Asal')
    origin_district_id = fields.Many2one('clickerp.address.district', 'Kecamatan Asal')
    origin_subdistrict_id = fields.Many2one('clickerp.address.subdistrict', 'Kelurahan Asal')
    origin_rt = fields.Char('RT Asal')
    origin_rw = fields.Char('RW Asal')
    # garansi
    service_period = fields.Integer('Garansi Servis', help='Lama pemasok menanggung servis. 0 berarti tidak ada.')
    service_unit = fields.Selection(UNITS, 'Satuan Garansi Servis', default='months', required=True)
    replace_period = fields.Integer('Garansi Ganti Baru', help='Lama pemasok mengganti barangnya dengan yang baru. 0 berarti tidak ada.')
    replace_unit = fields.Selection(UNITS, 'Satuan Garansi Ganti', default='months', required=True)
    warranty_label = fields.Char('Garansi', compute='_compute_warranty_label')
    # bukti dan catatan
    evidence_ids = fields.One2many('clickerp.supplier.evidence', 'price_id', 'Bukti Penawaran', groups=COST_OPERATIONAL, copy=True)
    evidence_count = fields.Integer('Bukti', compute='_compute_evidence_count', compute_sudo=True)
    buy_note = fields.Text('Catatan Pembelian', groups=COST_OPERATIONAL)
    # keadaan dan riwayat
    price_state = fields.Selection(STATES, 'Keadaan', compute='_compute_price_state')
    order_line_ids = fields.Many2many('purchase.order.line', string='Riwayat Pembelian', compute='_compute_order_line_ids', groups=COST_OPERATIONAL)

    _ship_cost_positive = models.Constraint('CHECK(ship_cost >= 0)', 'Ongkos kirim tidak boleh minus.')
    _periods_positive = models.Constraint('CHECK(service_period >= 0 AND replace_period >= 0)', 'Lama garansi tidak boleh minus.')

    @api.depends('currency_id')
    def _compute_ship_currency_id(self):
        for price in self:
            price.ship_currency_id = price.ship_currency_id if price.ship_currency_id and price.ship_cost else price.currency_id

    @api.depends('service_period', 'service_unit', 'replace_period', 'replace_unit')
    def _compute_warranty_label(self):
        units = dict(UNITS)
        for price in self:
            parts = [(price.service_period, price.service_unit, self.env._('servis')), (price.replace_period, price.replace_unit, self.env._('ganti'))]
            price.warranty_label = ', '.join(f'{label} {period} {units[unit]}' for period, unit, label in parts if period) or False

    @api.depends('evidence_ids', 'pi_quotation_line_id')
    def _compute_evidence_count(self):
        """Yang bersumber dari kutipan ikut menghitung lampiran kutipannya."""
        quotes = self.pi_quotation_line_id.quotation_id
        counts = dict(self.env['ir.attachment']._read_group([('res_model', '=', quotes._name), ('res_id', 'in', quotes.ids), ('res_field', '=', False)], ['res_id'], ['__count'])) if quotes else {}
        for price in self:
            price.evidence_count = len(price.evidence_ids) + counts.get(price.pi_quotation_line_id.quotation_id.id, 0)

    @api.depends('date_start', 'date_end', 'company_id')
    def _compute_price_state(self):
        for price in self:
            today = (price.company_id or self.env.company)._clickerp_local_day()
            start, end = price.date_start, price.date_end
            price.price_state = 'past' if end and end < today else 'later' if start and start > today else 'soon' if end and end <= today + timedelta(days=SOON) else 'valid' if end else 'open'

    @api.depends('partner_id', 'product_tmpl_id')
    def _compute_order_line_ids(self):
        Line = self.env['purchase.order.line']
        readable = Line.has_access('read')
        for price in self:
            product, vendor = price.product_tmpl_id._origin or price.product_tmpl_id, price.partner_id.commercial_partner_id
            price.order_line_ids = Line.search([('product_id.product_tmpl_id', '=', product.id), ('partner_id', 'child_of', vendor.id), ('state', '=', 'purchase')], order='date_approve desc, id desc', limit=HISTORY) if readable and product.id and vendor else Line

    @api.constrains('evidence_ids')
    def _check_evidence_size(self):
        for price in self:
            if len(price.evidence_ids) > 30:
                raise ValidationError(self.env._('Satu harga pemasok paling banyak 30 bukti.'))

    def action_open_quotation(self):
        """Harga dari Kutipan Pemasok diubah dan dibuktikan di kutipannya."""
        self.ensure_one()
        quotation = self.pi_quotation_line_id.quotation_id
        return {'type': 'ir.actions.act_window', 'name': quotation.display_name, 'res_model': quotation._name, 'res_id': quotation.id, 'views': [(False, 'form')], 'target': 'current'}


class QuotationLine(models.Model):
    _inherit = 'pi.supplier.quotation.line'

    def _sync_supplierinfo(self):
        """Garansi yang tertulis di kutipan ikut ke harga belinya."""
        super()._sync_supplierinfo()
        for line in self.sudo().filtered(lambda line: line.supplierinfo_id and line.warranty_months):
            internal(line.supplierinfo_id).write({'service_period': line.warranty_months, 'service_unit': 'months'})
