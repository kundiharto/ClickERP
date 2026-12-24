from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.clickerp_pi_core.models.util import brand_key

from ..lib.calculator import GUARD, pct


class PricingProfile(models.Model):
    """Parameter harga. Profil paling khusus menang: kategori + merek → kategori → merek → global."""
    _name = 'pi.pricing.profile'
    _description = 'Profil Harga'
    _inherit = ['mail.thread', 'clickerp.smartfill.mixin']
    _order = 'sequence, id'

    _zf_ui_tier = {'name': 'primary', 'category_id': 'primary', 'brand': 'primary', 'floor_margin_pct': 'primary', 'target_margin_pct': 'primary',
                   'list_uplift_pct': 'primary', 'cost_of_money_monthly_pct': 'secondary', 'admin_commission_pct': 'secondary',
                   'rounding_step': 'secondary', 'validity_days': 'secondary', 'fx_buffer_pct': 'advanced', 'cost_fresh_days': 'advanced',
                   'cost_stale_days': 'advanced', 'stale_buffer_pct': 'advanced', 'fx_spike_threshold_pct': 'advanced',
                   'max_negative_modifier_pct': 'advanced', 'max_positive_modifier_pct': 'advanced', 'winloss_window_days': 'advanced'}

    name = fields.Char('Nama Profil', required=True, tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    sequence = fields.Integer(default=10)
    company_id = fields.Many2one('res.company', 'Perusahaan', help='Kosong = berlaku untuk semua perusahaan.')
    category_id = fields.Many2one('product.category', 'Kategori Produk', ondelete='cascade',
                                  help='Kosong = semua kategori. Berlaku juga untuk sub-kategori yang tidak punya profil sendiri.')
    brand = fields.Char('Merek', help='Sama dengan isian Merek pada produk. Kosong = semua merek.')
    floor_margin_pct = fields.Float('Margin Lantai %', default=15.0, digits=(16, 4), required=True, tracking=True,
                                    help='Margin terendah yang boleh dijual tanpa persetujuan. Ini margin (dari harga jual), bukan markup.')
    target_margin_pct = fields.Float('Margin Target %', default=25.0, digits=(16, 4), required=True, tracking=True,
                                     help='Dasar harga Rekomendasi sebelum penyesuaian aturan.')
    list_uplift_pct = fields.Float('Kenaikan Harga Daftar %', default=10.0, digits=(16, 4), tracking=True,
                                   help='Harga Daftar = Rekomendasi ditambah persentase ini; memberi ruang tawar.')
    fx_buffer_pct = fields.Float('Penyangga Kurs %', default=2.0, digits=(16, 4), tracking=True,
                                 help='Tambahan pada bagian biaya bermata uang asing.')
    cost_of_money_monthly_pct = fields.Float('Biaya Modal per Bulan %', default=1.0, digits=(16, 4), tracking=True,
                                             help='Biaya menunggu pembayaran pelanggan. Dihitung menurut lama termin: persen × hari ÷ 30.')
    admin_commission_pct = fields.Float('Administrasi & Komisi %', default=1.0, digits=(16, 4), tracking=True,
                                        help='Persentase dari harga jual yang selalu keluar.')
    cost_fresh_days = fields.Integer('Biaya Segar Sampai (hari)', default=30, required=True, tracking=True,
                                     help='Sampai umur ini, keyakinan biaya tinggi.')
    cost_stale_days = fields.Integer('Biaya Usang Setelah (hari)', default=90, required=True, tracking=True,
                                     help='Lewat umur ini, keyakinan rendah dan Purchasing perlu mengonfirmasi ulang.')
    stale_buffer_pct = fields.Float('Penyangga Biaya Tidak Segar %', default=2.0, digits=(16, 4), tracking=True,
                                    help='Tambahan biaya ketika keyakinannya sedang atau rendah.')
    fx_spike_threshold_pct = fields.Float('Batas Lonjakan Kurs %', default=5.0, digits=(16, 4), tracking=True,
                                          help='Kurs bergeser sebesar ini atau lebih = keyakinan rendah. 0 = tidak diperiksa.')
    rounding_step = fields.Float('Langkah Pembulatan', default=1.0, digits=(16, 2), required=True, tracking=True,
                                 help='Kelipatan harga, dalam mata uang perusahaan. Lantai dan Daftar selalu dibulatkan ke atas.')
    max_negative_modifier_pct = fields.Float('Batas Total Penurunan Margin %', default=8.0, digits=(16, 4), tracking=True,
                                             help='Jumlah semua aturan penurun margin tidak boleh melebihi ini.')
    max_positive_modifier_pct = fields.Float('Batas Total Kenaikan Margin %', default=15.0, digits=(16, 4), tracking=True)
    validity_days = fields.Integer('Masa Berlaku Penawaran (hari)', default=14, required=True, tracking=True)
    winloss_window_days = fields.Integer('Riwayat Menang/Kalah (hari)', default=180, required=True, tracking=True,
                                         help='Antara 90 dan 180 hari. Riwayat dipakai hanya bila ada minimal 3 pelanggan berbeda yang membeli.')

    _unique_scope = models.UniqueIndex("(COALESCE(company_id, 0), COALESCE(category_id, 0), LOWER(COALESCE(brand, ''))) WHERE active",
                                       'Sudah ada profil aktif untuk perusahaan, kategori, dan merek yang sama.')

    @api.constrains('floor_margin_pct', 'target_margin_pct', 'list_uplift_pct', 'fx_buffer_pct', 'cost_of_money_monthly_pct',
                    'admin_commission_pct', 'cost_fresh_days', 'cost_stale_days', 'stale_buffer_pct', 'fx_spike_threshold_pct',
                    'rounding_step', 'max_negative_modifier_pct', 'max_positive_modifier_pct', 'validity_days', 'winloss_window_days')
    def _check_values(self):
        for rec in self:
            if min(rec.floor_margin_pct, rec.list_uplift_pct, rec.fx_buffer_pct, rec.cost_of_money_monthly_pct, rec.admin_commission_pct,
                   rec.stale_buffer_pct, rec.fx_spike_threshold_pct, rec.max_negative_modifier_pct, rec.max_positive_modifier_pct) < 0:
                raise ValidationError(self.env._('Persentase pada profil harga tidak boleh negatif.'))
            if rec.target_margin_pct < rec.floor_margin_pct:
                raise ValidationError(self.env._('Margin Target harus sama dengan atau lebih tinggi daripada Margin Lantai.'))
            if pct(rec.target_margin_pct) + pct(rec.admin_commission_pct) > GUARD:
                raise ValidationError(self.env._('Margin Target ditambah Administrasi & Komisi tidak boleh lebih dari 85%.'))
            if not 0 <= rec.cost_fresh_days < rec.cost_stale_days:
                raise ValidationError(self.env._('"Biaya Usang Setelah" harus lebih besar daripada "Biaya Segar Sampai".'))
            if rec.rounding_step <= 0:
                raise ValidationError(self.env._('Langkah Pembulatan harus lebih dari nol.'))
            if rec.validity_days < 1:
                raise ValidationError(self.env._('Masa Berlaku Penawaran minimal 1 hari.'))
            if not 90 <= rec.winloss_window_days <= 180:
                raise ValidationError(self.env._('Riwayat Menang/Kalah harus antara 90 dan 180 hari.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_not_last_global(self):
        remaining = self.search_count([('id', 'not in', self.ids), ('category_id', '=', False), ('brand', 'in', (False, ''))])
        if self.filtered(lambda r: not r.category_id and not r.brand) and not remaining:
            raise UserError(self.env._('Ini profil global terakhir. Ubah isinya, jangan dihapus: tanpa profil global, harga tidak dapat dihitung.'))

    @api.model
    def _resolve(self, product, company):
        """Profil paling khusus untuk produk. Kategori terdekat menang atas induknya; profil perusahaan menang atas profil bersama."""
        chain, category = [], product.sudo().categ_id
        while category:
            chain.append(category.id)
            category = category.parent_id
        brands = product.sudo()._pi_brand_keys()
        best, best_rank = self.browse(), None
        for rec in self.sudo().search([('company_id', 'in', (False, company.id))]):
            own = brand_key(rec.brand) or (rec.brand or '').strip()     # tanda saja ('-') tidak berarti semua merek
            if (rec.category_id and rec.category_id.id not in chain) or (own and own not in brands):
                continue
            tier = 0 if rec.category_id and own else 1 if rec.category_id else 2 if own else 3
            rank = (tier, chain.index(rec.category_id.id) if rec.category_id else 0, 0 if rec.company_id else 1, rec.sequence, rec.id)
            if best_rank is None or rank < best_rank:
                best, best_rank = rec, rank
        return best

    @api.model
    def _seed_default(self):
        """Satu profil global bawaan. Idempoten; langkah pembulatan mengikuti mata uang perusahaan."""
        if self.env.ref('clickerp_pi_pricing.profile_global', raise_if_not_found=False):
            return
        profile = self.create({'name': 'Global (bawaan)', 'sequence': 100,
                               'rounding_step': 1000.0 if self.env.company.currency_id.name == 'IDR' else 1.0})
        self.env['ir.model.data'].create({'module': 'clickerp_pi_pricing', 'name': 'profile_global', 'model': self._name,
                                          'res_id': profile.id, 'noupdate': True})
