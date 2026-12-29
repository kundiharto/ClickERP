"""Konten: artikel, halaman produk, materi edukasi/teknis/SEO/media sosial (Workflow Tahap I).

`state` hanya berubah lewat tombol atau sistem. Isi ada di versi (`pi.content.version`); yang sudah disetujui tidak dapat diubah."""
import json

from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, sealed

from .approval import MANAGER
from .link_target import LIVE
from .sources import SCOPE_OPEN

CONTENT = 'clickerp_pi_core.group_pi_content'
TYPES = [('product', 'Halaman / Info Produk'), ('educational', 'Edukasi'), ('technical', 'Teknis'), ('seo', 'Artikel SEO'), ('social', 'Media Sosial')]
STATES = [('idea', 'Ide'), ('planned', 'Direncanakan'), ('drafting', 'Ditulis'), ('review', 'Ditinjau'), ('approved', 'Disetujui'),
          ('scheduled', 'Terjadwal'), ('published', 'Terbit'), ('update_needed', 'Perlu Diperbarui'), ('unpublished', 'Ditarik'), ('archived', 'Diarsipkan')]
SYSTEM_FIELDS = {'state', 'name', 'update_reason'}
# tidak dapat diubah saat isi sedang ditinjau atau sudah disetujui/terbit
SCOPE_FIELDS = {'product_ids', 'asset_ids'}


