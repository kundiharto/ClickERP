"""Permintaan Kreatif diperluas menjadi Permintaan Layanan: tahu asalnya, tahu jenis hasilnya, dan mengikuti hasil itu.

Materi tetap memakai alur Studio Kreatif. Konten dan halaman website tidak punya persetujuan kedua di sini: statusnya dibaca dari kontennya atau publikasinya."""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, sealed

from ..lib import registry

PI_USER = 'clickerp_pi_core.group_pi_user'
CREATIVE, CONTENT = 'clickerp_pi_core.group_pi_creative', 'clickerp_pi_core.group_pi_content'
CLOSED = ('delivered', 'cancelled')
WAITING = ('new', 'brief_ready')
# diisi registri saat diminta
ORIGIN_FIELDS = ('service_code', 'origin_model', 'origin_id', 'request_note', 'result_base')
RESULT_FIELDS = ('content_ids', 'publication_ids', 'page_ids', 'website_ids')
PROGRESS = {'new': 'Menunggu dikerjakan', 'brief_ready': 'Menunggu dikerjakan', 'in_production': 'Sedang dikerjakan', 'review': 'Sedang diperiksa', 'revision': 'Sedang diperbaiki',
            'approved': 'Disetujui, segera diserahkan', 'delivered': 'Selesai', 'cancelled': 'Dibatalkan'}
# tampilan bagi pemohon tanpa peran PI: brief, aset, dan harga tidak boleh ikut dimuat
REQUESTER_VIEWS = {'form': 'clickerp_publish.view_my_request_form', 'list': 'clickerp_publish.view_my_request_list', 'kanban': 'clickerp_publish.view_my_request_kanban',
                   'search': 'clickerp_publish.view_my_request_search'}
FLOW = ['brief_ready', 'in_production', 'review', 'approved', 'delivered']
CONTENT_FLOW = {'idea': 'brief_ready', 'planned': 'brief_ready', 'drafting': 'in_production', 'update_needed': 'in_production', 'review': 'review', 'approved': 'approved',
                'scheduled': 'approved', 'published': 'delivered'}
LIVE_PAGE = ('published', 'stale')


