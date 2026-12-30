import json

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_guide.navigation import guide_error

from ..lib.calculator import D, pct

SOURCES = [('stock_fifo', 'Stok (FIFO)'), ('stock_avg', 'Stok (rata-rata)'), ('supplier_info', 'Harga beli pemasok'),
           ('sourcing_quote', 'Kutipan pemasok'), ('manual', 'Isian Finance')]


class LandedCostSheet(models.Model):
    """Biaya mendarat per satuan untuk biaya yang TIDAK lewat Analisis Biaya Sourcing. Analisis Biaya yang disetujui Finance tetap
    sumber utama dan dibaca langsung oleh mesin; jangan disalin ke sini."""
    _name = 'pi.landed.cost.sheet'
    _description = 'Lembar Biaya Mendarat'
    _inherit = ['mail.thread', 'clickerp.smartfill.mixin']
    _order = 'effective_date desc, id desc'

    _zf_ui_tier = {'product_tmpl_id': 'primary', 'fob_unit': 'primary', 'source': 'primary', 'currency_id': 'secondary', 'effective_date': 'secondary',
                   'expires_at': 'secondary', 'base_fx_rate': 'secondary', 'fx_buffer_pct': 'secondary', 'freight_insurance': 'secondary',
                   'import_duty': 'secondary', 'qc_calibration': 'advanced', 'warranty_provision': 'advanced', 'source_ref': 'advanced'}
    _zf_draft_required = ['fob_unit']
    _zf_derived = {'fob_unit': 'biaya terakhir produk', 'base_fx_rate': 'tabel kurs', 'fx_buffer_pct': 'profil harga produk'}

    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, ondelete='cascade', index=True, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    company_currency_id = fields.Many2one(related='company_id.currency_id', string='Mata Uang Perusahaan')
    active = fields.Boolean(default=True, tracking=True)
    source = fields.Selection(SOURCES, 'Sumber', default='manual', required=True, tracking=True)
    source_ref = fields.Char('Bukti / Referensi', help='Mis. nomor invoice atau PIB.')
    currency_id = fields.Many2one('res.currency', 'Mata Uang Beli', required=True, default=lambda s: s.env.company.currency_id)
    fob_unit = fields.Monetary('Harga Beli / Satuan', tracking=True, help='Harga dari pemasok sebelum ongkos, per satuan produk.')
    base_fx_rate = fields.Float('Kurs Dasar', compute='_compute_base_fx_rate', store=True, readonly=False, digits=(16, 6), tracking=True,
                                help='1 unit mata uang beli = sekian mata uang perusahaan. Diisi dari tabel kurs; boleh diganti.')
    fx_buffer_pct = fields.Float('Penyangga Kurs %', compute='_compute_fx_buffer_pct', store=True, readonly=False, digits=(16, 4), tracking=True)
    freight_insurance = fields.Monetary('Freight & Asuransi', currency_field='company_currency_id', tracking=True)
    import_duty = fields.Monetary('Bea Masuk', currency_field='company_currency_id', tracking=True,
                                  help='Tidak termasuk PPN impor dan PPh 22 yang dapat dikreditkan.')
    qc_calibration = fields.Monetary('QC & Kalibrasi', currency_field='company_currency_id', tracking=True)
    warranty_provision = fields.Monetary('Cadangan Garansi', currency_field='company_currency_id', tracking=True)
    total_landed_cost = fields.Monetary('Total Biaya Mendarat / Satuan', currency_field='company_currency_id', compute='_compute_total', store=True)
    effective_date = fields.Date('Tanggal Efektif', default=lambda self: self.env['pi.pricing.service']._today(self.env.company), required=True, tracking=True,
                                 help='Umur biaya dihitung dari tanggal ini.')
    expires_at = fields.Date('Kedaluwarsa', tracking=True, help='Kosong = mengikuti batas umur pada profil harga.')
    note = fields.Text('Catatan')

    @api.depends('product_tmpl_id', 'effective_date')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.product_tmpl_id.name or ""} ({rec.effective_date or ""})'

    @api.depends('currency_id', 'effective_date', 'company_id')
    def _compute_base_fx_rate(self):
        Service = self.env['pi.pricing.service']
        for rec in self:
            rec.base_fx_rate = Service._rate(rec.currency_id, rec.company_id, rec.effective_date) or 0.0

    @api.depends('currency_id', 'product_tmpl_id', 'company_id')
    def _compute_fx_buffer_pct(self):
        for rec in self:
            foreign = rec.currency_id and rec.currency_id != rec.company_id.currency_id
            rec.fx_buffer_pct = self.env['pi.pricing.profile']._resolve(rec.product_tmpl_id, rec.company_id).fx_buffer_pct if foreign else 0.0

    def _parts(self):
        """(bagian bermata uang beli pada kurs dasar, bagian lokal) — Decimal."""
        self.ensure_one()
        local = D(self.freight_insurance) + D(self.import_duty) + D(self.qc_calibration) + D(self.warranty_provision)
        return D(self.fob_unit) * D(self.base_fx_rate), local

    @api.depends('fob_unit', 'base_fx_rate', 'fx_buffer_pct', 'freight_insurance', 'import_duty', 'qc_calibration', 'warranty_provision')
    def _compute_total(self):
        for rec in self:
            goods, local = rec._parts()
            rec.total_landed_cost = float(goods * (1 + pct(rec.fx_buffer_pct)) + local)

    @api.constrains('fob_unit', 'base_fx_rate', 'fx_buffer_pct', 'freight_insurance', 'import_duty', 'qc_calibration', 'warranty_provision',
                    'effective_date', 'expires_at')
    def _check_values(self):
        for rec in self:
            if min(rec.fob_unit, rec.fx_buffer_pct, rec.freight_insurance, rec.import_duty, rec.qc_calibration, rec.warranty_provision) < 0:
                raise ValidationError(self.env._('Komponen biaya tidak boleh negatif.'))
            if rec.fob_unit and rec.base_fx_rate <= 0:
                raise guide_error(self.env, self.env._('Kurs %s belum ada di tabel kurs. Isi "Kurs Dasar" atau lengkapi di Keuangan & Akuntansi ▸ Konfigurasi ▸ Mata Uang.',
                                                 rec.currency_id.name),
                                  'clickerp_currency_rate.action_feed_current', self.env._('Buka Mata Uang'), kind=ValidationError)
            if not rec.total_landed_cost:
                raise ValidationError(self.env._('Total biaya masih nol. Isi "Harga Beli / Satuan".'))
            if rec.expires_at and rec.expires_at < rec.effective_date:
                raise ValidationError(self.env._('Tanggal kedaluwarsa tidak boleh sebelum tanggal efektif.'))

    @api.onchange('product_tmpl_id')
    def _onchange_product(self):
        """Isian awal dari biaya yang sudah diketahui sistem; isian pengguna tidak ditimpa."""
        for rec in self:
            if not rec.product_tmpl_id or rec.fob_unit:
                continue
            found = self.env['pi.pricing.service']._find_cost(rec.product_tmpl_id._origin or rec.product_tmpl_id, rec.company_id, D(1))[0]
            if found:
                rec.currency_id = rec.company_id.currency_id
                rec.fob_unit = float(found['base'])
                rec.source = found['source'] if found['source'] in dict(SOURCES) else 'manual'
                rec.source_ref = found['ref']
                rec._zf_set_onchange_meta({'fob_unit': {'source': 'lookup', 'confidence': 'medium'}})

    def _zf_set_onchange_meta(self, meta):
        self.zf_meta = json.dumps(meta)

    # ------------------------------------------------------------------ perubahan biaya → hitung ulang baris inquiry terbuka
    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._refresh_inquiries()
        return records

    def write(self, vals):
        before = self.product_tmpl_id
        res = super().write(vals)
        if set(vals) - {'note', 'zf_meta', 'message_follower_ids', 'message_ids'}:
            self._refresh_inquiries(before)
        return res

    def unlink(self):
        products, companies = self.product_tmpl_id, self.company_id
        res = super().unlink()
        for company in companies:
            self.env['pi.pricing.service']._refresh_products(products, company)
        return res

    def _refresh_inquiries(self, products=None):
        for company in self.company_id:
            mine = self.filtered(lambda r: r.company_id == company).product_tmpl_id
            self.env['pi.pricing.service']._refresh_products(mine | products if products else mine, company)
