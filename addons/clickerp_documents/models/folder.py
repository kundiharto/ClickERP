import base64
import io
import json
import re
import uuid

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_ai.models.ai_core import NOT_CONFIGURED

ACCESS = [('none', 'Tidak Ada'), ('view', 'Penampil'), ('edit', 'Editor')]


class DocumentFolder(models.Model):
    _name = 'clickerp.documents.folder'
    _description = 'Folder Dokumen'
    _inherit = ['mail.alias.mixin.optional', 'mail.thread']
    _parent_name = 'parent_id'
    _parent_store = True
    _order = 'sequence, name'

    name = fields.Char('Nama', required=True, tracking=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    parent_id = fields.Many2one('clickerp.documents.folder', 'Folder Induk', ondelete='restrict', index=True)
    parent_path = fields.Char(index=True)
    child_ids = fields.One2many('clickerp.documents.folder', 'parent_id', 'Sub-folder')
    section = fields.Selection([('company', 'Perusahaan'), ('drive', 'Drive Saya')], 'Bagian',
                               compute='_compute_section', store=True, recursive=True)
    owner_id = fields.Many2one('res.users', 'Pemilik', default=lambda s: s.env.user, index=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)
    trash_date = fields.Datetime('Dibuang Pada', readonly=True, copy=False)

    # akses
    is_drive_root = fields.Boolean('Akar Drive Saya', default=False, readonly=True)
    access_internal = fields.Selection(
        [('inherit', 'Ikuti Folder Induk')] + ACCESS, 'Akses Pengguna Internal', default='inherit', required=True)
    effective_internal = fields.Selection(ACCESS, string='Akses yang Berlaku', compute='_compute_effective_internal', store=True, recursive=True)
    group_ids = fields.Many2many('res.groups', 'clickerp_doc_folder_group_rel', 'folder_id', 'group_id', string='Hanya untuk Peran',
                                 help='Akses Pengguna Internal hanya berlaku bagi pemegang peran ini. Kosong = mengikuti folder induk, atau semua '
                                      'pengguna internal. Orang di daftar Izin tetap bisa membuka.')
    effective_group_ids = fields.Many2many('res.groups', 'clickerp_doc_folder_eff_group_rel', 'folder_id', 'group_id', compute='_compute_effective_group_ids',
                                           store=True, recursive=True, string='Peran yang Berlaku')
    auto_created = fields.Boolean('Dibuat Sentralisasi File', readonly=True, copy=False)
    link_access = fields.Selection([('none', 'Tidak Ada'), ('view', 'Penampil')], 'Akses Lewat Tautan',
                                   default='none', required=True)
    access_token = fields.Char(copy=False, default=lambda s: uuid.uuid4().hex, index=True)
    share_url = fields.Char('Tautan Berbagi', compute='_compute_share_url')
    permission_ids = fields.One2many('clickerp.documents.permission', 'folder_id', 'Izin')
    viewer_ids = fields.Many2many('res.users', 'clickerp_doc_folder_viewer_rel', 'folder_id', 'user_id',
                                  compute='_compute_users', store=True, recursive=True, string='Pengguna dengan Akses')
    editor_ids = fields.Many2many('res.users', 'clickerp_doc_folder_editor_rel', 'folder_id', 'user_id',
                                  compute='_compute_users', store=True, recursive=True, string='Pengguna dengan Hak Edit')
    favorite_user_ids = fields.Many2many('res.users', 'clickerp_doc_folder_fav_rel', 'folder_id', 'user_id',
                                         string='Diberi Bintang oleh')
    is_favorite = fields.Boolean(compute='_compute_is_favorite')

    description = fields.Text('Deskripsi')
    document_ids = fields.One2many('clickerp.documents.document', 'folder_id', 'Dokumen')
    document_count = fields.Integer(compute='_compute_document_count')
    default_tag_ids = fields.Many2many('clickerp.documents.tag', 'clickerp_doc_folder_tag_rel', 'folder_id', 'tag_id',
                                       string='Label Bawaan (alias email)')
    server_action_ids = fields.Many2many('ir.actions.server', 'clickerp_doc_folder_action_rel', 'folder_id', 'action_id',
                                         string='Aksi Pilihan',
                                         domain="[('model_id.model', '=', 'clickerp.documents.document')]",
                                         help='Tombol aksi yang dapat dijalankan pada dokumen di folder ini.')

    # ------------------------------------------------------------------ compute
    @api.depends('parent_id.section', 'is_drive_root')
    def _compute_section(self):
        for rec in self:
            rec.section = 'drive' if rec.is_drive_root else (rec.parent_id.section or 'company')

    @api.depends('access_internal', 'parent_id.effective_internal', 'section')
    def _compute_effective_internal(self):
        for rec in self:
            if rec.section == 'drive':
                rec.effective_internal = 'none'
            elif rec.access_internal != 'inherit':
                rec.effective_internal = rec.access_internal
            else:
                rec.effective_internal = rec.parent_id.effective_internal or 'view'

    @api.depends('group_ids', 'parent_id.effective_group_ids')
    def _compute_effective_group_ids(self):
        for rec in self:
            rec.effective_group_ids = rec.group_ids or rec.parent_id.effective_group_ids

    def _internal_can_edit(self):
        """Apakah pengguna saat ini boleh mengedit isi folder lewat akses internal. Pembatas peran tidak berlaku bagi Administrator Dokumen."""
        self.ensure_one()
        folder = self.sudo()
        return folder.effective_internal == 'edit' and (
            not folder.effective_group_ids or self.env.user.has_group('clickerp_documents.group_documents_manager') or bool(folder.effective_group_ids & self.env.user.all_group_ids))

    @api.depends('owner_id', 'parent_id.viewer_ids', 'parent_id.editor_ids', 'permission_ids.role',
                 'permission_ids.partner_id.user_ids')
    def _compute_users(self):
        for rec in self:
            editors = rec.owner_id | rec.parent_id.editor_ids
            viewers = rec.owner_id | rec.parent_id.viewer_ids
            for perm in rec.permission_ids:
                users = perm.partner_id.user_ids
                viewers |= users
                if perm.role == 'edit':
                    editors |= users
            rec.editor_ids = editors
            rec.viewer_ids = viewers | editors

    @api.depends('link_access', 'access_token')
    def _compute_share_url(self):
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url')
        for rec in self:
            rec.share_url = '%s/documents/share/%s' % (base, rec.access_token) if rec.link_access != 'none' else False

    @api.depends_context('uid')
    def _compute_is_favorite(self):
        for rec in self:
            rec.is_favorite = self.env.user in rec.favorite_user_ids

    @api.depends('document_ids')
    def _compute_document_count(self):
        data = self.env['clickerp.documents.document']._read_group([('folder_id', 'in', self.ids)], ['folder_id'], ['__count'])
        counts = {f.id: c for f, c in data}
        for rec in self:
            rec.document_count = counts.get(rec.id, 0)

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            vals_list = [{k: v for k, v in vals.items() if k != 'auto_created'} for vals in vals_list]
        for vals in vals_list:
            parent = self.browse(vals['parent_id']) if vals.get('parent_id') else self.browse()
            if parent and parent.section == 'drive' and not self.env.su:
                if self.env.user not in parent.editor_ids:
                    raise AccessError(self.env._('Anda tidak dapat membuat folder di Drive milik pengguna lain.'))
        return super().create(vals_list)

    def _check_access_change(self, vals):
        """Hak mengedit isi folder bukan hak mengubah siapa yang boleh membukanya: aturannya sama dengan daftar Izin."""
        if self.env.su or self.env.user.has_group('clickerp_documents.group_documents_manager'):
            return
        if 'auto_created' in vals:
            raise AccessError(self.env._('Tanda folder otomatis hanya diisi oleh sistem.'))
        guarded = bool({'owner_id', 'access_internal', 'group_ids', 'link_access'} & set(vals))
        for rec in self.filtered(lambda f: self.env.user not in f.editor_ids):
            # Pemilik folder induk ikut membaca isinya, jadi memindahkan folder berisi salinan lampiran juga membuka aksesnya.
            if guarded or ('parent_id' in vals and self.env['clickerp.documents.document'].sudo().with_context(active_test=False).search_count(
                    [('folder_id', 'child_of', rec.id), ('follow_source', '=', True)], limit=1)):
                raise AccessError(self.env._('Akses folder "%s" hanya bisa diubah oleh pemiliknya, editor di daftar Izin, atau Administrator Dokumen.', rec.name))

    def write(self, vals):
        self._check_access_change(vals)
        if 'active' in vals:
            vals = dict(vals, trash_date=False if vals['active'] else fields.Datetime.now())
        if 'parent_id' in vals:
            new_parent = self.browse(vals['parent_id']) if vals['parent_id'] else self.browse()
            for rec in self:
                if new_parent and (new_parent == rec or new_parent.id in rec.search([('id', 'child_of', rec.id)]).ids):
                    raise UserError(self.env._('Folder tidak dapat dipindahkan ke dirinya sendiri atau sub-foldernya.'))
        res = super().write(vals)
        if 'active' in vals:
            descendants = self.with_context(active_test=False).search([('id', 'child_of', self.ids)]) - self
            if descendants:
                descendants.write({'active': vals['active']})
            docs = self.env['clickerp.documents.document'].with_context(active_test=False).search(
                [('folder_id', 'in', (self | descendants).ids)])
            docs.write({'active': vals['active']})
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_except_root(self):
        if any(self.mapped('is_drive_root')):
            raise UserError(self.env._('Akar Drive tidak dapat dihapus.'))

    # ------------------------------------------------------------------ alias email
    def _alias_get_creation_values(self):
        values = super()._alias_get_creation_values()
        values['alias_model_id'] = self.env['ir.model']._get_id('clickerp.documents.document')
        if self.id:
            values['alias_defaults'] = repr({
                'folder_id': self.id,
                'tag_ids': [(6, 0, self.default_tag_ids.ids)],
            })
            values['alias_contact'] = 'everyone'
        return values

    # ------------------------------------------------------------------ aksi
    @api.model
    def _get_drive_root(self, user=None):
        user = user or self.env.user
        root = self.sudo().with_context(active_test=False).search(
            [('is_drive_root', '=', True), ('owner_id', '=', user.id)], limit=1)
        if not root:
            root = self.sudo().create({'name': 'Drive %s' % user.name, 'is_drive_root': True,
                                       'owner_id': user.id, 'access_internal': 'none'})
        return root

    def action_toggle_favorite(self):
        for rec in self:
            if self.env.user in rec.favorite_user_ids:
                rec.sudo().favorite_user_ids = [(3, self.env.uid)]
            else:
                rec.sudo().favorite_user_ids = [(4, self.env.uid)]

    def action_trash(self):
        self.write({'active': False})

    def action_restore(self):
        self.with_context(active_test=False).write({'active': True})

    def action_open_documents(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('clickerp_documents.action_document')
        action['context'] = {'default_folder_id': self.id, 'search_default_folder_id': self.id}
        action['domain'] = [('folder_id', 'child_of', self.id)]
        return action

    def action_download_zip(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'target': 'self', 'url': '/documents/zip/%s' % self.id}

    @api.model
    def _cron_purge_trash(self):
        delay = self.env['ir.config_parameter'].sudo().get_int('clickerp_documents.deletion_delay', 30)
        limit = fields.Datetime.subtract(fields.Datetime.now(), days=delay)
        docs = self.env['clickerp.documents.document'].sudo().with_context(active_test=False).search(
            [('active', '=', False), ('trash_date', '!=', False), ('trash_date', '<', limit)])
        count = len(docs)
        docs.unlink()
        folders = self.sudo().with_context(active_test=False).search(
            [('active', '=', False), ('trash_date', '!=', False), ('trash_date', '<', limit)])
        # hapus dari anak ke induk
        for folder in folders.sorted(lambda f: -len(f.parent_path or '')):
            if not folder.child_ids and not folder.document_ids:
                folder.unlink()
        return count

    # ------------------------------------------------------------------ AI Auto-sort
    def _ai_snippet(self, doc):
        """Cuplikan teks singkat untuk membantu AI menentukan tujuan."""
        if not doc.datas:
            return ''
        raw = doc.datas.content
        try:
            if (doc.mimetype or '').startswith('text/'):
                return raw[:800].decode('utf-8', 'ignore')
            if doc.mimetype == 'application/pdf':
                from odoo.tools.pdf import PdfReader
                reader = PdfReader(io.BytesIO(raw))
                return (reader.pages[0].extract_text() or '')[:800] if reader.pages else ''
        except Exception:
            return ''
        return ''

    def _ai_sort_ask(self, docs, candidates):
        system = ('Anda membantu merapikan dokumen perusahaan. Pilih folder tujuan dari daftar kandidat untuk tiap dokumen '
                  'dan (opsional) label dari daftar label. Jawab HANYA JSON: '
                  '{"items": [{"id": <id dokumen>, "folder_id": <id folder atau null bila ragu>, "tags": ["label"], "reason": "singkat"}]}.')
        payload = {
            'folders': [{'id': f.id, 'path': f.display_name, 'deskripsi': f.description or ''} for f in candidates],
            'tags': self.env['clickerp.documents.tag'].search([]).mapped('name'),
            'documents': [{'id': d.id, 'nama': d.name, 'tipe': d.mimetype or '', 'cuplikan': self._ai_snippet(d)} for d in docs],
        }
        return self.env['clickerp.ai.service'].ask_json('documents.ai_sort', system, json.dumps(payload, ensure_ascii=False), max_tokens=3000)

    @api.model
    def _rule_sort(self, docs, candidates):
        """Tanpa AI: folder yang SEMUA kata namanya ada di nama berkas. Lebih dari satu yang sama cocok = tidak ditebak."""
        def words(text):
            return {w for w in re.split(r'[\W_]+', (text or '').lower()) if len(w) > 2}
        items = []
        for doc in docs:
            have = words(doc.name)
            hits = [(len(words(f.name)), f) for f in candidates if words(f.name) and words(f.name) <= have]
            best = max((n for n, _f in hits), default=0)
            top = [f for n, f in hits if n == best]
            if len(top) == 1:
                items.append({'id': doc.id, 'folder_id': top[0].id, 'tags': [], 'reason': self.env._('Nama berkas menyebut "%s".', top[0].name)})
        return {'items': items}

    def action_ai_sort(self):
        """Pindahkan dokumen di folder ini ke folder yang cocok dan beri label, memakai AI."""
        self.ensure_one()
        docs = self.env['clickerp.documents.document'].search(
            [('folder_id', '=', self.id), ('type', '=', 'binary')], limit=30)
        if not docs:
            raise UserError(self.env._('Tidak ada file di folder ini untuk diurutkan.'))
        candidates = self.search([('section', '=', 'company'), ('id', '!=', self.id)])
        by_rule = False
        try:
            result = self._ai_sort_ask(docs, candidates)
        except UserError as exc:
            if exc.args[0] != NOT_CONFIGURED:
                raise
            result, by_rule = self._rule_sort(docs, candidates), True
            if not result['items']:
                raise UserError(self.env._('Tidak ada nama berkas yang menyebut nama folder tujuan. Pindahkan manual, atau aktifkan kunci AI agar isi dokumen ikut dibaca.')) from exc
        tags = {t.name.lower(): t for t in self.env['clickerp.documents.tag'].search([])}
        moved = 0
        for item in result.get('items', []):
            doc = docs.filtered(lambda d: d.id == item.get('id'))
            if not doc:
                continue
            vals = {}
            target = candidates.filtered(lambda f: f.id == item.get('folder_id'))
            if target and (target._internal_can_edit() or self.env.user in target.editor_ids):
                vals['folder_id'] = target.id
            tag_ids = [tags[str(t).lower()].id for t in item.get('tags') or [] if str(t).lower() in tags]
            if tag_ids:
                vals['tag_ids'] = [(4, t) for t in tag_ids]
            if vals:
                doc.write(vals)
                moved += 1
                doc.message_post(body=(self.env._('Diurutkan dengan aturan. %s', item.get('reason') or '') if by_rule else self.env._('Diurutkan oleh AI. %s', item.get('reason') or '')))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': self.env._('Urutkan tanpa AI') if by_rule else self.env._('Urutkan dengan AI'), 'message': self.env._('%s dokumen dirapikan.', moved),
            'type': 'success', 'sticky': False}}
