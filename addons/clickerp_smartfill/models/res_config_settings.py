from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_smartfill_ai_fallback = fields.Boolean(
        'Izinkan AI sebagai cadangan Isian Cepat', config_parameter='clickerp_smartfill.ai_fallback', default=False,
        help='Bila nyala, tombol "Coba dengan AI" muncul di zona tempel ketika aturan tidak mengenali teks. '
             'Hasil AI selalu ditandai keyakinan rendah dan tidak pernah tersimpan tanpa Anda klik "Terapkan". '
             'Butuh AI dikonfigurasi di Pengaturan ▸ ClickERP ▸ AI. Mati = seluruh fitur tetap jalan dengan aturan.')
