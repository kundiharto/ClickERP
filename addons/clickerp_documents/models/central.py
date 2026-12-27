import base64

from odoo import api, fields, models

BATCH = 200     # lampiran sekali klik


class DocumentsCentralization(models.Model):
    _name = 'clickerp.documents.central'
    _description = 'Sentralisasi File dari Aplikasi Lain'
    _order = 'name'
    _clear_cache_name = 'default'

    name = fields.Char('Nama', required=True)
    res_model = fields.Char('Model Sumber', required=True, help='Contoh: account.move, hr.employee')
    folder_id = fields.Many2one('clickerp.documents.folder', 'Folder Tujuan', required=True,
                                domain=[('section', '=', 'company')])
    group_field = fields.Char('Sub-folder dari Field',
                              help='Nama field relasi pada rekaman sumber (mis. journal_id) yang namanya menjadi sub-folder. '
                                   '"__self__" memakai nama rekaman itu sendiri. Kosongkan bila tanpa sub-folder.')
    active = fields.Boolean(default=True)

    _unique_model = models.Constraint('unique(res_model)', 'Model sumber ini sudah punya aturan sentralisasi.')

    @api.model
    @api.ormcache()
    def _central_models(self):
        return frozenset(self.sudo().search([]).mapped('res_model'))

    def action_collect_existing(self):
        """Kumpulkan lampiran yang sudah ada sebelum aturan ini dibuat. Yang sudah punya salinan dilewati."""
        self.ensure_one()
        self.check_access('write')
        copied = self.env['clickerp.documents.document'].sudo().with_context(active_test=False)._search([('source_attachment_id', '!=', False)])
        waiting = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', self.res_model), ('res_id', '!=', 0), ('res_field', '=', False), ('type', '=', 'binary'),
            ('id', 'not in', copied.subselect(copied.table.source_attachment_id))], order='id')
        alive = set(self.env[self.res_model].sudo().browse(set(waiting.mapped('res_id'))).exists().ids) if self.res_model in self.env else set()
        waiting = waiting.filtered(lambda a: a.res_id in alive)
        batch = waiting[:BATCH]
        batch._centralize()
        left = len(waiting) - len(batch)
        _ = self.env._
        if not batch:
            message = _('Tidak ada lampiran lama yang perlu dikumpulkan.')
        elif left:
            message = _('%(n)s lampiran dikumpulkan ke folder %(f)s. Masih ada %(l)s; klik lagi untuk melanjutkan.', n=len(batch), f=self.folder_id.name, l=left)
        else:
            message = _('%(n)s lampiran dikumpulkan ke folder %(f)s.', n=len(batch), f=self.folder_id.name)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'success', 'title': self.name, 'message': message}}

    def _target_folder(self, record):
        self.ensure_one()
        folder = self.folder_id
        if not self.group_field:
            return folder
        if self.group_field == '__self__':
            label = record.display_name
        else:
            value = record[self.group_field] if self.group_field in record._fields else False
            label = value.display_name if value and hasattr(value, 'display_name') else (value or False)
        if not label:
            return folder
        Folder = self.env['clickerp.documents.folder'].sudo()
        # Hanya sub-folder buatan sistem, dan pemiliknya pemilik folder induk: pemilik folder bisa membaca seluruh isinya,
        # jadi pengunggah pertama atau pembuat folder bernama sama tidak boleh menjadi pemiliknya.
        sub = Folder.search([('parent_id', '=', folder.id), ('name', '=', str(label)), ('auto_created', '=', True)], limit=1)
        return sub or Folder.create({'name': str(label), 'parent_id': folder.id, 'access_internal': 'inherit', 'auto_created': True,
                                     'owner_id': folder.sudo().owner_id.id})


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    @api.model_create_multi
    def create(self, vals_list):
        atts = super().create(vals_list)
        if self.env.context.get('clickerp_documents_skip'):
            return atts
        atts._centralize_if_ruled()
        return atts

    def write(self, vals):
        # Lampiran dari kotak pesan disimpan dulu tanpa pemilik, lalu dipindahkan ke dokumennya saat pesannya dikirim.
        arriving = {'res_model', 'res_id'} & set(vals) and not self.env.context.get('clickerp_documents_skip')
        before = {att.id: (att.res_model, att.res_id) for att in self} if arriving else {}
        result = super().write(vals)
        if arriving:
            self.filtered(lambda a: (a.res_model, a.res_id) != before[a.id])._centralize_if_ruled()
        return result

    def _centralize_if_ruled(self):
        models_set = self.env['clickerp.documents.central']._central_models()
        if models_set:
            self.filtered(lambda a: a.res_model in models_set and a.res_id and not a.res_field and a.type == 'binary')._centralize()

    def _centralize(self):
        Central = self.env['clickerp.documents.central'].sudo()
        Doc = self.env['clickerp.documents.document'].sudo().with_context(clickerp_documents_skip=True)
        for att in self:
            rule = Central.search([('res_model', '=', att.res_model)], limit=1)
            if not rule or att.res_model not in self.env:
                continue
            record = self.env[att.res_model].sudo().browse(att.res_id).exists()
            if not record or Doc.with_context(active_test=False).search_count([('source_attachment_id', '=', att.id)]):
                continue
            Doc.create({
                'name': att.name, 'datas': base64.b64encode(att.raw or b'').decode(),
                'folder_id': rule._target_folder(record).id,
                'res_model': att.res_model, 'res_id': att.res_id,
                'follow_source': True, 'source_attachment_id': att.id, 'owner_id': att.create_uid.id or self.env.uid,
            })

    def unlink(self):
        docs = self.env['clickerp.documents.document'].sudo().search([('source_attachment_id', 'in', self.ids)])
        res = super().unlink()
        if docs:
            docs.write({'active': False})
        return res
