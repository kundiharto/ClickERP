from odoo import api, fields, models


class DocumentVersion(models.Model):
    _name = 'clickerp.documents.version'
    _description = 'Versi Dokumen'
    _order = 'id desc'

    document_id = fields.Many2one('clickerp.documents.document', required=True, ondelete='cascade', index=True)
    name = fields.Char('Nama')
    datas = fields.Binary('File', attachment=True)
    user_id = fields.Many2one('res.users', 'Diunggah Oleh')
    date = fields.Datetime('Tanggal', default=fields.Datetime.now)
    number = fields.Integer('Versi', compute='_compute_number')

    @api.depends('document_id.version_ids')
    def _compute_number(self):
        for rec in self:
            ordered = rec.document_id.version_ids.sorted('id')
            rec.number = list(ordered.ids).index(rec.id) + 1 if rec.id in ordered.ids else len(ordered) + 1

    def action_restore(self):
        self.ensure_one()
        self.document_id.datas = self.datas
        return True

    def action_download(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'target': 'self',
                'url': '/web/content/%s/%s/datas?download=true' % (self._name, self.id)}


class DocumentsSettings(models.TransientModel):
    _name = 'clickerp.documents.settings'
    _description = 'Pengaturan Dokumen'

    deletion_delay = fields.Integer('Jeda Penghapusan (hari)', default=30)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        res['deletion_delay'] = self.env['ir.config_parameter'].sudo().get_int('clickerp_documents.deletion_delay', 30)
        return res

    def action_save(self):
        self.env['ir.config_parameter'].sudo().set_int('clickerp_documents.deletion_delay', self.deletion_delay)
        return {'type': 'ir.actions.act_window_close'}
