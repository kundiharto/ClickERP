from odoo import fields, models


class BarcodeScanLog(models.Model):
    _name = 'clickerp.barcode.scan.log'
    _description = 'Log pindaian barcode'
    _order = 'id desc'

    date = fields.Datetime('Waktu', default=fields.Datetime.now, readonly=True)
    user_id = fields.Many2one('res.users', 'Pengguna', default=lambda s: s.env.user, readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company, required=True, index=True)
    barcode = fields.Char('Kode', readonly=True)
    kind = fields.Char('Jenis', readonly=True, help='Jenis hasil resolusi: product, lot, location, package, ...')
    status = fields.Selection([
        ('ok', 'Berhasil'), ('warning', 'Peringatan'), ('error', 'Gagal'), ('unknown', 'Tidak dikenal'),
    ], 'Status', readonly=True)
    res_model = fields.Char('Model dokumen', readonly=True)
    res_id = fields.Integer('ID dokumen', readonly=True)
    message = fields.Char('Pesan', readonly=True)
