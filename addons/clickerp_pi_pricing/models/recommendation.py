from odoo import api, fields, models
from odoo.exceptions import AccessError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

COST = 'clickerp_pi_core.group_pi_cost'
CONFIDENCE = [('high', 'Tinggi'), ('medium', 'Sedang'), ('low', 'Rendah')]
PRICE_SOURCES = [('recommended', 'Rekomendasi'), ('list', 'Daftar'), ('floor', 'Lantai'), ('manual', 'Manual'), ('approved', 'Harga Disetujui')]
PRICING_STATUS = [('none', 'Belum Ada Produk'), ('ready', 'Siap'), ('check_cost', 'Cek HPP'), ('pending_sourcing', 'Menunggu Sourcing'),
                  ('below_floor_pending_approval', 'Perlu Persetujuan'), ('approved_override', 'Override Disetujui'),
                  ('config_error', 'Periksa Aturan Harga')]
OUTCOMES = [('open', 'Berjalan'), ('won', 'Menang'), ('lost', 'Kalah'), ('cancelled', 'Dibatalkan')]
# Potret perhitungan tidak pernah berubah; yang boleh ditambahkan sistem hanyalah kelanjutannya.
FOLLOW_UP = {'selected_price', 'selected_source', 'outcome_status'}


class PriceRecommendation(models.Model):
    _name = 'pi.price.recommendation'
    _description = 'Log Rekomendasi Harga (tidak dapat diubah)'
    _order = 'id desc'

    line_id = fields.Many2one('pi.inquiry.line', 'Baris Inquiry', readonly=True, index=True, ondelete='set null')
    inquiry_id = fields.Many2one('pi.inquiry', 'Inquiry', readonly=True, index=True, ondelete='set null')
    product_tmpl_id = fields.Many2one('product.template', 'Produk', readonly=True, index=True, ondelete='set null')
    partner_id = fields.Many2one('res.partner', 'Pelanggan', readonly=True, ondelete='set null')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True)
    currency_id = fields.Many2one('res.currency', 'Mata Uang', required=True, readonly=True)
    user_id = fields.Many2one('res.users', 'Dihitung Untuk', readonly=True)
    calculated_at = fields.Datetime('Waktu', readonly=True)
    qty = fields.Float('Jumlah', readonly=True)
    uom_id = fields.Many2one('uom.uom', 'Satuan', readonly=True)
    status = fields.Selection([('ok', 'Terhitung'), ('pending_sourcing', 'Menunggu Sourcing'), ('config_error', 'Aturan Harga Bermasalah')],
                              'Hasil', required=True, readonly=True)
    message = fields.Char('Keterangan', readonly=True)
    floor_price = fields.Monetary('Lantai', readonly=True, help='Batas bawah: yang lebih tinggi antara lantai mesin dan harga versi penawaran yang disetujui.')
    engine_floor_price = fields.Monetary('Lantai Mesin', readonly=True)
    approved_price = fields.Monetary('Harga Disetujui', readonly=True)
    recommended_price = fields.Monetary('Rekomendasi', readonly=True)
    list_price = fields.Monetary('Daftar', readonly=True)
    confidence = fields.Selection(CONFIDENCE, 'Keyakinan', readonly=True)
    confidence_reason = fields.Text('Alasan Keyakinan', readonly=True)
    requires_reconfirm_cost = fields.Boolean('Biaya Perlu Dikonfirmasi', readonly=True)
    cost_source = fields.Char('Sumber Biaya', readonly=True)
    validity_days = fields.Integer('Masa Berlaku (hari)', readonly=True)
    valid_until = fields.Date('Berlaku Sampai', readonly=True)
    cap_applied_flag = fields.Boolean('Batas Penyesuaian Tercapai', readonly=True)
    input_snapshot = fields.Text('Masukan', readonly=True)
    winloss_snapshot = fields.Text('Riwayat Menang/Kalah', readonly=True)
    fingerprint = fields.Char('Sidik Hasil', readonly=True, index=True)
    # --- hanya yang berhak melihat biaya
    profile_id = fields.Many2one('pi.pricing.profile', 'Profil Harga', readonly=True, ondelete='set null', groups=COST)
    unit_cost = fields.Monetary('HPP / Satuan', readonly=True, groups=COST)
    direct_cost = fields.Monetary('Biaya Langsung / Satuan', readonly=True, groups=COST)
    variable_cost_pct = fields.Float('Biaya Variabel %', readonly=True, digits=(16, 4), groups=COST)
    effective_margin_pct = fields.Float('Margin Efektif %', readonly=True, digits=(16, 4), groups=COST)
    floor_margin_pct = fields.Float('Margin Nyata Lantai %', readonly=True, digits=(16, 4), groups=COST)
    recommended_margin_pct = fields.Float('Margin Nyata Rekomendasi %', readonly=True, digits=(16, 4), groups=COST)
    list_margin_pct = fields.Float('Margin Nyata Daftar %', readonly=True, digits=(16, 4), groups=COST)
    floor_net_profit = fields.Monetary('Laba Bersih Lantai', readonly=True, groups=COST)
    recommended_net_profit = fields.Monetary('Laba Bersih Rekomendasi', readonly=True, groups=COST)
    list_net_profit = fields.Monetary('Laba Bersih Daftar', readonly=True, groups=COST)
    cost_snapshot = fields.Text('Rincian Biaya', readonly=True, groups=COST)
    modifiers_snapshot = fields.Text('Aturan Dipakai', readonly=True, groups=COST)
    # --- kelanjutan (diisi sistem)
    selected_price = fields.Monetary('Harga Terpilih', readonly=True)
    selected_source = fields.Selection(PRICE_SOURCES, 'Sumber Harga Terpilih', readonly=True)
    outcome_status = fields.Selection(OUTCOMES, 'Hasil Akhir', default='open', readonly=True, index=True)

    @api.depends('product_tmpl_id', 'calculated_at')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.product_tmpl_id.name or "-"} · {rec.inquiry_id.name or "-"} · {rec.calculated_at or ""}'

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Log rekomendasi harga hanya dibuat oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env) or set(vals) - FOLLOW_UP:
            raise AccessError(self.env._('Log rekomendasi harga tidak dapat diubah. Hitung ulang baris untuk mendapat log baru.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(self.env._('Log rekomendasi harga tidak dapat dihapus.'))

    def _follow_up(self, vals):
        if self:
            internal(self.sudo()).write(vals)
