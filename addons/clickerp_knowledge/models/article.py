import uuid

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

PERMS = [('none', 'Tanpa Akses'), ('read', 'Bisa Membaca'), ('write', 'Bisa Mengedit')]
INTERNAL = [('inherit', 'Ikuti Artikel Induk'), ('write', 'Bisa Mengedit'), ('read', 'Bisa Membaca'), ('none', 'Hanya Anggota')]
ACCESS = [('write', 'Bisa Mengedit'), ('read', 'Bisa Membaca'), ('none', 'Hanya Anggota')]
VERSION_GAP_SECONDS = 300
TRASH_DAYS = 30


class KnowledgeArticle(models.Model):
    _name = 'clickerp.knowledge.article'
    _description = 'Artikel Knowledge'
    _inherit = ['mail.thread']
    _parent_name = 'parent_id'
    _parent_store = True
    _order = 'sequence, id'

    name = fields.Char('Judul', required=True, tracking=True, default=lambda s: s.env._('Artikel Tanpa Judul'))
    icon = fields.Char('Ikon (emoji)')
    cover = fields.Binary('Sampul', attachment=True)
    body = fields.Html('Isi', sanitize=True, sanitize_attributes=False)
    sequence = fields.Integer(default=10)
    active = fields.Boolean('Aktif (tidak diarsipkan)', default=True)
    trashed = fields.Boolean('Di Sampah', default=False, copy=False, index=True)
    trash_date = fields.Datetime(copy=False, readonly=True)
    is_template = fields.Boolean('Templat', default=False)
    sop_template = fields.Boolean('Templat prosedur (SOP)', help='Artikel yang dibuat dari templat ini langsung "Bisa Membaca" bagi yang lain, supaya '
                                                                 'prosedurnya tidak berubah tanpa sepengetahuan pemiliknya. Pemiliknya tetap bisa mengubah isi dan aksesnya.')
    parent_id = fields.Many2one('clickerp.knowledge.article', 'Artikel Induk', ondelete='restrict', index=True)
    parent_path = fields.Char(index=True)
    child_ids = fields.One2many('clickerp.knowledge.article', 'parent_id', 'Artikel Anak')
    child_count = fields.Integer(compute='_compute_child_count')
    owner_id = fields.Many2one('res.users', 'Pemilik', default=lambda s: s.env.user, index=True, tracking=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)

    # akses
    internal_permission = fields.Selection(INTERNAL, 'Akses Umum (Pengguna Internal)', default='inherit', required=True, tracking=True)
    # Pengaturan perusahaan disalin saat artikel dibuat, jadi menggantinya tidak mengubah artikel yang sudah ada. Kosong (artikel lama) = Bisa Mengedit.
    root_access = fields.Selection(ACCESS, 'Akses Tanpa Artikel Induk', readonly=True, copy=False)
    effective_internal = fields.Selection(ACCESS, compute='_compute_effective_internal', store=True, recursive=True)
    member_ids = fields.One2many('clickerp.knowledge.member', 'article_id', 'Anggota')
    viewer_ids = fields.Many2many('res.users', 'clickerp_kn_viewer_rel', 'article_id', 'user_id', compute='_compute_users',
                                  store=True, recursive=True, string='Pengguna dengan Akses')
    editor_ids = fields.Many2many('res.users', 'clickerp_kn_editor_rel', 'article_id', 'user_id', compute='_compute_users',
                                  store=True, recursive=True, string='Pengguna dengan Hak Edit')
    denied_ids = fields.Many2many('res.users', 'clickerp_kn_denied_rel', 'article_id', 'user_id', compute='_compute_users',
                                  store=True, recursive=True, string='Pengguna Diblokir')
    category = fields.Selection([('workspace', 'Ruang Kerja'), ('shared', 'Dibagikan'), ('private', 'Pribadi')],
                                compute='_compute_category', store=True)
    user_permission = fields.Selection(PERMS, compute='_compute_user_permission')
    can_edit = fields.Boolean(compute='_compute_user_permission')

    favorite_user_ids = fields.Many2many('res.users', 'clickerp_kn_fav_rel', 'article_id', 'user_id', string='Favorit Dari')
    is_favorite = fields.Boolean(compute='_compute_is_favorite')

    share_to_web = fields.Boolean('Bagikan ke Web', tracking=True)
    share_token = fields.Char(copy=False, default=lambda s: uuid.uuid4().hex, index=True)
    share_url = fields.Char(compute='_compute_share_url')

    child_properties_definition = fields.PropertiesDefinition('Definisi Properti Anak')
    article_properties = fields.Properties('Properti', definition='parent_id.child_properties_definition', copy=True)
    version_ids = fields.One2many('clickerp.knowledge.version', 'article_id', 'Versi')
    version_count = fields.Integer(compute='_compute_version_count')

    # ------------------------------------------------------------------ compute
    @api.depends('child_ids')
    def _compute_child_count(self):
        for rec in self:
            rec.child_count = len(rec.child_ids)

    @api.depends('internal_permission', 'parent_id.effective_internal', 'root_access')
    def _compute_effective_internal(self):
        for rec in self:
            if rec.internal_permission != 'inherit':
                rec.effective_internal = rec.internal_permission
            else:
                rec.effective_internal = rec.parent_id.effective_internal or rec.root_access or 'write'

    @api.depends('owner_id', 'parent_id.viewer_ids', 'parent_id.editor_ids', 'parent_id.denied_ids',
                 'member_ids.permission', 'member_ids.partner_id.user_ids')
    def _compute_users(self):
        for rec in self:
            viewers, editors = rec.owner_id | rec.parent_id.viewer_ids, rec.owner_id | rec.parent_id.editor_ids
            denied = rec.parent_id.denied_ids
            for member in rec.member_ids:
                users = member.partner_id.user_ids
                if member.permission == 'none':
                    denied |= users
                    viewers -= users
                    editors -= users
                else:
                    denied -= users
                    viewers |= users
                    if member.permission == 'write':
                        editors |= users
            rec.viewer_ids = viewers | editors
            rec.editor_ids = editors
            rec.denied_ids = denied - rec.owner_id

    @api.depends('effective_internal', 'viewer_ids', 'owner_id')
    def _compute_category(self):
        for rec in self:
            if rec.effective_internal != 'none':
                rec.category = 'workspace'
            elif rec.viewer_ids <= rec.owner_id:
                rec.category = 'private'
            else:
                rec.category = 'shared'

    @api.depends_context('uid')
    @api.depends('effective_internal', 'viewer_ids', 'editor_ids', 'denied_ids')
    def _compute_user_permission(self):
        user = self.env.user
        manager = user.has_group('base.group_system')
        for rec in self:
            if manager or user in rec.editor_ids or (rec.effective_internal == 'write' and user not in rec.denied_ids):
                perm = 'write'
            elif user in rec.viewer_ids or (rec.effective_internal == 'read' and user not in rec.denied_ids):
                perm = 'read'
            else:
                perm = 'none'
            rec.user_permission = perm
            rec.can_edit = perm == 'write'

    @api.depends_context('uid')
    def _compute_is_favorite(self):
        for rec in self:
            rec.is_favorite = self.env.user in rec.favorite_user_ids

    @api.depends('share_to_web', 'share_token')
    def _compute_share_url(self):
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url')
        for rec in self:
            rec.share_url = '%s/knowledge/share/%s' % (base, rec.share_token) if rec.share_to_web else False

    @api.depends('version_ids')
    def _compute_version_count(self):
        data = self.env['clickerp.knowledge.version'].sudo()._read_group([('article_id', 'in', self.ids)], ['article_id'], ['__count'])
        counts = {a.id: c for a, c in data}
        for rec in self:
            rec.version_count = counts.get(rec.id, 0)

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            parent = self.browse(vals['parent_id']) if vals.get('parent_id') else self.browse()
            if parent and not self.env.su and parent.user_permission != 'write':
                raise AccessError(self.env._('Anda tidak punya hak edit pada artikel induk "%s".', parent.name))
            company = self.env['res.company'].browse(vals['company_id']) if vals.get('company_id') else self.env.company
            vals['root_access'] = company.sudo().knowledge_access
        return super().create(vals_list)

    def write(self, vals):
        if 'body' in vals and not self.env.context.get('kn_no_version'):
            for rec in self:
                if rec.body and vals['body'] != rec.body:
                    rec._snapshot()
        if 'parent_id' in vals:
            new_parent = self.browse(vals['parent_id']) if vals['parent_id'] else self.browse()
            for rec in self:
                if new_parent and (new_parent == rec or str(rec.id) in (new_parent.parent_path or '').split('/')[:-1]):
                    raise UserError(self.env._('Artikel tidak dapat dipindahkan ke dirinya sendiri atau anaknya.'))
        if 'trashed' in vals:
            vals = dict(vals, trash_date=fields.Datetime.now() if vals['trashed'] else False)
        res = super().write(vals)
        if ('trashed' in vals or 'active' in vals) and not self.env.context.get('kn_cascade'):
            flag = {k: vals[k] for k in ('trashed', 'trash_date', 'active') if k in vals}
            descendants = self.with_context(active_test=False).search([('id', 'child_of', self.ids)]) - self
            if descendants:
                descendants.with_context(kn_cascade=True).write(flag)
        return res

    # ------------------------------------------------------------------ versi
    def _snapshot(self, force=False):
        self.ensure_one()
        last = self.sudo().version_ids.sorted('id')[-1:]
        now = fields.Datetime.now()
        if force or not last or (now - last.date).total_seconds() > VERSION_GAP_SECONDS:
            self.env['clickerp.knowledge.version'].sudo().create({
                'article_id': self.id, 'name': self.name, 'body': self.body, 'user_id': self.env.uid})

    def action_save_version(self):
        for rec in self:
            rec._snapshot(force=True)
        return True

    def action_restore_version(self, version_id):
        self.ensure_one()
        version = self.version_ids.filtered(lambda v: v.id == version_id)
        if not version:
            raise UserError(self.env._('Versi tidak ditemukan.'))
        self._snapshot(force=True)
        self.with_context(kn_no_version=True).body = version.body
        return True

    # ------------------------------------------------------------------ aksi
    def action_toggle_favorite(self):
        for rec in self:
            op = (3, self.env.uid) if self.env.user in rec.favorite_user_ids else (4, self.env.uid)
            rec.sudo().favorite_user_ids = [op]

    def action_new_child(self):
        self.ensure_one()
        child = self.create({'name': self.env._('Artikel Tanpa Judul'), 'parent_id': self.id})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': child.id, 'view_mode': 'form'}

    def action_archive_article(self):
        self.write({'active': False})
        return True

    def action_unarchive_article(self):
        self.with_context(active_test=False).write({'active': True})
        return True

    def action_trash(self):
        self.write({'trashed': True})
        return True

    def action_restore(self):
        self.with_context(active_test=False).write({'trashed': False})
        return True

    def action_add_to_templates(self):
        self.ensure_one()
        copy = self.copy({'name': self.name, 'is_template': True, 'parent_id': False, 'internal_permission': 'write',
                          'body': self.body})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': copy.id, 'view_mode': 'form'}

    def action_use_template(self):
        self.ensure_one()
        if not self.is_template:
            raise UserError(self.env._('Artikel ini bukan templat.'))
        parent = self.browse(self.env.context.get('default_parent_id') or False)
        if parent:     # di bawah artikel tertutup atau yang hanya bisa dibaca, templat tidak boleh membukanya lebih lebar
            access = 'read' if self.sop_template and parent.effective_internal == 'write' else 'inherit'
        else:
            access = 'read' if self.sop_template else self.env.company.sudo().knowledge_access
        new = self.copy({'is_template': False, 'sop_template': False, 'owner_id': self.env.uid, 'internal_permission': access, 'parent_id': parent.id})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': new.id, 'view_mode': 'form'}

    def action_open_children(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.name, 'res_model': self._name, 'view_mode': 'list,form',
                'domain': [('parent_id', '=', self.id)], 'context': {'default_parent_id': self.id}}

    def action_open_versions(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Riwayat Versi'), 'res_model': 'clickerp.knowledge.version',
                'view_mode': 'list,form', 'domain': [('article_id', '=', self.id)]}

    @api.model
    def _cron_purge_trash(self):
        limit = fields.Datetime.subtract(fields.Datetime.now(), days=TRASH_DAYS)
        old = self.sudo().with_context(active_test=False).search([('trashed', '=', True), ('trash_date', '<', limit)])
        count = len(old)
        # anak lebih dulu
        for art in old.sorted(lambda a: -len(a.parent_path or '')):
            if not (art.child_ids - old):
                art.unlink()
        return count


