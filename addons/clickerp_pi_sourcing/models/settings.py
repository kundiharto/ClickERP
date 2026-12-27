"""Pengaturan Sourcing: dialog sendiri (pola ClickERP) yang menulis parameter sistem; hanya Finance dan Admin Tata Kelola."""
from odoo import api, fields, models
from odoo.exceptions import AccessError

from .quote_cost import THRESHOLD
from .supplier_order import LEVEL_KEY, LEVELS, supplier_level

KEYS = {
    'unapproved_supplier_order': LEVEL_KEY,
    'require_approved_supplier': 'clickerp_pi_sourcing.require_approved_supplier', 'fx_drift_pct': 'clickerp_pi_sourcing.fx_drift_pct',
    'sod_min_amount': 'clickerp_pi_sourcing.sod_min_amount', 'default_ppn_pct': 'clickerp_pi_sourcing.default_ppn_pct',
    'default_pph22_pct': 'clickerp_pi_sourcing.default_pph22_pct', 'cost_rise_pct': THRESHOLD}
ALLOWED = ('clickerp_pi_core.group_pi_governance_admin', 'clickerp_pi_core.group_pi_finance')


class SourcingSettings(models.TransientModel):
    _name = 'pi.sourcing.settings'
    _description = 'Pengaturan Sourcing PI'

    unapproved_supplier_order = fields.Selection(
        LEVELS, 'Order ke pemasok yang belum disetujui', required=True, default='warn',
        help='Berlaku saat order pembelian dikonfirmasi, juga untuk pemasok yang belum punya profil. Pemasok yang ditangguhkan atau ditolak selalu ditahan.')
    require_approved_supplier = fields.Boolean(
        'Tolak kutipan dari pemasok yang belum disetujui',
        help='Mati (bawaan): hanya peringatan. Hidupkan setelah profil pemasok utama selesai disetujui; kutipan dari pemasok lain akan ditolak saat diverifikasi.')
    fx_drift_pct = fields.Float(
        'Ambang selisih kurs (%)', help='Bila kurs di tabel ClickERP bergeser lebih dari angka ini dari kurs analisis yang disetujui, versi penawaran yang '
                                         'memakainya diminta revalidasi. 0 = tidak diperiksa. Ditetapkan Finance (DK-12).')
    cost_rise_pct = fields.Float(
        'Kabari sales bila modal naik lebih dari (%)', help='Berlaku untuk penawaran yang masih terbuka. 0 = setiap kenaikan. Sales hanya melihat nama barangnya, bukan angka modalnya.')
    sod_min_amount = fields.Float(
        'Batas nilai pemisahan Biaya ↔ Harga', help='Harga jual di atas atau sama dengan nilai ini: penyetuju biaya tidak boleh menyetujui harga versi yang sama. 0 = selalu berlaku.')
    default_ppn_pct = fields.Float('Tarif PPN impor usulan (%)', help='Hanya usulan awal pada komponen biaya; tetap berlabel asumsi sampai divalidasi Finance.')
    default_pph22_pct = fields.Float('Tarif PPh 22 impor usulan (%)', help='Hanya usulan awal pada komponen biaya; tetap berlabel asumsi sampai divalidasi Finance.')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        params = self.env['ir.config_parameter'].sudo()
        for name, key in KEYS.items():
            if name == 'unapproved_supplier_order' and name in fields_list:
                res[name] = supplier_level(self.env)
            elif name in fields_list:
                res[name] = params.get_bool(key) if name == 'require_approved_supplier' else params.get_float(key)
        return res

    def action_save(self):
        if not any(self.env.user.has_group(g) for g in ALLOWED):
            raise AccessError(self.env._('Hanya Finance atau Admin Tata Kelola yang dapat mengubah pengaturan Sourcing.'))
        params = self.env['ir.config_parameter'].sudo()
        for rec in self:
            for name, key in KEYS.items():
                value = rec[name]
                params.set_str(key, ('1' if value else '0') if name == 'require_approved_supplier' else str(value))
        return {'type': 'ir.actions.act_window_close'}
