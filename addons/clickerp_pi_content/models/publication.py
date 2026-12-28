"""Publikasi: catatan bahwa satu versi konten tayang di satu website pada satu URL (dicatat manual pada tahap ini)."""
import json
import time

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from . import linkcheck
from .content import CONTENT
from .link_target import CHECK_FIELDS

PUB_STATES = [('scheduled', 'Terjadwal'), ('published', 'Terbit'), ('stale', 'Usang'), ('broken', 'Tautan Rusak'),
              ('unpublish_requested', 'Diminta Ditarik'), ('unpublished', 'Ditarik')]
LIVE = ('published', 'stale', 'broken', 'unpublish_requested')
SYSTEM_FIELDS = CHECK_FIELDS | {'state', 'stale', 'published_at', 'published_by', 'last_updated_at', 'content_hash', 'seo_snapshot_json',
                                'block_reason'}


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
    company_id = fields.Many2one('res.company', 'Perusahaan', related='website_id.company_id', store=True)

    suggested_url = fields.Char('Usulan Alamat', compute='_compute_suggested_url')
    is_suggestion = fields.Boolean(compute='_compute_suggested_url')

    _unique_url = models.Constraint('unique(content_version_id, website_id, url)', 'Publikasi versi ini pada URL tersebut sudah tercatat.')

    @api.depends('content_id.title', 'website_id.name')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s @ %s' % (rec.content_id.title or '', rec.website_id.name or '')

    @api.depends('url', 'state', 'website_id.base_url', 'website_id.article_path', 'content_version_id.seo_slug')
    def _compute_suggested_url(self):
        for rec in self:
            rec.suggested_url = rec.website_id._suggest_url(rec.content_version_id.seo_slug) if rec.website_id else False
            rec.is_suggestion = rec.state == 'scheduled' and rec.url and rec.url == rec.suggested_url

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
        for vals in vals_list:
            if not is_internal(self.env):
                for key in SYSTEM_FIELDS:
                    vals.pop(key, None)
                version = self.env['pi.content.version'].browse(vals.get('content_version_id'))
                if version.state != 'approved':
                    raise UserError(self.env._('Hanya versi konten yang sudah disetujui yang dapat dijadwalkan atau diterbitkan.'))
        records = super().create(vals_list)
        for rec in records:
            if rec.website_id.company_id != rec.content_id.company_id:
                raise ValidationError(self.env._('Website dan konten harus milik perusahaan yang sama.'))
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
        res = super().write(vals)
        if 'url' in vals:
            internal(self.sudo()).write({'fail_count': 0, 'last_checked_at': False, 'http_status': 0, 'last_error': False})
        return res

    def unlink(self):
        if self.filtered(lambda p: p.state != 'scheduled'):
            raise UserError(self.env._('Publikasi yang sudah pernah tayang tidak dapat dihapus. Gunakan "Minta Ditarik".'))
        return super().unlink()

    # ------------------------------------------------------------------ alur
    def _repoint(self, version, planned_date=None):
        """Publikasi yang masih terjadwal dengan versi lama dialihkan ke `version` (belum pernah tayang). Mengembalikan yang dialihkan."""
        old = self.filtered(lambda p: p.state == 'scheduled' and p.content_version_id != version)[:1]
        if old:
            values = {'content_version_id': version.id, 'block_reason': False, 'planned_date': planned_date or old.planned_date}
            if not old.url or old.is_suggestion:
                values['url'] = old.website_id._suggest_url(version.seo_slug)
            internal(old.sudo()).write(values)
        return old

    def _ensure_team(self):
        self.check_access('write')
        if not (self.env.su or self.env.user.has_group(CONTENT)):
            raise AccessError(self.env._('Hanya tim Konten & Web yang dapat melakukan ini.'))

    def action_copy_package(self):
        self.ensure_one()
        return self.content_version_id.action_copy_package()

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
            problems = sources.problems(version)
            if version._hash() != version.content_hash:
                problems.insert(0, self.env._('Isi versi berbeda dari yang disetujui.'))
            if content.state not in ('approved', 'scheduled', 'published', 'update_needed', 'unpublished'):
                raise UserError(self.env._('Konten "%s" sedang ditulis ulang atau diarsipkan. Selesaikan versi barunya dulu.', content.title))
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
            now = self.env.cr.now()
            internal(rec.sudo()).write({
                'state': 'published', 'stale': False, 'published_at': now, 'published_by': self.env.uid, 'last_updated_at': now,
                'content_hash': version.content_hash, 'block_reason': False,
                'seo_snapshot_json': json.dumps({'title': version.seo_title or version.title, 'description': version.seo_description,
                                                 'slug': version.seo_slug, 'keywords': content.keywords}, ensure_ascii=False)})
            content._after_publication_change()
            rec._map_products()
            content.message_post(body=self.env._('Terbit di %(w)s: %(u)s', w=rec.website_id.name, u=rec.url))
            self.env['clickerp.domain.event']._emit('pi.content.published', content, {'publication': rec.id},
                                                    key=f'pi.content.published:{rec.id}')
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
        for product in self.sudo().content_id.product_ids:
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
            internal(rec.sudo()).write({'state': 'unpublish_requested'})
            self.env['pi.creative.tasks'].create_for('content.publication.unpublish', rec, owner=rec.website_id.owner_id)
        return True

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
            internal(rec).write({'stale': True, 'state': state, 'block_reason': reason})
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
