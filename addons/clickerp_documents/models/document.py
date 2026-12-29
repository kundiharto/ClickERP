import base64
import mimetypes
import uuid

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain

from .folder import ACCESS

TYPES = [('binary', 'File'), ('url', 'Tautan URL'), ('shortcut', 'Pintasan'), ('request', 'Permintaan')]
TRACKED = {'name', 'folder_id', 'datas'}


class Document(models.Model):
    _name = 'clickerp.documents.document'
    _description = 'Dokumen'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Nama', required=True, tracking=True)
    active = fields.Boolean(default=True)
    trash_date = fields.Datetime('Dibuang Pada', readonly=True, copy=False)
    type = fields.Selection(TYPES, 'Tipe', default='binary', required=True)
    folder_id = fields.Many2one('clickerp.documents.folder', 'Folder', required=True, index=True, tracking=True,
                                ondelete='restrict', default=lambda s: s.env.context.get('default_folder_id'))
    owner_id = fields.Many2one('res.users', 'Pemilik', default=lambda s: s.env.user, index=True, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)
    partner_id = fields.Many2one('res.partner', 'Kontak')
    tag_ids = fields.Many2many('clickerp.documents.tag', 'clickerp_doc_tag_rel', 'document_id', 'tag_id', string='Label')

    datas = fields.Binary('File', attachment=True, copy=True)
    file_size = fields.Integer('Ukuran (byte)', compute='_compute_file', store=True)
    duplicate_names = fields.Char('Berkas Sama Persis', compute='_compute_duplicate_names')
    mimetype = fields.Char('Tipe MIME', compute='_compute_file', store=True)
    url = fields.Char('URL')
    shortcut_target_id = fields.Many2one('clickerp.documents.document', 'Dokumen Asal', ondelete='cascade')
    source_attachment_id = fields.Many2one('ir.attachment', 'Lampiran Sumber', copy=False, ondelete='set null', index=True)
    res_model = fields.Char('Model Tertaut')
    res_id = fields.Many2oneReference('Rekaman Tertaut', model_field='res_model')
    linked_name = fields.Char(compute='_compute_linked_name')
    follow_source = fields.Boolean('Ikut Izin Data Asal', readonly=True, index=True,
                                   help='Salinan lampiran. Hanya terbaca oleh orang yang boleh membuka data asalnya atau yang ada di daftar Izin.')
    source_readable = fields.Boolean('Data Asal Terbaca', compute='_compute_source_readable', search='_search_source_readable')

    # permintaan file
    request_to_id = fields.Many2one('res.users', 'Diminta Dari')
    due_date = fields.Date('Jatuh Tempo')
    request_message = fields.Text('Pesan Permintaan')

    # kunci & favorit
    lock_user_id = fields.Many2one('res.users', 'Dikunci Oleh', copy=False, tracking=True)
    is_locked = fields.Boolean(compute='_compute_is_locked')
    favorite_user_ids = fields.Many2many('res.users', 'clickerp_doc_fav_rel', 'document_id', 'user_id',
                                         string='Diberi Bintang oleh')
    is_favorite = fields.Boolean(compute='_compute_is_favorite')

    # akses
    access_internal = fields.Selection([('inherit', 'Ikuti Folder')] + ACCESS, 'Akses Pengguna Internal',
                                       default='inherit', required=True)
    effective_internal = fields.Selection(ACCESS, string='Akses yang Berlaku', compute='_compute_effective_internal', store=True)
    link_access = fields.Selection([('none', 'Tidak Ada'), ('view', 'Penampil')], 'Akses Lewat Tautan',
                                   default='none', required=True)
    access_token = fields.Char(copy=False, default=lambda s: uuid.uuid4().hex, index=True)
    share_url = fields.Char('Tautan Berbagi', compute='_compute_share_url')
    permission_ids = fields.One2many('clickerp.documents.permission', 'document_id', 'Izin')
    viewer_ids = fields.Many2many('res.users', 'clickerp_doc_viewer_rel', 'document_id', 'user_id',
                                  compute='_compute_users', store=True, string='Pengguna dengan Akses')
    editor_ids = fields.Many2many('res.users', 'clickerp_doc_editor_rel', 'document_id', 'user_id',
                                  compute='_compute_users', store=True, string='Pengguna dengan Hak Edit')
    can_edit = fields.Boolean(compute='_compute_can_edit')

    version_ids = fields.One2many('clickerp.documents.version', 'document_id', 'Versi')
    version_count = fields.Integer(compute='_compute_version_count')
    available_action_ids = fields.Many2many('ir.actions.server', 'clickerp_doc_avail_action_rel', 'document_id', 'action_id', compute='_compute_available_actions')

    is_pdf = fields.Boolean(compute='_compute_preview_kind')
    is_image = fields.Boolean(compute='_compute_preview_kind')

    # ------------------------------------------------------------------ compute
    @api.depends('mimetype')
    def _compute_preview_kind(self):
        for rec in self:
            rec.is_pdf = rec.mimetype == 'application/pdf'
            rec.is_image = bool(rec.mimetype and rec.mimetype.startswith('image/'))

    @api.depends('datas', 'name')
    def _compute_file(self):
        for rec in self:
            size = rec.datas.size if rec.datas else 0
            rec.file_size = size
            rec.mimetype = mimetypes.guess_type(rec.name or '')[0] or ('application/octet-stream' if size else False)

    @api.depends('res_model', 'res_id')
    def _compute_linked_name(self):
        for rec in self:
            name = False
            if rec.res_model and rec.res_id and rec.res_model in self.env:
                target = self.env[rec.res_model].sudo().browse(rec.res_id).exists()
                name = target.display_name if target else False
            rec.linked_name = name

    @api.depends('lock_user_id')
    def _compute_is_locked(self):
        for rec in self:
            rec.is_locked = bool(rec.lock_user_id)

    @api.depends_context('uid')
    def _compute_is_favorite(self):
        for rec in self:
            rec.is_favorite = self.env.user in rec.favorite_user_ids

    @api.depends('access_internal', 'folder_id.effective_internal')
    def _compute_effective_internal(self):
        for rec in self:
            rec.effective_internal = rec.folder_id.effective_internal or 'view' \
                if rec.access_internal == 'inherit' else rec.access_internal

    @api.depends_context('uid')
    @api.depends('res_model', 'res_id')
    def _compute_source_readable(self):
        """Memakai hak pengguna sendiri, juga saat dipanggil dari aturan akses yang berjalan sebagai sistem."""
        self.source_readable = False
        for model, docs in self.filtered('res_id').grouped('res_model').items():
            if model in self.env and (Source := self.env(su=False)[model]).has_access('read'):
                readable = set(Source.browse(docs.mapped('res_id')).exists()._filtered_access('read').ids)
                for doc in docs:
                    doc.source_readable = doc.res_id in readable

    def _search_source_readable(self, operator, value):
        if operator != 'in':
            return NotImplemented
        copies = self.sudo().with_context(active_test=False)._read_group([('follow_source', '=', True), ('res_id', '!=', False)], ['res_model'])
        domains = []
        for (model,) in copies:
            if model in self.env and (Source := self.env(su=False)[model].with_context(active_test=False)).has_access('read'):
                domains.append(Domain('res_model', '=', model) & Domain('res_id', 'in', Source._search([])))
        return Domain.OR(domains)

    @api.depends('owner_id', 'folder_id.viewer_ids', 'folder_id.editor_ids', 'permission_ids.role',
                 'permission_ids.partner_id.user_ids', 'access_internal', 'follow_source')
    def _compute_users(self):
        for rec in self:
            owner = rec.owner_id if not rec.follow_source else rec.owner_id.browse()  # pernah mengunggah bukan izin membaca salinannya
            editors = owner | rec.folder_id.editor_ids
            viewers = owner | rec.folder_id.viewer_ids
            for perm in rec.permission_ids:
                users = perm.partner_id.user_ids
                viewers |= users
                if perm.role == 'edit':
                    editors |= users
            rec.editor_ids = editors
            rec.viewer_ids = viewers | editors

    @api.depends_context('uid')
    @api.depends('editor_ids', 'effective_internal', 'folder_id.effective_group_ids', 'follow_source')
    def _compute_can_edit(self):
        manager = self.env.user.has_group('clickerp_documents.group_documents_manager')
        for rec in self:
            groups = rec.folder_id.sudo().effective_group_ids
            rec.can_edit = manager or self.env.user in rec.editor_ids or (
                rec.effective_internal == 'edit' and (not groups or bool(groups & self.env.user.all_group_ids))
                and (not rec.follow_source or rec.source_readable))

    @api.depends('link_access', 'access_token')
    def _compute_share_url(self):
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url')
        for rec in self:
            rec.share_url = '%s/documents/share/%s' % (base, rec.access_token) if rec.link_access != 'none' else False

    @api.depends('version_ids')
    def _compute_version_count(self):
        data = self.env['clickerp.documents.version'].sudo()._read_group([('document_id', 'in', self.ids)], ['document_id'], ['__count'])
        counts = {d.id: c for d, c in data}
        for rec in self:
            rec.version_count = counts.get(rec.id, 0)

    @api.depends('folder_id.server_action_ids')
    def _compute_available_actions(self):
        for rec in self:
            rec.available_action_ids = rec.folder_id.server_action_ids

    def _compute_duplicate_names(self):
        """Dokumen lain (yang boleh dilihat pengguna) dengan isi berkas identik; memakai checksum lampiran yang sudah ada."""
        Att = self.env['ir.attachment'].sudo()
        base = [('res_model', '=', self._name), ('res_field', '=', 'datas')]
        own = {a.res_id: a.checksum for a in Att.search(base + [('res_id', 'in', self.ids)]) if a.checksum and a.file_size}
        ids_by_sum = {}
        for att in Att.search(base + [('checksum', 'in', list(set(own.values())))]) if own else []:
            ids_by_sum.setdefault(att.checksum, []).append(att.res_id)
        for rec in self:
            twins = [i for i in ids_by_sum.get(own.get(rec._origin.id), []) if i != rec._origin.id]
            rec.duplicate_names = ', '.join(self.search([('id', 'in', twins)], limit=5).mapped('name')) if twins else False

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and not self.env.user.has_group('clickerp_documents.group_documents_manager'):
            for folder in self.env['clickerp.documents.folder'].sudo().browse(
                    [v['folder_id'] for v in vals_list if v.get('folder_id')]):
                if not folder.with_env(self.env)._internal_can_edit() and self.env.user not in folder.editor_ids:
                    raise AccessError(self.env._('Anda tidak punya hak edit di folder "%s".', folder.name))
        for vals in vals_list:
            if vals.get('datas') and vals.get('type', 'binary') == 'binary' and not vals.get('name'):
                vals['name'] = self.env._('File Tanpa Nama')
            if vals.get('type') == 'url' and not vals.get('name'):
                vals['name'] = vals.get('url') or self.env._('Tautan')
        recs = super().create(vals_list)
        for rec in recs:
            if rec.datas:
                rec._add_version()
            if rec.type == 'request' and rec.request_to_id:
                rec._schedule_request_activity()
        return recs

    def write(self, vals):
        if 'active' in vals:
            vals = dict(vals, trash_date=False if vals['active'] else fields.Datetime.now())
        if {'follow_source', 'res_model', 'res_id'} & set(vals) and not self.env.su and any(self.mapped('follow_source')):
            raise AccessError(self.env._('Tautan salinan lampiran ke data asalnya tidak bisa diubah.'))
        locked_keys = {'name', 'datas', 'folder_id', 'url'} & set(vals)
        if locked_keys and not self.env.su:
            for rec in self:
                if rec.lock_user_id and rec.lock_user_id != self.env.user \
                        and not self.env.user.has_group('clickerp_documents.group_documents_manager'):
                    raise UserError(self.env._('Dokumen "%s" dikunci oleh %s.', rec.name, rec.lock_user_id.name))
        if 'lock_user_id' in vals and not self.env.su:
            for rec in self:
                if rec.lock_user_id and rec.lock_user_id != self.env.user \
                        and not self.env.user.has_group('clickerp_documents.group_documents_manager'):
                    raise UserError(self.env._('Hanya %s atau manajer yang dapat membuka kunci.', rec.lock_user_id.name))
        res = super().write(vals)
        if vals.get('datas'):
            for rec in self:
                rec._add_version()
                if rec.type == 'request':
                    rec.type = 'binary'
                    rec.activity_ids.filtered(lambda a: a.res_model == self._name).unlink()
                    rec.message_post(body=self.env._('File diunggah untuk permintaan ini.'))
        return res

    @api.model
    def _public_folder_domain(self, folder):
        """Isi folder yang ikut terbuka lewat tautan publik foldernya. Modul lain boleh mempersempitnya."""
        return [('folder_id', '=', folder.id), ('access_internal', '!=', 'none'), ('type', '!=', 'request'), ('follow_source', '=', False)]

    # ------------------------------------------------------------------ versi
    def _add_version(self):
        self.ensure_one()
        self.env['clickerp.documents.version'].sudo().create({
            'document_id': self.id, 'name': self.name, 'datas': self.datas,
            'user_id': self.env.uid,
        })

    def action_restore_version(self, version_id):
        self.ensure_one()
        version = self.version_ids.filtered(lambda v: v.id == version_id)
        if not version:
            raise UserError(self.env._('Versi tidak ditemukan.'))
        self.datas = version.datas
        return True

    def action_open_versions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Kelola Versi'),
            'res_model': 'clickerp.documents.version', 'view_mode': 'list,form',
            'domain': [('document_id', '=', self.id)], 'context': {'default_document_id': self.id},
        }

    # ------------------------------------------------------------------ aksi
    def action_lock(self):
        for rec in self:
            if rec.lock_user_id and rec.lock_user_id != self.env.user:
                raise UserError(self.env._('Dokumen sudah dikunci oleh %s.', rec.lock_user_id.name))
            rec.lock_user_id = self.env.user
        return True

    def action_unlock(self):
        self.write({'lock_user_id': False})
        return True

    def action_toggle_favorite(self):
        for rec in self:
            if self.env.user in rec.favorite_user_ids:
                rec.sudo().favorite_user_ids = [(3, self.env.uid)]
            else:
                rec.sudo().favorite_user_ids = [(4, self.env.uid)]

    def action_trash(self):
        self.write({'active': False})
        return True

    def action_restore(self):
        self.with_context(active_test=False).write({'active': True})
        return True

    def action_duplicate(self):
        self.ensure_one()
        copy = self.copy({'name': self.env._('%s (salinan)', self.name)})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': copy.id, 'view_mode': 'form'}

    def action_create_shortcut(self):
        self.ensure_one()
        target = self.shortcut_target_id or self
        short = self.create({
            'name': target.name, 'type': 'shortcut', 'folder_id': self.folder_id.id,
            'shortcut_target_id': target.id,
        })
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': short.id, 'view_mode': 'form'}

    def action_open_target(self):
        self.ensure_one()
        target = self.shortcut_target_id or self
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': target.id, 'view_mode': 'form'}

    def action_open_url(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'url': self.url, 'target': 'new'}

    def action_open_linked(self):
        self.ensure_one()
        if not (self.res_model and self.res_id):
            raise UserError(self.env._('Dokumen ini tidak tertaut ke rekaman mana pun.'))
        return {'type': 'ir.actions.act_window', 'res_model': self.res_model, 'res_id': self.res_id, 'view_mode': 'form'}

    def action_download(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'target': 'self',
                'url': '/web/content/%s/%s/datas?download=true' % (self._name, self.id)}

    def action_send_reminder(self):
        for rec in self.filtered(lambda r: r.type == 'request' and r.request_to_id):
            rec.message_notify(
                partner_ids=rec.request_to_id.partner_id.ids,
                subject=self.env._('Pengingat: unggah "%s"', rec.name),
                body=self.env._('Mohon unggah file yang diminta: %s. %s', rec.name, rec.request_message or ''))
        return True

    def action_run_server_action(self, action_id):
        self.ensure_one()
        action = self.folder_id.server_action_ids.filtered(lambda a: a.id == action_id)
        if not action:
            raise UserError(self.env._('Aksi tidak tersedia untuk folder ini.'))
        return action.with_context(active_model=self._name, active_id=self.id, active_ids=self.ids).run()

    def _schedule_request_activity(self):
        self.ensure_one()
        self.activity_schedule(
            'mail.mail_activity_data_todo', user_id=self.request_to_id.id,
            date_deadline=self.due_date or fields.Date.context_today(self),
            summary=self.env._('Dokumen diminta: %s', self.name), note=self.request_message or '')

    @api.model
    def save_attachment_to_documents(self, attachment_ids, folder_id=None, tag_ids=None):
        """Simpan lampiran (mis. dari chatter) ke Dokumen, tertaut ke rekaman asalnya."""
        folder = self.env['clickerp.documents.folder'].browse(folder_id) if folder_id else \
            self.env.ref('clickerp_documents.folder_inbox')
        docs = self.browse()
        for att in self.env['ir.attachment'].browse(attachment_ids):
            docs |= self.create({
                'name': att.name, 'datas': base64.b64encode(att.raw or b'').decode(), 'folder_id': folder.id,
                'res_model': att.res_model or False, 'res_id': att.res_id or False,
                'tag_ids': [(6, 0, tag_ids or [])],
            })
        return docs.ids

    # ------------------------------------------------------------------ alias email
    @api.model
    def message_new(self, msg_dict, custom_values=None):
        custom_values = dict(custom_values or {})
        folder_id = custom_values.pop('folder_id', False) or self.env.ref('clickerp_documents.folder_inbox').id
        tags = custom_values.pop('tag_ids', [])
        attachments = msg_dict.get('attachments') or []
        author = msg_dict.get('author_id')
        owner = self.env['res.users']
        if author:
            owner = self.env['res.users'].sudo().search([('partner_id', '=', author)], limit=1)
        base = {'folder_id': folder_id, 'tag_ids': tags, 'partner_id': author or False,
                'owner_id': owner.id or self.env.uid}
        created = self.browse()
        for att in attachments:
            fname, content = att[0], att[1]
            if isinstance(content, str):
                content = content.encode()
            created |= self.sudo().create(dict(base, name=fname, datas=base64.b64encode(content or b'').decode()))
        if not created:
            created = self.sudo().create(dict(base, name=msg_dict.get('subject') or self.env._('Email Tanpa Subjek'),
                                              type='url' if False else 'binary'))
        return created[:1]

    def message_update(self, msg_dict, update_vals=None):
        return True
