"""Publikasi: catatan bahwa satu versi konten tayang di satu website pada satu URL (dicatat manual pada tahap ini)."""
import hashlib
import json
import time

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, sealed

from . import linkcheck
from .content import CONTENT
from .link_target import CHECK_FIELDS, LIVE, UNCHECKED

PUB_STATES = [('scheduled', 'Terjadwal'), ('published', 'Terbit'), ('stale', 'Usang'), ('broken', 'Tautan Rusak'),
              ('unpublish_requested', 'Diminta Ditarik'), ('unpublished', 'Ditarik')]
SYSTEM_FIELDS = CHECK_FIELDS | {'state', 'stale', 'published_at', 'published_by', 'last_updated_at', 'content_hash', 'seo_snapshot_json',
                                'block_reason', 'url_change_reason', 'excluded', 'held_notified', 'content_id'}


class Publication(models.Model):
    _name = 'pi.publication'
    _inherit = ['pi.link.target', 'mail.thread']
    _description = 'Publikasi'
    _order = 'planned_date desc, id desc'

    content_version_id = fields.Many2one('pi.content.version', 'Versi Konten', required=True, ondelete='restrict', index=True,
                                         domain=[('state', '=', 'approved')])
    content_id = fields.Many2one(related='content_version_id.content_id', string='Konten', store=True, index=True)
    website_id = fields.Many2one('pi.website', 'Website', required=True, ondelete='restrict', index=True)
    product_ids = fields.Many2many('product.template', string='Produk', related='content_id.product_ids')
    planned_date = fields.Date('Rencana Terbit')
    state = fields.Selection(PUB_STATES, 'Status', default='scheduled', required=True, readonly=True, copy=False, index=True, tracking=True)
    stale = fields.Boolean('Isinya Usang', readonly=True, copy=False)
    published_at = fields.Datetime('Terbit Pada', readonly=True, copy=False)
    published_by = fields.Many2one('res.users', 'Dicatat Oleh', readonly=True, copy=False)
    last_updated_at = fields.Datetime('Terakhir Diperbarui', readonly=True, copy=False)
    content_hash = fields.Char('Sidik Isi Saat Terbit', readonly=True, copy=False)
    seo_snapshot_json = fields.Text('SEO Saat Terbit', readonly=True, copy=False)
    block_reason = fields.Text('Alasan Tertahan / Usang', readonly=True, copy=False)
    excluded = fields.Boolean('Tertahan Rencana Tampil', readonly=True, copy=False)     # penanda sebab: dilepas saat produknya boleh tampil lagi
    held_notified = fields.Text(readonly=True, copy=False)     # sebab tertahan yang sudah dikabarkan ke penulis
    company_id = fields.Many2one('res.company', 'Perusahaan', related='website_id.company_id', store=True)
    url_change_reason = fields.Char('Keterangan Ganti Alamat', readonly=True, copy=False)    # dicatat ke riwayat saat halamannya benar-benar berpindah
    publish_warning = fields.Text('Perhatikan Sebelum Terbit', compute='_compute_publish_warning')
    address_locked = fields.Boolean(compute='_compute_address_locked')

    suggested_url = fields.Char('Usulan Alamat', compute='_compute_suggested_url')
    is_suggestion = fields.Boolean(compute='_compute_suggested_url')

    _live_url_unique = models.UniqueIndex("(content_version_id, website_id, url) WHERE state != 'unpublished'", 'Publikasi versi ini pada URL tersebut sudah tercatat.')

    @api.depends('content_id.title', 'website_id.name')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s @ %s' % (rec.content_id.title or '', rec.website_id.name or '')

    @api.depends('url', 'state', 'website_id.base_url', 'website_id.article_path', 'content_version_id.seo_slug')
    def _compute_suggested_url(self):
        for rec in self:
            rec.suggested_url = rec.website_id._suggest_url(rec.content_version_id.seo_slug) if rec.website_id else False
            rec.is_suggestion = rec.state == 'scheduled' and rec.url and rec.url == rec.suggested_url

    @api.depends('state', 'website_id.unverified_policy', 'content_version_id.body', 'content_id.product_ids')
    def _compute_publish_warning(self):
        for rec in self:
            rec.publish_warning = rec.state != 'unpublished' and self.env['pi.content.sources'].warning(
                rec.content_version_id, rec.content_id.product_ids, rec.website_id)

    @api.depends('state', 'website_id', 'content_id.publication_ids.state')
    def _compute_address_locked(self):
        for rec in self:
            rec.address_locked = rec.state != 'scheduled' or bool(rec._live_page())

    def _live_page(self):
        """Halaman yang sedang tayang di website ini dan akan digantikan publikasi ini."""
        self.ensure_one()
        return self.sudo().content_id.publication_ids.filtered(
            lambda p: p.website_id == self.website_id and p.id != self._origin.id and p.state in LIVE and p.url)[:1]

    @api.onchange('website_id', 'content_version_id')
    def _onchange_suggest_url(self):
        """Isi usulan bila alamatnya kosong, masih usulan lama, atau bukan milik website yang baru dipilih; alamat yang ditulis orang tetap."""
        if self.website_id and self.state == 'scheduled' and (
                not self.url or self.url == self._origin.suggested_url or self.website_id._url_problem(self.url)):
            self.url = self.suggested_url

    @api.constrains('content_version_id', 'website_id', 'state')
    def _check_single(self):
        for rec in self.filtered(lambda r: r.state != 'unpublished'):
            if self.sudo().search_count([('content_version_id', '=', rec.content_version_id.id), ('website_id', '=', rec.website_id.id),
                                         ('state', '!=', 'unpublished'), ('id', '!=', rec.id)]):
                raise ValidationError(self.env._('Versi ini sudah punya publikasi di website tersebut. Buka publikasi yang ada.'))

    @api.model_create_multi
    def create(self, vals_list):
        model = self
        if not is_internal(self.env):
            model, vals_list = sealed(self, vals_list, SYSTEM_FIELDS)
            for vals in vals_list:
                version = self.env['pi.content.version'].browse(vals.get('content_version_id'))
                if version.state != 'approved':
                    raise UserError(self.env._('Hanya versi konten yang sudah disetujui yang dapat dijadwalkan atau diterbitkan.'))
        records = super(Publication, model).create(vals_list).with_env(self.env)
        for rec in records:
            if rec.website_id.company_id != rec.content_id.company_id:
                raise ValidationError(self.env._('Website dan konten harus milik perusahaan yang sama.'))
        if not is_internal(self.env):
            records._check_destination()
            records._keep_live_address()
            for rec in records:
                rec.website_id._refuse_clash(rec.url, content=rec.content_id)
        return records

    def write(self, vals):
        if is_internal(self.env):
            return super().write(vals)
        if SYSTEM_FIELDS & set(vals):
            raise AccessError(self.env._('Status publikasi diubah lewat tombol (Catat Terbit, Periksa Sekarang, Tarik).'))
        if {'content_version_id', 'website_id'} & set(vals) and self.filtered(lambda p: p.state != 'scheduled'):
            raise UserError(self.env._('Konten dan website publikasi yang sudah terbit tidak dapat diganti. Buat publikasi baru.'))
        if 'url' in vals and self.filtered(lambda p: p.state == 'unpublished'):
            raise UserError(self.env._('Publikasi yang sudah ditarik tidak dapat diubah.'))
        if 'url' in vals and self.filtered(lambda p: p.state != 'scheduled') and not vals['url']:
            raise UserError(self.env._('URL publikasi yang tayang tidak boleh dikosongkan.'))
        planned = []
        if 'url' in vals:
            changed = self.filtered(lambda p: (p.url or '') != (vals['url'] or ''))
            if 'website_id' not in vals and changed.filtered('address_locked'):
                raise UserError(self.env._('Alamat halaman yang sudah tayang diganti lewat tombol "Ganti Alamat", supaya alamat lamanya tersimpan.'))
            for rec in changed if 'website_id' not in vals else ():
                rec.website_id._refuse_clash(vals['url'], content=rec.content_id)
            planned = [(p, p.url, p.website_id) for p in changed if not p.is_suggestion]
        res = super().write(vals)
        if 'url' in vals:
            internal(self.sudo()).write(UNCHECKED)
            for rec, url, website in planned:
                self.env['pi.url.history']._record(rec, url, rec.url, 'planned', website=website)
        if {'content_version_id', 'website_id', 'planned_date'} & set(vals):
            waiting = self.filtered(lambda p: p.state == 'scheduled')
            waiting._check_destination()
            internal(waiting.filtered('excluded').sudo()).write({'excluded': False, 'block_reason': False})
        if 'website_id' in vals:
            self._keep_live_address()
            for rec in self:
                rec.website_id._refuse_clash(rec.url, content=rec.content_id)
        return res

    def unlink(self):
        if self.filtered(lambda p: p.state != 'scheduled'):
            raise UserError(self.env._('Publikasi yang sudah pernah tayang tidak dapat dihapus. Gunakan "Minta Ditarik".'))
        return super().unlink()

    # ------------------------------------------------------------------ boleh tayang di website ini?
    @api.model
    def _site_problems(self, version, website):
        """Alasan versi ini tidak boleh dijadwalkan atau tayang di website ini: rencana tampil produknya, dan website yang disetujui."""
        problem = version._site_problem(website)
        products = version.sudo().with_context(active_test=False).content_id.product_ids
        return self.env['pi.product.website']._excluded(products, website) + ([problem] if problem else [])

    @api.model
    def _hold_reasons(self, version, website):
        problems = self._site_problems(version, website)
        if website.sudo().unverified_policy == 'block':
            found = self.env['pi.content.sources'].unverified(version)
            if found:
                problems.append(self.env._('%(w)s menahan angka yang belum terverifikasi: %(n)s. Minta Verifikator Teknis memverifikasinya di produknya.',
                                           w=website.name, n='; '.join(found)))
        return problems

    def _held(self):
        """Alasan publikasi terjadwal ini belum boleh tayang. Yang sudah tayang tidak pernah ditahan."""
        self.ensure_one()
        return self._hold_reasons(self.content_version_id, self.website_id) if self.state == 'scheduled' else []

    def _tell_held(self):
        """Jadwalnya sudah tiba tetapi tertahan: penulisnya dikabari sekali untuk tiap sebab."""
        for rec in self.sudo():
            reason = '\n'.join(rec._held())
            if not reason or reason == rec.held_notified:
                continue
            internal(rec).write({'block_reason': reason, 'held_notified': reason})
            self.env['pi.creative.tasks'].create_for('content.publication.held', rec, owner=rec.content_id.owner_id, key=hashlib.sha1(reason.encode()).hexdigest()[:8])

    @api.model
    def _refuse(self, problems):
        if problems:
            raise UserError('\n'.join(dict.fromkeys(problems)))

    def _check_destination(self):
        for rec in self:
            self._refuse(self._site_problems(rec.content_version_id, rec.website_id))

    def _keep_live_address(self):
        """Pengganti halaman yang sudah tayang memakai alamat tayangnya."""
        for rec in self:
            live = rec._live_page()
            if live and rec.url != live.url:
                if rec.url and not rec.is_suggestion:
                    raise UserError(self.env._('Halaman ini sudah tayang di %s. Pakai alamat itu, atau klik "Ganti Alamat" sesudah disimpan.', live.url))
                internal(rec.sudo()).write({'url': live.url})

    def _change_url(self, new_url, kind, reason=False):
        self.ensure_one()
        self._ensure_team()
        if self.state == 'unpublished':
            raise UserError(self.env._('Publikasi yang sudah ditarik tidak dapat diubah.'))
        self.website_id._refuse_clash(new_url, content=self.content_id)
        if self.state == 'scheduled':    # belum pindah; riwayatnya dicatat saat halaman barunya tayang
            internal(self.sudo()).write({'url': new_url, 'url_change_reason': reason, **UNCHECKED})
            return
        old_url = self.url
        waiting = self.sudo().content_id.publication_ids.filtered(lambda p: p.state == 'scheduled' and p.website_id == self.website_id and p.url == old_url)
        super()._change_url(new_url, kind, reason)
        internal(waiting).write({'url': new_url})

    # ------------------------------------------------------------------ alur
    def _repoint(self, version, planned_date=None):
        """Publikasi yang masih terjadwal dengan versi lama dialihkan ke `version` (belum pernah tayang). Mengembalikan yang dialihkan."""
        old = self.filtered(lambda p: p.state == 'scheduled' and p.content_version_id != version)[:1]
        if old:
            self._refuse(self._site_problems(version, old.website_id))
            values = {'content_version_id': version.id, 'block_reason': False, 'excluded': False, 'planned_date': planned_date or old.planned_date}
            if not old.address_locked and (not old.url or old.is_suggestion):
                values['url'] = old.website_id._free_url(version)
            internal(old.sudo()).write(values)
        return old

    def _ensure_team(self):
        self.check_access('write')
        if not (self.env.su or self.env.user.has_group(CONTENT)):
            raise AccessError(self.env._('Hanya tim Konten & Web yang dapat melakukan ini.'))

    def action_copy_package(self):
        self.ensure_one()
        self._refuse(self._held())
        return self._package()

    def _package(self, held=None):
        version = self.content_version_id
        moved = self.address_locked and self.website_id._slug_of(self.url)    # alamat tiap website bisa berbeda dari slug versinya
        return version._copy_package(moved or version.seo_slug, held)

    def action_publish(self):
        """Catat bahwa halaman sudah tayang. Sumber diperiksa ulang lebih dulu; bila tidak sah, publikasi DITOLAK
        (status tetap Terjadwal) dan konten ditandai "Perlu Diperbarui". Setelah itu halamannya dibuka: bila tidak terbuka
        atau judulnya lain, orangnya diminta memastikan sebelum dicatat."""
        return self._publish()

    def _publish(self, accepted=None):
        """`accepted`: {id publikasi: peringatan} yang sudah dibaca dan tetap ingin dicatat; halamannya tidak dibuka lagi."""
        self._ensure_team()
        sources = self.env['pi.content.sources']
        refused, doubts = [], {}
        deadline = time.monotonic() + linkcheck.PAGE_TIMEOUT
        for rec in self:
            if rec.state != 'scheduled':
                raise UserError(self.env._('Hanya publikasi Terjadwal yang dapat dicatat terbit.'))
            if not rec.url:
                raise UserError(self.env._('Isi "URL" halaman yang sudah tayang, lalu klik "Catat Terbit".'))
            version = rec.content_version_id.sudo()
            content = version.content_id
            if version.state != 'approved':
                raise UserError(self.env._('Publikasi ditolak: versi %s bukan lagi versi yang disetujui. Pakai versi terbaru.', version.version_no))
            problems = version._changed_since_approval() + sources.problems(version)
            if content.state not in ('approved', 'scheduled', 'published', 'update_needed', 'unpublished'):
                raise UserError(self.env._('Konten "%s" sedang ditulis ulang atau diarsipkan. Selesaikan versi barunya dulu.', content.title))
            self._refuse(rec._held())
            rec.website_id._refuse_clash(rec.url, content=content)
            if problems:
                internal(rec.sudo()).write({'block_reason': '\n'.join(problems)})
                content._mark_update_needed(problems)
                refused += problems
                continue
            if accepted is None and rec.website_id.check_links:
                doubt = self.env['pi.link.checker']._page_problem(rec.url, rec.website_id.sudo(), [version.title, version.seo_title], deadline)
                if doubt:
                    doubts[rec.id] = doubt
                    continue
            previous = content.publication_ids.filtered(lambda p, r=rec: p.website_id == r.website_id and p != r and p.state in LIVE)
            if previous:
                internal(previous).write({'state': 'unpublished', 'block_reason': self.env._('Digantikan versi %s.', version.version_no)})
                for old in previous.filtered(lambda p, r=rec: p.url != r.url):
                    self.env['pi.url.history']._record(rec, old.url, rec.url, 'version', rec.url_change_reason or self.env._('Diganti versi %s', version.version_no))
            unverified = sources.unverified(version)
            now = self.env.cr.now()
            internal(rec.sudo()).write({
                'state': 'published', 'stale': False, 'published_at': now, 'published_by': self.env.uid, 'last_updated_at': now,
                'content_hash': version.content_hash, 'block_reason': False, 'url_change_reason': False, 'excluded': False, 'held_notified': False,
                'seo_snapshot_json': json.dumps({'title': version.seo_title or version.title, 'description': version.seo_description,
                                                 'slug': version.seo_slug, 'keywords': content.keywords}, ensure_ascii=False)})
            content._after_publication_change()
            rec._map_products()
            content.message_post(body=self.env._('Terbit di %(w)s: %(u)s', w=rec.website_id.name, u=rec.url))
            self.env['clickerp.domain.event']._emit('pi.content.published', content, {'publication': rec.id},
                                                    key=f'pi.content.published:{rec.id}')
            if unverified:
                rec.message_post(body=self.env._('Terbit dengan angka yang belum terverifikasi: %s', '; '.join(unverified)))
            if accepted and accepted.get(rec.id):
                rec.message_post(body=self.env._('Dicatat terbit walau pemeriksaan halamannya memberi peringatan: %s', accepted[rec.id]))
        if refused:
            return self.env['pi.content']._refusal(refused)
        if doubts:
            wizard = self.env['pi.publication.confirm'].create({'doubts': doubts})
            return {'type': 'ir.actions.act_window', 'name': self.env._('Halaman Belum Bisa Dipastikan'), 'res_model': wizard._name,
                    'res_id': wizard.id, 'view_mode': 'form', 'target': 'new'}
        return True

    def _map_products(self):
        """Pastikan tiap produk konten punya baris pemetaan ke website ini (tanpa mengubah baris yang sudah ada)."""
        Mapping = self.env['pi.product.website'].sudo()
        for product in self.sudo().with_context(active_test=False).content_id.product_ids:
            if not Mapping.search_count([('product_tmpl_id', '=', product.id), ('website_id', '=', self.website_id.id)]):
                Mapping.create({'product_tmpl_id': product.id, 'website_id': self.website_id.id})

    def action_publish_latest(self):
        """Jadwalkan versi terbaru yang disetujui untuk menggantikan halaman ini (URL sama)."""
        self.ensure_one()
        self._ensure_team()
        version = self.content_id.approved_version_id
        if not version or version == self.content_version_id:
            raise UserError(self.env._('Belum ada versi lebih baru yang disetujui. Klik "Buat Versi Baru" di konten, lalu ajukan.'))
        pending = self.search([('content_id', '=', self.content_id.id), ('website_id', '=', self.website_id.id), ('state', '=', 'scheduled')])
        new = self.search([('content_version_id', '=', version.id), ('website_id', '=', self.website_id.id), ('state', '!=', 'unpublished')], limit=1) \
            or pending._repoint(version) \
            or self.create({'content_version_id': version.id, 'website_id': self.website_id.id, 'url': self.url,
                            'planned_date': self.content_id.planned_date})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': new.id, 'view_mode': 'form'}

    def action_request_unpublish(self):
        self._ensure_team()
        for rec in self:
            if rec.state not in ('published', 'stale', 'broken'):
                raise UserError(self.env._('Hanya halaman yang sedang tayang yang dapat diminta ditarik.'))
        self._request_unpublish()
        return True

    def _request_unpublish(self, reason=False, excluded=False):
        for rec in self:
            internal(rec.sudo()).write({'state': 'unpublish_requested', 'excluded': excluded, **({'block_reason': reason} if reason else {})})
            if reason:
                rec.message_post(body=self.env._('Diminta ditarik: %s', reason))
            self.env['pi.creative.tasks'].create_for('content.publication.unpublish', rec, owner=rec.website_id.owner_id)

    def _release_exclusion(self):
        """Rencananya kembali boleh tampil. Hanya permintaan tarik yang lahir dari larangan (`excluded`) yang dibatalkan, itu pun bila tidak
        ada sebab lain: harga yang sudah berakhir tetap harus turun, dan sumber yang berubah membuat halamannya Usang."""
        for rec in self.sudo().with_context(active_test=False).filtered(lambda p: p.excluded and p.state != 'unpublished'):
            others = self.env['pi.product.website']._excluded(rec.content_id.product_ids, rec.website_id)
            if others:
                internal(rec).write({'block_reason': others[0]})
                continue
            version = rec.content_version_id
            problems = self.env['pi.content.sources'].problems(version)
            values = {'excluded': False, 'block_reason': '\n'.join(problems) or rec.stale and rec.content_id.update_reason}
            ended = version.offer_version_ids.filtered(lambda v: v.state in ('expired', 'withdrawn'))
            if rec.state == 'unpublish_requested' and not ended:
                values.update({'state': 'stale', 'stale': True} if problems or rec.stale else {'state': 'published'})
                self.env['project.task'].sudo().search([
                    ('pi_origin_model', '=', rec._name), ('pi_origin_id', '=', rec.id), ('pi_task_code', '=', 'content.publication.unpublish'),
                    ('state', 'not in', ('1_done', '1_canceled'))]).write({'state': '1_canceled'})
                rec.message_post(body=self.env._('Rencananya kembali boleh tampil, jadi permintaan tariknya dibatalkan.'))
            internal(rec).write(values)

    def action_confirm_unpublished(self):
        self._ensure_team()
        for rec in self:
            if rec.state != 'unpublish_requested':
                raise UserError(self.env._('Klik "Minta Ditarik" lebih dulu.'))
            internal(rec.sudo()).write({'state': 'unpublished', 'last_updated_at': self.env.cr.now()})
            rec.content_id._after_publication_change()
        return True

    # ------------------------------------------------------------------ sistem
    def _set_block(self, reason):
        if self:
            internal(self.sudo()).write({'block_reason': reason})

    def _mark_stale(self, reason, unpublish=False):
        for rec in self.sudo():
            state = 'unpublish_requested' if unpublish else 'stale' if rec.state == 'published' else rec.state
            already = rec.stale and rec.state == state
            internal(rec).write({'stale': True, 'state': state, 'block_reason': reason, **({'excluded': False} if unpublish else {})})
            if already:
                continue
            self.env['clickerp.domain.event']._emit('pi.publication.stale', rec, {'reason': reason},
                                                    key=f'pi.publication.stale:{rec.id}:{self.env.cr.now().isoformat()}')
            if unpublish:
                self.env['pi.creative.tasks'].create_for('content.publication.unpublish', rec, owner=rec.website_id.owner_id)

    def _apply_check(self, result):
        super()._apply_check(result)
        rec = self.sudo()
        if rec.state not in ('published', 'stale', 'broken'):
            return
        if result['kind'] == 'ok':
            if rec.state == 'broken':
                internal(rec).write({'state': 'stale' if rec.stale else 'published'})
        elif result['kind'] != 'skip' and rec.state != 'broken' and rec._link_broken_after(result):
            internal(rec).write({'state': 'broken'})
            self.env['clickerp.domain.event']._emit('pi.publication.broken', rec, {'url': rec.url, 'error': result['error']},
                                                    key=f'pi.publication.broken:{rec._name}:{rec.id}:{self.env.cr.now().isoformat()}')