class Content(models.Model):
    _name = 'pi.content'
    _description = 'Konten'
    _inherit = ['pi.owner.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = 'planned_date, id desc'

    name = fields.Char('Nomor', readonly=True, copy=False, default='Baru', index=True)
    title = fields.Char('Judul', required=True, tracking=True, help='Judul kerja, mis. "Cara kerja anemometer hot-wire".')
    type = fields.Selection(TYPES, 'Jenis', default='product', required=True, tracking=True)
    state = fields.Selection(STATES, 'Status', default='idea', readonly=True, copy=False, index=True, tracking=True, group_expand=True)
    product_ids = fields.Many2many('product.template', 'pi_content_product_rel', 'content_id', 'product_tmpl_id', string='Produk',
                                   help='Produk yang dibahas. Perubahan spesifikasi produk ini menandai konten "Perlu Diperbarui".')
    asset_ids = fields.Many2many('clickerp.documents.document', 'pi_content_asset_rel', 'content_id', 'document_id', string='Aset Dipakai',
                                 domain=[('pi_is_asset', '=', True)], help='Gambar/brosur/video dari Pustaka Aset. Harus disetujui sebelum konten terbit.')
    article_ids = fields.Many2many('clickerp.knowledge.article', 'pi_content_article_rel', 'content_id', 'article_id', string='Sumber Pengetahuan')
    website_ids = fields.Many2many('pi.website', 'pi_content_website_rel', 'content_id', 'website_id', string='Website Tujuan',
                                   help='Ikut disetujui bersama isinya. Sesudah diajukan, website boleh dikurangi; menambahkannya perlu versi baru.')
    owner_id = fields.Many2one('res.users', 'Penulis', default=lambda s: s.env.user, domain=[('share', '=', False)], tracking=True)
    due_date = fields.Date('Tenggat Tulisan')
    planned_date = fields.Date('Rencana Terbit', tracking=True, index=True, help='Tanggal pada Kalender Konten. Saat tiba, sumber diperiksa ulang.')
    keywords = fields.Char('Kata Kunci', help='Pisahkan dengan koma, yang utama di depan. Ikut disetujui bersama isinya.')
    publish_warning = fields.Text('Perhatikan Sebelum Terbit', compute='_compute_publish_warning')
    update_reason = fields.Text('Alasan Perlu Diperbarui', readonly=True, copy=False)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company, required=True)
    version_ids = fields.One2many('pi.content.version', 'content_id', 'Versi')
    publication_ids = fields.One2many('pi.publication', 'content_id', 'Publikasi')
    current_version_id = fields.Many2one('pi.content.version', 'Versi Terakhir', compute='_compute_versions')
    approved_version_id = fields.Many2one('pi.content.version', 'Versi Disetujui', compute='_compute_versions')
    version_count = fields.Integer('Jumlah Versi', compute='_compute_versions')
    publication_count = fields.Integer('Jumlah Publikasi', compute='_compute_publication_count')
    commercial_dependency = fields.Selection([('none', 'Tanpa'), ('technical_only', 'Persetujuan teknis produk'), ('price', 'Harga/ketentuan disetujui')],
                                             'Ketergantungan Komersial', compute='_compute_dependency')
    product_facts = fields.Html('Fakta Produk', compute='_compute_product_facts', sanitize=False)

    @api.depends('version_ids.state', 'version_ids.version_no')
    def _compute_versions(self):
        for rec in self:
            versions = rec.version_ids.sorted('version_no', reverse=True)
            rec.current_version_id = versions[:1]
            rec.approved_version_id = versions.filtered(lambda v: v.state == 'approved')[:1]
            rec.version_count = len(versions)

    @api.depends('publication_ids')
    def _compute_publication_count(self):
        for rec in self:
            rec.publication_count = len(rec.publication_ids.filtered(lambda p: p.state != 'unpublished'))

    @api.depends('product_ids', 'version_ids.offer_version_ids')
    def _compute_dependency(self):
        for rec in self:
            latest = rec.version_ids.sorted('version_no', reverse=True)[:1]
            rec.commercial_dependency = 'price' if latest.sudo().offer_version_ids else 'technical_only' if rec.product_ids else 'none'

    @api.depends('product_ids')
    def _compute_product_facts(self):
        """Panel "Fakta produk": spesifikasi terkini beserta statusnya, aplikasi, dan FAQ yang sudah ditinjau."""
        for rec in self:
            blocks = []
            for product in rec.product_ids:
                rows = Markup('').join(
                    Markup('<li>%s: %s <small class="text-muted">(%s)</small></li>') % (
                        s.attribute_id.name, s.display_value,
                        self.env._('terverifikasi') if s.verified else self.env._('belum diverifikasi'))
                    for s in product.pi_spec_ids.filtered('filled').sorted(lambda s: (s.sequence, s.id)))
                apps = Markup('').join(Markup('<li>%s</li>') % a.name for a in product.pi_application_ids)
                faqs = Markup('').join(Markup('<li><b>%s</b> %s</li>') % (f.question, f.answer) for f in product.pi_faq_ids.filtered('reviewed'))
                blocks.append(Markup('<h5>%s <small class="text-muted">%s %s</small></h5>') % (product.name, self.env._('revisi'), product.pi_spec_revision))
                blocks.append(Markup('<ul>%s</ul>') % rows if rows else Markup('<p class="text-muted">%s</p>') % escape(self.env._('Belum ada spesifikasi terisi.')))
                if apps:
                    blocks.append(Markup('<b>%s</b><ul>%s</ul>') % (self.env._('Aplikasi'), apps))
                if faqs:
                    blocks.append(Markup('<b>%s</b><ul>%s</ul>') % (self.env._('FAQ yang sudah ditinjau'), faqs))
            rec.product_facts = Markup('').join(blocks) if blocks else False

    @api.depends('state', 'product_ids', 'website_ids', 'version_ids.state', 'version_ids.body', 'version_ids.title')
    def _compute_publish_warning(self):
        for rec in self:
            rec.publish_warning = rec.state not in ('unpublished', 'archived') and self.env['pi.content.sources'].warning(
                rec.current_version_id, rec.product_ids, rec.website_ids)

    def _live_slug(self):
        """Slug halaman yang sedang tayang; kosong bila belum pernah tayang."""
        live = self.sudo().publication_ids.filtered(lambda p: p.state in LIVE and p.url).sorted('id')[-1:]
        return live and live.website_id._slug_of(live.url)

    @api.depends('name', 'title')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s — %s' % (rec.name, rec.title) if rec.name and rec.name != 'Baru' else rec.title or ''

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        model = self
        if not is_internal(self.env):
            model, vals_list = sealed(self, vals_list, SYSTEM_FIELDS)
        for vals in vals_list:
            if vals.get('name', 'Baru') == 'Baru':
                vals['name'] = self.env['ir.sequence'].sudo().next_by_code('pi.content') or 'Baru'
        return super(Content, model).create(vals_list).with_env(self.env)

    def write(self, vals):
        if not is_internal(self.env):
            if SYSTEM_FIELDS & set(vals):
                raise AccessError(self.env._('Status konten diubah lewat tombol (Rencanakan, Mulai Menulis, Ajukan, Jadwalkan), bukan diedit langsung.'))
            if SCOPE_FIELDS & set(vals):
                locked = self.filtered(lambda c: c.state not in SCOPE_OPEN)
                if locked:
                    raise UserError(self.env._('Produk dan aset "%s" terkunci karena isinya sudah ditinjau/disetujui. Klik "Buat Versi Baru" dulu.',
                                               locked[0].title))
            return self._write_scope(vals)
        return super().write(vals)

    def _write_scope(self, vals):
        """Website tujuan dan kata kunci ikut disetujui: sesudah diajukan hanya boleh dikurangi atau dikembalikan ke yang sudah disetujui."""
        locked = self.filtered(lambda c: c.state not in SCOPE_OPEN) if {'website_ids', 'keywords'} & set(vals) else self.browse()
        before = {c.id: (c.website_ids, c.keywords or '') for c in locked}
        res = super().write(vals)
        for rec in locked:
            websites, keywords = before[rec.id]
            version = rec.current_version_id if rec.state == 'review' else rec.approved_version_id
            scope = version._scope()
            if scope.get('baseline') and not scope['websites'] and rec.website_ids:
                # disetujui sebelum website ikut disetujui: boleh dipilih satu kali, lalu berlaku seperti yang lain
                internal(version.sudo()).write({'approved_scope_json': json.dumps({**scope, 'websites': sorted(rec.website_ids.ids)}, sort_keys=True)})
            added = rec.website_ids.filtered(lambda w: w not in websites and w.id not in version._scope().get('websites', []))
            if added:
                raise UserError(self.env._('%(w)s belum ikut disetujui untuk "%(c)s". Klik "Buat Versi Baru" untuk menambahkannya. Mengurangi website boleh langsung.',
                                           w=', '.join(added.mapped('name')), c=rec.title))
            if (rec.keywords or '') != keywords:
                raise UserError(self.env._('Kata kunci "%s" sudah ditinjau atau disetujui. Klik "Buat Versi Baru" untuk menggantinya.', rec.title))
        return res

    def unlink(self):
        if self.filtered(lambda c: c.state not in ('idea', 'planned')):
            raise UserError(self.env._('Hanya ide atau rencana yang dapat dihapus. Konten lain diarsipkan.'))
        return super().unlink()

    def copy_data(self, default=None):
        res = super().copy_data(default)
        for rec, vals in zip(self, res):
            vals.setdefault('title', self.env._('%s (salinan)', rec.title))
            vals['planned_date'] = False
        return res

    # ------------------------------------------------------------------ alur
    def _set_state(self, state, **extra):
        internal(self.sudo()).write({'state': state, **extra})

    def _ensure_team(self):
        self.check_access('read')
        if not (self.env.su or self.env.user.has_group(CONTENT)):
            raise AccessError(self.env._('Hanya tim Konten & Web yang dapat melakukan ini.'))

    def _expect(self, states):
        labels = dict(STATES)
        for rec in self:
            if rec.state not in states:
                raise UserError(self.env._('Konten "%(c)s" berstatus %(s)s; tindakan ini tidak berlaku.', c=rec.title, s=labels[rec.state]))

    def action_plan(self):
        self._ensure_team()
        self._expect(('idea',))
        for rec in self:
            if not rec.planned_date:
                raise UserError(self.env._('Isi "Rencana Terbit" dulu, lalu klik "Rencanakan".'))
        self._set_state('planned')
        return True

    def action_start(self):
        """Mulai menulis: versi 1 dibuat dengan kerangka dari fakta produk (tidak menimpa apa pun)."""
        self._ensure_team()
        self._expect(('idea', 'planned'))
        for rec in self:
            if not rec.version_ids:
                self.env['pi.content.version'].create({'content_id': rec.id, 'title': rec.title, 'body': rec._outline()})
        self._set_state('drafting')
        return True

    def _outline(self):
        self.ensure_one()
        parts = [Markup('<h2>%s</h2><p><br></p>') % self.env._('Pembuka')]
        for product in self.product_ids:
            specs = product.pi_spec_ids.filtered(lambda s: s.filled and s.verified).sorted(lambda s: (s.sequence, s.id))
            if specs:
                items = Markup('').join(Markup('<li>%s: %s</li>') % (s.attribute_id.name, s.display_value) for s in specs)
                parts.append(Markup('<h3>%s</h3><ul>%s</ul>') % (self.env._('Spesifikasi %s', product.name), items))
            apps = product.pi_application_ids
            if apps:
                items = Markup('').join(Markup('<li>%s</li>') % a.name for a in apps)
                parts.append(Markup('<h3>%s</h3><ul>%s</ul>') % (self.env._('Aplikasi'), items))
        parts.append(Markup('<h3>%s</h3><p><br></p>') % self.env._('Penutup'))
        return Markup('').join(parts)

    def action_new_version(self):
        self._ensure_team()
        self._expect(('approved', 'scheduled', 'published', 'update_needed', 'unpublished'))
        for rec in self:
            latest = rec.current_version_id
            if latest.state in ('draft', 'in_review', 'rejected'):
                raise UserError(self.env._('Masih ada versi yang belum selesai (V%s).', latest.version_no))
            source = rec.approved_version_id or latest
            values = {'content_id': rec.id, 'title': source.title or rec.title, 'body': source.body, 'seo_title': source.seo_title,
                      'seo_description': source.seo_description, 'seo_slug': source.seo_slug}
            active_offers = source.sudo().offer_version_ids.filtered(lambda v: v.state == 'active')
            values['offer_version_ids'] = [(6, 0, active_offers.ids)]
            rec._set_state('drafting')
            self.env['pi.content.version'].create(values)
        return self.action_open_version() if len(self) == 1 else True

    def action_open_version(self):
        self.ensure_one()
        version = self.current_version_id
        if not version:
            raise UserError(self.env._('Belum ada isi. Klik "Mulai Menulis".'))
        return {'type': 'ir.actions.act_window', 'res_model': 'pi.content.version', 'res_id': version.id, 'view_mode': 'form'}

    def action_copy_package(self):
        self.ensure_one()
        if not self.approved_version_id:
            raise UserError(self.env._('Belum ada versi yang disetujui. Paket terbit bisa disalin setelah kontennya disetujui.'))
        waiting = self.publication_ids.filtered(lambda p: p.state == 'scheduled')
        held = {pub.website_id: reasons for pub in waiting if (reasons := pub._held())}
        ready = waiting.filtered(lambda p: p.website_id not in held)
        if waiting and not ready:
            waiting._refuse([reason for reasons in held.values() for reason in reasons])
        if len(ready) == 1:     # satu tujuan: slugnya mengikuti alamat di website itu
            return ready._package(held)
        return self.approved_version_id.action_copy_package()

    def action_submit(self):
        self._ensure_team()
        self._expect(('drafting',))
        for rec in self:
            rec.current_version_id.action_submit()
        return True

    def action_schedule(self):
        """Buat publikasi terjadwal untuk tiap website tujuan yang belum punya."""
        self._ensure_team()
        self._expect(('approved', 'published', 'unpublished'))
        Publication = self.env['pi.publication']
        for rec in self:
            version = rec.approved_version_id
            if not version:
                raise UserError(self.env._('Belum ada versi yang disetujui.'))
            if not rec.website_ids and version._scope().get('baseline'):
                raise UserError(self.env._('Pilih "Website Tujuan" "%s" dulu, lalu klik "Jadwalkan".', rec.title))
            if not rec.website_ids:
                raise UserError(self.env._('Konten "%s" disetujui tanpa "Website Tujuan". Klik "Buat Versi Baru", pilih websitenya, lalu ajukan lagi.', rec.title))
            Publication._refuse([problem for website in rec.website_ids for problem in Publication._site_problems(version, website)])
            problems = self.env['pi.content.sources'].problems(version)
            if problems:
                rec._mark_update_needed(problems)
                return rec._refusal(problems)
            for website in rec.website_ids:
                live = rec.publication_ids.filtered(lambda p, w=website: p.website_id == w and p.state != 'unpublished')
                if live._repoint(version, rec.planned_date):
                    continue
                if not live.filtered(lambda p: p.content_version_id == version):
                    Publication.create({'content_version_id': version.id, 'website_id': website.id, 'planned_date': rec.planned_date,
                                        'url': live[:1].url or website._free_url(version)})
            if not rec.publication_ids.filtered(lambda p: p.state == 'scheduled'):
                raise UserError(self.env._('Semua website tujuan sudah memuat versi ini. Untuk menayangkannya di website lain atau mengubah isinya, klik "Buat Versi Baru".'))
            rec._set_state('scheduled')
        return True

    def action_archive_content(self):
        self._ensure_team()
        for rec in self:
            if rec.publication_ids.filtered(lambda p: p.state in ('published', 'stale', 'broken', 'unpublish_requested')):
                raise UserError(self.env._('"%s" masih terbit. Tarik semua publikasinya dulu (tombol "Publikasi").', rec.title))
            rec.publication_ids.filtered(lambda p: p.state == 'scheduled').unlink()
        self._set_state('archived')
        return True

    def action_restore(self):
        self._ensure_team()
        self._expect(('archived',))
        for rec in self:
            rec._set_state(rec._settled_state(), update_reason=False)
        return True

    def _settled_state(self):
        """Status yang sesuai dengan versi terakhir dan publikasinya."""
        self.ensure_one()
        latest, states = self.current_version_id.state, set(self.publication_ids.mapped('state'))
        if not latest or latest in ('draft', 'rejected', 'in_review'):
            return {False: 'idea', 'in_review': 'review'}.get(latest or False, 'drafting')
        return 'scheduled' if 'scheduled' in states else 'published' if states & set(LIVE) else 'unpublished' if states else 'approved'

    def action_open_publications(self):
        self.ensure_one()
        action = {'type': 'ir.actions.act_window', 'name': self.env._('Publikasi: %s', self.title), 'res_model': 'pi.publication',
                  'view_mode': 'list,form', 'domain': [('content_id', '=', self.id)]}
        if len(self.publication_ids) == 1:     # satu website: langsung ke halamannya, tanpa lewat daftar
            action.update(view_mode='form', res_id=self.publication_ids.id)
        return action

    def action_open_versions(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Versi: %s', self.title), 'res_model': 'pi.content.version',
                'view_mode': 'list,form', 'domain': [('content_id', '=', self.id)]}

    # ------------------------------------------------------------------ produknya digabung
    @api.model
    def _merge_snapshots(self, winner, loser, same):
        """Kontennya sudah pindah ke `winner`. Bila spesifikasinya sejalan, pemeriksaan yang lama ikut berpindah sehingga tidak ada yang usang;
        bila bertentangan, kontennya ditandai untuk ditinjau."""
        old, new = str(loser.id), str(winner.id)
        for content in self.sudo().with_context(active_test=False).search([('product_ids', 'in', winner.id)]):
            touched = False
            for version in content.version_ids:
                seen = json.loads(version.spec_snapshot_json or '{}')
                if old not in seen:
                    continue
                revision, touched = seen.pop(old), True
                if not same:
                    seen.pop(new, None)
                elif revision == loser.pi_spec_revision:
                    seen.setdefault(new, winner.pi_spec_revision)
                internal(version).write({'spec_snapshot_json': json.dumps(seen, sort_keys=True)})
            if touched and not same and content.approved_version_id:
                content._mark_update_needed(self.env['pi.content.sources'].problems(content.approved_version_id))

    # ------------------------------------------------------------------ sumber berubah
    def _refusal(self, problems):
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': self.env._('Publikasi ditolak: sumber sudah berubah'), 'type': 'danger', 'sticky': True,
            'message': '\n'.join(problems), 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def _mark_update_needed(self, reasons, publication_state='stale'):
        """Konten yang sudah disetujui/terbit ditandai "Perlu Diperbarui". `publication_state`: nasib publikasi yang sedang tayang."""
        reason = '\n'.join(reasons)
        Event = self.env['clickerp.domain.event']
        for rec in self.sudo():
            live = rec.publication_ids.filtered(lambda p: p.state in ('published', 'stale', 'broken'))
            live._mark_stale(reason, unpublish=publication_state == 'unpublish_requested')
            rec.publication_ids.filtered(lambda p: p.state == 'scheduled')._set_block(reason)
            if rec.state in ('approved', 'scheduled', 'published', 'update_needed', 'unpublished'):
                changed = rec.state != 'update_needed' or rec.update_reason != reason
                if changed:
                    internal(rec).write({'state': 'update_needed', 'update_reason': reason})
                    rec.message_post(body=self.env._('Perlu diperbarui: %s', reason))
                    Event._emit('pi.content.update_needed', rec, {'reason': reason},
                                key=f'pi.content.update_needed:{rec.id}:{self.env.cr.now().isoformat()}')
                    self.env['pi.creative.tasks'].create_for('content.update_needed', rec, owner=rec.owner_id)
            elif rec.state in ('drafting', 'review'):
                rec.message_post(body=self.env._('Perhatian, sumber berubah: %s', reason))

    def _after_publication_change(self):
        """Status konten mengikuti publikasinya (terbit/ditarik)."""
        for rec in self.sudo():
            if rec.state in ('drafting', 'review', 'archived', 'idea', 'planned'):
                continue
            states = set(rec.publication_ids.mapped('state'))
            if states & {'published', 'broken'} and not states & {'stale'}:
                if rec.state != 'published':
                    internal(rec).write({'state': 'published', 'update_reason': False})
            elif states and states <= {'unpublished'} and rec.state != 'unpublished':
                internal(rec).write({'state': 'unpublished'})
                self.env['clickerp.domain.event']._emit('pi.content.unpublished', rec, {},
                                                        key=f'pi.content.unpublished:{rec.id}:{self.env.cr.now().isoformat()}')

    @api.model
    def _cron_check_sources(self, limit=500):
        """Sapuan harian: konten disetujui/terjadwal/terbit yang sumbernya sudah tidak sah, dan publikasi yang jatuh tempo."""
        sources = self.env['pi.content.sources']
        for content in self.sudo().search([('state', 'in', ('approved', 'scheduled', 'published', 'update_needed'))], limit=limit):
            version = content.approved_version_id
            if not version:
                continue
            problems = sources.problems(version)
            if problems:
                content._mark_update_needed(problems)
        rewriting = self.env['pi.publication'].sudo().search([('state', '=', 'published'), ('content_id.state', 'in', ('drafting', 'review'))], limit=limit)
        for pub in rewriting:
            problems = sources.problems(pub.content_version_id)
            if problems:
                pub._mark_stale('\n'.join(problems))
        today = fields.Date.context_today(self)
        for pub in self.env['pi.publication'].sudo().search([('state', '=', 'scheduled'), ('planned_date', '<=', today)], limit=limit):
            if pub._held():
                pub._tell_held()
            elif not sources.problems(pub.content_version_id):
                self.env['pi.creative.tasks'].create_for('content.publication.due', pub, owner=pub.content_id.owner_id)