class CreativeRequest(models.Model):
    _inherit = 'pi.creative.request'
    _description = 'Permintaan Layanan'
    _mail_post_access = 'read'      # pemohon bisa menjawab pertanyaan pelaksana di permintaannya sendiri

    service_code = fields.Selection(lambda self: registry.choices(), 'Layanan', readonly=True, copy=False, index=True)
    result_kind = fields.Selection(registry.RESULTS, 'Jenis Hasil', compute='_compute_result_kind', store=True)
    origin_model = fields.Char('Jenis Dokumen Asal', readonly=True, copy=False)
    origin_id = fields.Many2oneReference('ID Dokumen Asal', model_field='origin_model', readonly=True, copy=False)
    origin_name = fields.Char('Diminta dari', compute='_compute_origin_name')
    request_note = fields.Text('Kebutuhan Pemohon', readonly=True, copy=False)
    progress = fields.Char('Keadaan', compute='_compute_progress')
    is_mine = fields.Boolean(compute='_compute_is_mine')
    content_ids = fields.Many2many('pi.content', 'pi_creative_request_content_rel', 'request_id', 'content_id', 'Konten', copy=False,
                                   help='Statusnya mengikuti konten ini. Persetujuannya cukup sekali, di versi kontennya.')
    publication_ids = fields.Many2many('pi.publication', 'pi_creative_request_publication_rel', 'request_id', 'publication_id', 'Publikasi', copy=False)
    page_ids = fields.Many2many('pi.product.website', 'pi_creative_request_page_rel', 'request_id', 'page_id', 'Halaman Produk', copy=False)
    website_ids = fields.Many2many('pi.website', 'pi_creative_request_website_rel', 'request_id', 'website_id', 'Website Tujuan', copy=False,
                                   help='Permintaan selesai setelah semua produknya tayang di semua website ini. Kosong: cukup tayang di salah satu website.')
    result_base = fields.Json(readonly=True, copy=False)        # versi yang sudah tayang sebelum diminta, supaya tidak dianggap hasilnya
    result_html = fields.Html('Hasil', compute='_compute_result_html', compute_sudo=True, sanitize=False)

    # ------------------------------------------------------------------ hitung
    @api.depends('service_code')
    def _compute_result_kind(self):
        for rec in self:
            service = registry.SERVICES.get(rec.service_code)
            rec.result_kind = service.result if service else registry.ASSET

    @api.depends('origin_model', 'origin_id')
    @api.depends_context('uid')
    def _compute_origin_name(self):
        for rec in self:
            source = rec._origin_record()
            if source is None:
                rec.origin_name = False
                continue
            kind = self.env['ir.model']._get(source._name).name
            readable = source and source.has_access('read')
            rec.origin_name = f'{kind} · {source.display_name}' if readable else self.env._('%s yang tidak bisa Anda buka', kind)

    def _origin_record(self):
        """Dokumen asal dengan hak pengguna yang sedang membaca, atau None."""
        self.ensure_one()
        if not self.origin_model or self.origin_model not in self.env:
            return None
        return self.env[self.origin_model].with_user(self.env.user).browse(self.origin_id).exists()

    @api.depends('state')
    def _compute_progress(self):
        for rec in self:
            rec.progress = PROGRESS.get(rec.state, '')

    @api.depends('requester_id')
    @api.depends_context('uid')
    def _compute_is_mine(self):
        for rec in self:
            rec.is_mine = rec.requester_id == self.env.user

    def _approved_assets(self):
        self.ensure_one()
        return self.sudo().asset_ids.filtered(lambda a: a.pi_creative_state == 'approved')

    @api.depends('asset_ids.pi_creative_state', 'content_ids.state', 'result_base', 'publication_ids.state', 'publication_ids.url', 'page_ids.url', 'page_ids.broken')
    def _compute_result_html(self):
        """Hasil bagi pemohon: aset yang disetujui dan halaman yang tayang. Draf tidak pernah keluar lewat sini."""
        row = Markup('<li><a href="%s" target="_blank" rel="noopener noreferrer">%s</a> <span class="text-muted">%s</span></li>')
        for rec in self:
            rows = [row % (asset.url if asset.type == 'url' else f'/clickerp_publish/hasil/{rec.id}/{asset.id}', asset.name, asset.pi_asset_type_id.name or '') for asset in rec._approved_assets()]
            old = {version for base in (rec.result_base or {}).values() for version in base['live']}       # halaman sebelum diminta bukan hasilnya
            live = (rec.publication_ids | rec.content_ids.publication_ids).filtered(lambda p: p.state in LIVE_PAGE and p.url and p.content_version_id.id not in old)
            rows += [row % (pub.url, pub.content_id.title, pub.website_id.name) for pub in live]
            rows += [row % (page.url, page.product_tmpl_id.name, page.website_id.name) for page in rec.page_ids if page.url and not page.broken and page.url not in live.mapped('url')]
            rec.result_html = Markup('<ul class="mb-0">%s</ul>') % Markup('').join(rows) if rows else False

    @api.depends('result_kind', 'service_code')
    def _compute_blocker(self):
        """Konten dan halaman website punya syaratnya sendiri di tempatnya."""
        follows = self.filtered(lambda r: r.result_kind != registry.ASSET)
        follows.blocker = False
        super(CreativeRequest, self - follows)._compute_blocker()

    # ------------------------------------------------------------------ syarat produk
    def _needs_product(self):
        """Permintaan lama tanpa layanan tetap memakai aturan lamanya."""
        self.ensure_one()
        service = registry.SERVICES.get(self.service_code)
        return service.needs_product if service else super()._needs_product()

    def _on_brief_ready(self, brief):
        if self.result_kind == registry.ASSET:
            return super()._on_brief_ready(brief)

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        if is_internal(self.env):
            return super().create(vals_list)
        model, vals_list = sealed(self, vals_list, {*ORIGIN_FIELDS, *RESULT_FIELDS})
        return super(CreativeRequest, model).create(vals_list).with_env(self.env)

    def write(self, vals):
        if not is_internal(self.env):
            if set(ORIGIN_FIELDS) & set(vals):
                raise AccessError(self.env._('Layanan dan asalnya dicatat saat diminta, jadi tidak bisa diubah.'))
            if set(RESULT_FIELDS) & set(vals) and not (self.env.su or self.env.user.has_group(CREATIVE) or self.env.user.has_group(CONTENT)):
                raise AccessError(self.env._('Hanya tim Kreatif atau Konten yang menautkan hasilnya.'))
        if vals.get('assignee_id'):
            self._check_worker(self.env['res.users'].browse(vals['assignee_id']))
        before = {rec.id: rec.state for rec in self} if 'state' in vals else {}
        res = super().write(vals)
        if before:
            moved = self.filtered(lambda r: r.state != before[r.id])
            moved.filtered(lambda r: r.state == 'delivered')._service_done()
            moved.filtered(lambda r: r.state == 'cancelled')._service_cancelled()
            moved._hand_over()
            moved._share_sources()
        if 'assignee_id' in vals:
            self._give_content_owner()
            self._share_sources()
        if 'content_ids' in vals:
            self._note_base()
        if {*RESULT_FIELDS, 'product_ids'} & set(vals):
            self._follow_results()
        return res

    # ------------------------------------------------------------------ pelaksana
    def _check_worker(self, user):
        """Konten dan halaman website dikerjakan di modul Konten, jadi orang lain hanya akan ditolak di sana."""
        for rec in self.filtered(lambda r: r.service_code and r.result_kind != registry.ASSET):
            if not user.sudo().has_group(registry.WORKERS[rec.result_kind]):
                raise UserError(self.env._('%(u)s belum berperan Konten & Web, jadi belum bisa mengerjakan %(n)s. Pilih orang lain, atau beri dulu perannya.', u=user.sudo().name, n=rec.name))

    def _give_content_owner(self):
        """Konten yang belum bertuan mengikuti pelaksananya. Penulis yang sudah ada tidak ditimpa."""
        for rec in self.sudo().filtered(lambda r: r.result_kind == registry.CONTENT and r.assignee_id and r.state not in CLOSED):
            rec.content_ids.filtered(lambda c: not c.owner_id).write({'owner_id': rec.assignee_id.id})
        self._hand_over()

    def _hand_over(self):
        """Begitu kontennya ditulis dan bertuan, kontennya yang menjadi pekerjaannya. Pengingat di permintaannya tidak diperlukan lagi."""
        self.sudo().filtered(lambda r: r.result_kind == registry.CONTENT and r.state in ('in_production', 'review', 'approved')
                             and r.content_ids and all(r.content_ids.mapped('owner_id')))._close_worker_activities()

    def _share_sources(self):
        """Pelaksana membaca berkas yang ikut dibawa walau tidak boleh membuka dokumen asalnya. Izinnya dicabut saat pelaksananya berganti atau permintaannya tutup."""
        Permission = self.env['clickerp.documents.permission'].sudo()
        for rec in self.sudo().filtered('origin_model'):
            worker = rec.assignee_id if rec.state not in CLOSED else rec.assignee_id.browse()
            given = Permission.search([('service_request_id', '=', rec.id)])
            stale = given.filtered(lambda p: p.partner_id != worker.partner_id)
            stale.unlink()
            if worker:
                files = rec.brief_ids.source_asset_ids.filtered(lambda d: d.res_model == rec.origin_model and d.res_id == rec.origin_id)
                closed = files.filtered(lambda d: not d.with_user(worker).has_access('read'))
                Permission.create([{'document_id': file.id, 'partner_id': worker.partner_id.id, 'role': 'view', 'service_request_id': rec.id} for file in closed])

    # ------------------------------------------------------------------ alur
    def _refuse_studio_flow(self):
        for rec in self.filtered(lambda r: r.result_kind != registry.ASSET):
            raise UserError(self.env._('Status %(n)s mengikuti %(k)s. Kerjakan di sana.', n=rec.name, k=self.env._('kontennya') if rec.result_kind == registry.CONTENT else self.env._('halaman websitenya')))

    def action_start(self):
        self._refuse_studio_flow()
        return super().action_start()

    def action_submit_review(self):
        self._refuse_studio_flow()
        return super().action_submit_review()

    def action_deliver(self):
        self._refuse_studio_flow()
        return super().action_deliver()

    def action_reopen(self):
        res = super().action_reopen()
        for rec in self.filtered(lambda r: r.result_kind != registry.ASSET and r.state == 'new'):
            rec._set_state('brief_ready')
            rec.sudo().content_ids.filtered(lambda c: c.state == 'archived').action_restore()      # ikut diarsipkan saat dibatalkan
            rec._follow_results()
        return res

    def action_withdraw(self):
        """Pemohon menarik permintaannya sendiri selama belum dikerjakan."""
        for rec in self:
            rec.check_access('read')
            if rec.requester_id != self.env.user:
                raise AccessError(self.env._('Hanya pemohonnya yang bisa menarik permintaan ini.'))
            if rec.state not in WAITING:
                raise UserError(self.env._('Permintaan ini sudah dikerjakan. Tulis pesan kepada pelaksananya.'))
            rec.sudo().action_cancel()
        return True

    # ------------------------------------------------------------------ mengikuti hasilnya
    def _start_content(self):
        """Buat kontennya, atau tautkan yang sudah tayang bila layanannya memang memperbaiki yang ada."""
        self.ensure_one()
        service, Content = registry.SERVICES[self.service_code], self.env['pi.content'].sudo().with_context(mail_create_nosubscribe=True)
        found = self._content_to_improve() if service.reuse else Content
        worker = self.assignee_id.filtered(lambda u: u.has_group(CONTENT))
        found = found or Content.create({'title': self.title, 'type': service.content_type, 'product_ids': [(6, 0, self.product_ids.ids)], 'owner_id': worker.id, 'due_date': self.due_date,
                                         'company_id': self.company_id.id, 'website_ids': False, 'planned_date': False})
        internal(self.sudo()).write({'content_ids': [(6, 0, found.ids)]})

    def _content_to_improve(self):
        """Satu konten yang sudah tayang: halaman produknya lebih dulu, lalu yang membahas paling banyak produk yang diminta. Tim Konten bisa menggantinya di permintaannya."""
        found = self.env['pi.content'].sudo().search([('product_ids', 'in', self.product_ids.ids), ('company_id', '=', self.company_id.id), ('state', 'in', ('published', 'update_needed'))])
        return found.sorted(lambda c: (c.type != 'product', -len(c.product_ids & self.product_ids), len(c.product_ids), -c.id))[:1]

    def _note_base(self):
        """Catat versi yang sudah ada sebelum diminta, supaya halaman lama tidak dianggap hasilnya."""
        for rec in self.sudo():
            base, asked = rec.result_base or {}, rec.create_date
            fresh = {str(c.id): base.get(str(c.id)) or {
                'live': c.publication_ids.filtered(lambda p: p.state in LIVE_PAGE and p.published_at and p.published_at <= asked).content_version_id.ids,
                'last': c.version_ids.filtered(lambda v: v.create_date <= asked).sorted('version_no')[-1:].id} for c in rec.content_ids}
            if fresh != base:
                internal(rec).write({'result_base': fresh})

    def _content_state(self, content):
        """Konten yang sudah tayang sebelum diminta baru dianggap dikerjakan setelah versi barunya ada, dan selesai setelah versi itu tayang."""
        base = (self.result_base or {}).get(str(content.id)) or {'live': [], 'last': False}
        if content.state == 'published':
            now = content.publication_ids.filtered(lambda p: p.state in LIVE_PAGE).content_version_id
            return 'delivered' if set(now.ids) - set(base['live']) else 'brief_ready'
        if content.state == 'update_needed' and content.current_version_id.id == base['last']:
            return 'brief_ready'
        return CONTENT_FLOW.get(content.state)

    def _barred_places(self):
        """{(produk, website)} yang direncanakan tidak tampil. Tidak ditunggu, dan tidak dihitung sebagai hasil."""
        rows = self.env['pi.product.website'].sudo().search([('product_tmpl_id', 'in', self.product_ids.ids), ('intent', '=', 'do_not_publish')])
        return {(row.product_tmpl_id, row.website_id) for row in rows}

    def _live_places(self):
        """{(produk, website)} yang sudah tayang untuk permintaan ini."""
        products, places = self.product_ids, set()
        if self.website_ids:
            pubs = self.env['pi.publication'].sudo().search([('content_id.product_ids', 'in', products.ids), ('website_id', 'in', self.website_ids.ids), ('state', 'in', LIVE_PAGE)])
            pages = self.env['pi.product.website'].sudo().search([('product_tmpl_id', 'in', products.ids), ('website_id', 'in', self.website_ids.ids)])
        else:
            pubs, pages = self.publication_ids.filtered(lambda p: p.state in LIVE_PAGE), self.page_ids
        for pub in pubs:
            places |= {(product, pub.website_id) for product in pub.content_id.product_ids & products}
        return places | {(page.product_tmpl_id, page.website_id) for page in pages if page.url and not page.broken}

    def _followed_state(self):
        self.ensure_one()
        if self.result_kind == registry.CONTENT:
            states = [state for state in map(self._content_state, self.content_ids) if state]
            return min(states, key=FLOW.index) if states else 'brief_ready'
        barred = self._barred_places()
        places = self._live_places() - barred
        if self.website_ids:
            wanted = {(product, site) for product in self.product_ids for site in self.website_ids} - barred
            done = bool(wanted) and wanted <= places
        else:
            done = bool(self.product_ids) and {product for product, _site in places} >= set(self.product_ids)
        return 'delivered' if done else 'in_production' if places or self.website_ids else 'brief_ready'

    def _follow_results(self):
        for rec in self.sudo().filtered(lambda r: r.result_kind != registry.ASSET and r.state not in CLOSED):
            state = rec._followed_state()
            if state != rec.state:
                rec._set_state(state)

    # ------------------------------------------------------------------ kabar
    def _close_worker_activities(self, feedback=False):
        todo = self.env.ref('mail.mail_activity_data_todo')
        for rec in self.sudo():
            mine = rec.activity_ids.filtered(lambda a: a.activity_type_id == todo and a.user_id == rec.assignee_id)
            if mine:
                mine.action_feedback(feedback=feedback or '')

    def _tell_requester(self, subject, body):
        self.ensure_one()
        user = self.requester_id
        if user.active and not user.share and user != self.env.user:
            self.message_notify(partner_ids=user.partner_id.ids, subject=subject, body=body)

    def _service_done(self):
        """Pemohon dikabari, dokumen asal mendapat satu catatan, dan aktivitas pelaksananya ditutup."""
        for rec in self.sudo():
            label = dict(registry.choices()).get(rec.service_code) or rec.title
            rec._close_worker_activities(self.env._('Hasilnya sudah diserahkan.'))
            rec._tell_requester(self.env._('Selesai: %s', rec.title), Markup('<p>%s</p>%s') % (self.env._('%(s)s yang Anda minta (%(n)s) sudah selesai.', s=label, n=rec.name), rec.result_html or ''))
            source = rec._origin_record()
            if source:
                source._service_note(self.env._('%(s)s sudah selesai (%(n)s). Hasilnya ada di tombol “Layanan berjalan”.', s=label, n=rec.name))

    def _service_cancelled(self):
        for rec in self.sudo():
            rec.activity_ids.filtered(lambda a: a.user_id == rec.assignee_id).unlink()
            rec._tell_requester(self.env._('Dibatalkan: %s', rec.title), Markup('<p>%s</p>') % self.env._('%(n)s dibatalkan oleh %(u)s.', n=rec.name, u=self.env.user.name))
            ideas = rec.content_ids.filtered(lambda c: c.state in ('idea', 'planned') and not c.version_ids)
            shared = self.search([('content_ids', 'in', ideas.ids), ('state', 'not in', CLOSED)]).sudo().content_ids
            (ideas - shared).action_archive_content()       # ide yang dibuat untuk permintaan ini saja

    # ------------------------------------------------------------------ layar
    @api.model
    def get_view(self, view_id=None, view_type='form', **options):
        """Pemohon tanpa peran PI selalu mendapat tampilan sederhana, dari tautan mana pun ia datang."""
        if view_type in REQUESTER_VIEWS and not self.env.user._is_superuser() and not self.env.user.has_group(PI_USER):
            origin = self.env.ref('clickerp_publish.view_request_origin_list')
            view_id = view_id if view_id == origin.id else self.env.ref(REQUESTER_VIEWS[view_type]).id
        return super().get_view(view_id, view_type, **options)

    def action_open_origin(self):
        self.ensure_one()
        source = self._origin_record()
        if not source:
            raise UserError(self.env._('Dokumen asalnya sudah tidak ada.'))
        source.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': source._name, 'res_id': source.id, 'views': [(False, 'form')]}

    def action_open_contents(self):
        """Buka kontennya. Bila idenya sudah dihapus orang, dibuatkan lagi supaya permintaannya tidak buntu."""
        self.ensure_one()
        if not self.content_ids and self.result_kind == registry.CONTENT and self.state not in CLOSED:
            if not self.env.user.has_group(CONTENT):
                raise AccessError(self.env._('Kontennya belum ada. Minta tim Konten & Web membuatnya.'))
            self._start_content()
        action = {'type': 'ir.actions.act_window', 'name': self.env._('Konten: %s', self.name), 'res_model': 'pi.content', 'views': [(False, 'list'), (False, 'form')],
                  'domain': [('id', 'in', self.content_ids.ids)]}
        return {**action, 'views': [(False, 'form')], 'res_id': self.content_ids.id} if len(self.content_ids) == 1 else action

    def action_plan_websites(self):
        """Tetapkan website tujuannya, beserta rencana tampil produknya."""
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tetapkan Rencana Tampil'), 'res_model': 'clickerp.publish.plan', 'views': [(False, 'form')], 'target': 'new',
                'context': {'default_request_id': self.id, 'default_product_ids': [(6, 0, self.product_ids.ids)], 'default_website_ids': [(6, 0, self.website_ids.ids)]}}
