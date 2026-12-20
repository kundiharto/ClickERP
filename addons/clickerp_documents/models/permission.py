from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError


class DocumentPermission(models.Model):
    _name = 'clickerp.documents.permission'
    _description = 'Izin Akses Dokumen'
    _order = 'id'

    folder_id = fields.Many2one('clickerp.documents.folder', ondelete='cascade', index=True)
    document_id = fields.Many2one('clickerp.documents.document', ondelete='cascade', index=True)
    partner_id = fields.Many2one('res.partner', 'Pengguna / Kontak', required=True)
    role = fields.Selection([('view', 'Penampil'), ('edit', 'Editor')], 'Peran', default='view', required=True)
    expire_date = fields.Date('Kedaluwarsa')
    notify = fields.Boolean('Beri Tahu', help='Kirim email saat izin dibuat.')

    @api.constrains('folder_id', 'document_id')
    def _check_target(self):
        for rec in self:
            if bool(rec.folder_id) == bool(rec.document_id):
                raise ValidationError(self.env._('Izin harus terkait tepat satu folder atau satu dokumen.'))

    def _check_sharer(self, targets):
        """Hanya pemilik / editor / manajer yang boleh mengelola izin."""
        if self.env.su or self.env.user.has_group('clickerp_documents.group_documents_manager'):
            return
        for target in targets:
            if self.env.user not in target.editor_ids:
                raise AccessError(self.env._('Hanya pengguna dengan hak edit yang dapat berbagi.'))

    @api.model_create_multi
    def create(self, vals_list):
        targets = []
        for vals in vals_list:
            if vals.get('folder_id'):
                targets.append(self.env['clickerp.documents.folder'].browse(vals['folder_id']))
            elif vals.get('document_id'):
                targets.append(self.env['clickerp.documents.document'].browse(vals['document_id']))
        self._check_sharer(targets)
        recs = super().create(vals_list)
        recs._notify()
        return recs

    def write(self, vals):
        self._check_sharer([r.folder_id or r.document_id for r in self])
        return super().write(vals)

    def unlink(self):
        self._check_sharer([r.folder_id or r.document_id for r in self])
        return super().unlink()

    def _notify(self):
        for rec in self.filtered('notify'):
            target = rec.folder_id or rec.document_id
            rec.partner_id.sudo()._message_log(body=self.env._(
                '%s membagikan "%s" kepada Anda sebagai %s.', self.env.user.name, target.name,
                dict(self._fields['role'].selection)[rec.role]))

    @api.model
    def _cron_remove_expired(self):
        expired = self.sudo().search([('expire_date', '!=', False), ('expire_date', '<', fields.Date.context_today(self))])
        count = len(expired)
        expired.unlink()
        return count