class KnowledgeMember(models.Model):
    _name = 'clickerp.knowledge.member'
    _description = 'Anggota Artikel'

    article_id = fields.Many2one('clickerp.knowledge.article', required=True, ondelete='cascade', index=True)
    partner_id = fields.Many2one('res.partner', 'Pengguna / Kontak', required=True)
    permission = fields.Selection(PERMS, 'Izin', default='read', required=True)

    _unique_member = models.Constraint('unique(article_id, partner_id)', 'Anggota ini sudah terdaftar pada artikel.')

    def _check_manage(self, articles):
        if self.env.su or self.env.user.has_group('base.group_system'):
            return
        for art in articles:
            if self.env.user not in art.editor_ids:
                raise AccessError(self.env._('Hanya pengguna dengan hak edit yang dapat mengatur anggota.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_manage(self.env['clickerp.knowledge.article'].browse([v['article_id'] for v in vals_list]))
        return super().create(vals_list)

    def write(self, vals):
        self._check_manage(self.article_id)
        return super().write(vals)

    def unlink(self):
        self._check_manage(self.article_id)
        return super().unlink()


class KnowledgeVersion(models.Model):
    _name = 'clickerp.knowledge.version'
    _description = 'Versi Artikel'
    _order = 'id desc'

    article_id = fields.Many2one('clickerp.knowledge.article', required=True, ondelete='cascade', index=True)
    name = fields.Char('Judul')
    body = fields.Html('Isi', sanitize=True, sanitize_attributes=False)
    user_id = fields.Many2one('res.users', 'Pengguna')
    date = fields.Datetime('Tanggal', default=fields.Datetime.now)

    def action_restore(self):
        self.ensure_one()
        return self.article_id.action_restore_version(self.id)
