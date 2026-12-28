from odoo import api, fields, models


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
    doc_name = fields.Char('Dokumen', compute='_compute_doc_name')

    @api.depends('res_model', 'res_id')
    @api.depends_context('uid')
    def _compute_doc_name(self):
        self.doc_name = False
        for model, logs in self.filtered(lambda log: log.res_model in self.env and log.res_id).grouped('res_model').items():
            records = self.env[model].browse(logs.mapped('res_id')).exists()
            names = {record.id: record.display_name for record in (records._filtered_access('read') if records.has_access('read') else [])}
            for log in logs:
                log.doc_name = names.get(log.res_id, False)
