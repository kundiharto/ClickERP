"""Versi isi konten. Tak dapat diubah setelah disetujui; menyimpan revisi spesifikasi dan versi penawaran yang diperiksa."""
import hashlib
import json

from lxml import html
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import html2plaintext

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .content import CONTENT, SCOPE_OPEN
from .website import slugify

VERSION_STATES = [('draft', 'Draf'), ('in_review', 'Ditinjau'), ('approved', 'Disetujui'), ('rejected', 'Ditolak'), ('superseded', 'Digantikan')]
SYSTEM_FIELDS = {'state', 'version_no', 'submitter_id', 'approval_request_id', 'approved_by', 'approved_at', 'spec_snapshot_json', 'content_hash'}
EDITABLE_FIELDS = {'title', 'body', 'seo_title', 'seo_description', 'seo_slug', 'offer_version_ids', 'content_id'}


class ContentVersion(models.Model):
    _name = 'pi.content.version'
    _description = 'Versi Konten'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'content_id, version_no desc'

    content_id = fields.Many2one('pi.content', 'Konten', required=True, ondelete='cascade', index=True)
    version_no = fields.Integer('Versi Ke', readonly=True, copy=False)
    state = fields.Selection(VERSION_STATES, 'Status', default='draft', readonly=True, copy=False, index=True, tracking=True)
    title = fields.Char('Judul Terbit')
    body = fields.Html('Isi', sanitize=True)
    seo_title = fields.Char('Judul SEO', help='Judul di hasil pencarian. Kosong = memakai judul terbit. Idealnya paling banyak 60 huruf.')
    seo_description = fields.Text('Deskripsi SEO', help='Ringkasan di hasil pencarian. Idealnya 70–160 huruf.')
    seo_slug = fields.Char('Slug', help='Bagian akhir alamat halaman, mis. cara-kerja-anemometer. Terisi dari judul bila kosong.')
    seo_warnings = fields.Char('Saran SEO', compute='_compute_seo_warnings')
    offer_version_ids = fields.Many2many('pi.offer.version', 'pi_content_offer_version_rel', 'content_version_id', 'version_id',
                                         string='Versi Penawaran Dikutip',
                                         help='Wajib bila isi memuat harga atau ketentuan komersial. Begitu versi penawaran berakhir atau diganti, konten ditandai untuk diperbarui.')
    spec_snapshot_json = fields.Text('Revisi Spesifikasi Diperiksa', readonly=True, copy=False)
    submitter_id = fields.Many2one('res.users', 'Diajukan Oleh', readonly=True, copy=False)
    approval_request_id = fields.Many2one('clickerp.approval.request', 'Permintaan Persetujuan', readonly=True, copy=False, ondelete='set null')
    approved_by = fields.Many2one('res.users', 'Disetujui Oleh', readonly=True, copy=False)
    approved_at = fields.Datetime('Disetujui Pada', readonly=True, copy=False)
    content_hash = fields.Char('Sidik Isi', readonly=True, copy=False)
    company_id = fields.Many2one(related='content_id.company_id', store=True)

    _number_unique = models.Constraint('unique(content_id, version_no)', 'Nomor versi konten sudah dipakai.')

    @api.depends('title', 'seo_title', 'seo_description', 'content_id.keywords')
    def _compute_seo_warnings(self):
        for rec in self:
            warnings = []
            title = rec.seo_title or rec.title or ''
            if len(title) > 60:
                warnings.append(self.env._('judul SEO lebih dari 60 huruf'))
            if not rec.seo_description:
                warnings.append(self.env._('deskripsi SEO belum diisi'))
            elif not 70 <= len(rec.seo_description) <= 160:
                warnings.append(self.env._('deskripsi SEO sebaiknya 70–160 huruf'))
            keyword = (rec.content_id.keywords or '').split(',')[0].strip().lower()
            if keyword and keyword not in title.lower():
                warnings.append(self.env._('kata kunci utama belum ada di judul'))
            rec.seo_warnings = ', '.join(warnings) or False

    @api.depends('content_id.title', 'version_no')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s V%s' % (rec.content_id.title or '', rec.version_no or 1)

    @api.model_create_multi
    def create(self, vals_list):
        numbers = {}
        for vals in vals_list:
            if not is_internal(self.env):
                for key in SYSTEM_FIELDS:
                    vals.pop(key, None)
            content = self.env['pi.content'].browse(vals.get('content_id'))
            if not is_internal(self.env) and (content.state not in SCOPE_OPEN or content.id in numbers
                                              or content.sudo().version_ids.filtered(lambda v: v.state in ('draft', 'in_review', 'rejected'))):
                raise UserError(self.env._('Versi baru dibuat lewat tombol "Mulai Menulis" atau "Buat Versi Baru" pada konten.'))
            number = numbers.get(content.id) or max(content.sudo().version_ids.mapped('version_no'), default=0)
            numbers[content.id] = vals['version_no'] = number + 1
            vals.setdefault('title', content.title)
            if not vals.get('seo_slug'):
                vals['seo_slug'] = slugify(vals.get('title'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if SYSTEM_FIELDS & set(vals):
                raise AccessError(self.env._('Status versi diubah lewat tombol "Ajukan" dan keputusan persetujuan.'))
            if 'content_id' in vals:
                raise UserError(self.env._('Versi tidak dapat dipindahkan ke konten lain.'))
            locked = self.filtered(lambda v: v.state not in ('draft', 'rejected'))
            if EDITABLE_FIELDS & set(vals) and locked:
                raise UserError(self.env._('Versi "%s" sudah ditinjau/disetujui sehingga tidak dapat diubah. Klik "Buat Versi Baru" di konten.',
                                           locked[0].display_name))
        return super().write(vals)

    def unlink(self):
        if self.filtered(lambda v: v.state != 'draft'):
            raise UserError(self.env._('Versi yang pernah diajukan tidak dapat dihapus.'))
        return super().unlink()

    def _hash(self):
        self.ensure_one()
        payload = [self.title, str(self.body or ''), self.seo_title, self.seo_description, self.seo_slug, sorted(self.sudo().offer_version_ids.ids)]
        return hashlib.sha256(json.dumps(payload, default=str).encode()).hexdigest()

    # ------------------------------------------------------------------ paket terbit
    def action_copy_package(self):
        """Judul, isi, dan data SEO sekaligus ke papan klip. Hanya isi yang persis disetujui dan sumbernya masih berlaku,
        supaya yang ditempel di website sama dengan yang nanti dicatat terbit."""
        self.ensure_one()
        if self.state != 'approved':
            raise UserError(self.env._('Versi %s sudah digantikan versi yang lebih baru. Buka kontennya, lalu salin dari sana.', self.version_no)
                            if self.state == 'superseded' else
                            self.env._('Versi %s belum disetujui, jadi belum boleh disalin ke website. Tunggu keputusannya di Persetujuan.', self.version_no))
        version = self.sudo()
        problems = self.env['pi.content.sources'].problems(version)
        if version._hash() != version.content_hash:
            problems.insert(0, self.env._('Isi versi berbeda dari yang disetujui.'))
        if problems:
            raise UserError(self.env._('Belum bisa disalin karena sumbernya berubah. Klik "Buat Versi Baru" di konten, perbaiki, lalu ajukan lagi.\n%s', '\n'.join(problems)))
        seo = [(self.env._('Judul SEO'), self.seo_title or self.title or ''), (self.env._('Deskripsi SEO'), self.seo_description or ''), ('Slug', self.seo_slug or '')]
        body = str(self.body or '')
        # gambar dari ClickERP tidak bisa dibuka pengunjung website, jadi harus diunggah lagi di sana
        images = sum(not (src or '').startswith(('http://', 'https://')) for src in html.fromstring(f'<div>{body}</div>').xpath('.//img/@src'))
        message = self.env._('Tempel di editor website. Data SEO ada di bagian bawah: pindahkan ke kolomnya, lalu hapus dari isi halaman.')
        if images:
            message += ' ' + self.env._('Isinya memuat %s gambar yang harus Anda unggah sendiri di website.', images)
        return {'type': 'ir.actions.client', 'tag': 'clickerp_copy_package', 'params': {
            'html': str(Markup('<h1>%s</h1>%s<hr><p><strong>%s</strong></p><ul>%s</ul>') % (
                self.title or '', self.body or Markup(''), self.env._('Data SEO: pindahkan ke kolomnya, lalu hapus bagian ini'),
                Markup('').join(Markup('<li>%s: %s</li>') % row for row in seo))),
            'text': '\n\n'.join([f'{label.upper()}\n{value}' for label, value in [(self.env._('Judul'), self.title or ''), *seo]]
                                + [self.env._('Isi').upper() + '\n' + html2plaintext(body)]),
            'message': message}}

    # ------------------------------------------------------------------ alur
    def action_submit(self):
        sources = self.env['pi.content.sources']
        for rec in self:
            rec.check_access('write')
            if not (self.env.su or self.env.user.has_group(CONTENT)):
                raise AccessError(self.env._('Hanya tim Konten & Web yang dapat mengajukan konten.'))
            if rec.state not in ('draft', 'rejected'):
                raise UserError(self.env._('Hanya versi Draf atau Ditolak yang dapat diajukan.'))
            content = rec.content_id
            if content.state != 'drafting':
                raise UserError(self.env._('Konten "%s" tidak sedang ditulis.', content.title))
            from .sources import plain
            if not plain(rec.body):
                raise UserError(self.env._('Isi konten masih kosong. Tulis isinya dulu, lalu klik "Ajukan".'))
            if sources.mentions_price(rec) and not rec.offer_version_ids:
                raise UserError(self.env._('Isi memuat harga. Pilih "Versi Penawaran Dikutip" (harga yang sudah disetujui) atau hapus harganya.'))
            internal(rec.sudo()).write({'spec_snapshot_json': sources.snapshot(content)})
            problems = sources.problems(rec, check_spec=False)
            if problems:
                raise UserError(self.env._('Belum dapat diajukan:\n%s', '\n'.join(problems)))
            request = self.env['pi.content.approval'].submit(rec, content.owner_id)
            internal(rec.sudo()).write({'state': 'in_review', 'submitter_id': self.env.uid, 'approval_request_id': request.id})
            content._set_state('review')
            content.message_post(body=self.env._('Versi %s diajukan untuk ditinjau.', rec.version_no))
        return True

    def _clickerp_on_approval(self, request, state):
        rec = self.sudo()
        if rec.state != 'in_review' or rec.approval_request_id != request.sudo():
            return
        actor = self.env.user
        content = rec.content_id
        self.env['pi.content.approval'].check_decision(request, state, rec.submitter_id | content.owner_id)
        if state != 'approved':
            internal(rec).write({'state': 'rejected'})
            content._set_state('drafting')
            self.env['pi.decision']._log('content_approval', content, 'refused', self.env._('Konten %s ditolak', rec.display_name),
                                         approval=request, user=actor)
            content.message_post(body=self.env._('Versi %(v)s ditolak oleh %(u)s. Perbaiki, lalu ajukan lagi.', v=rec.version_no, u=actor.name))
            return
        problems = self.env['pi.content.sources'].problems(rec)
        if problems:
            raise UserError(self.env._('Sumber berubah sejak diajukan; tolak agar penulis memperbaikinya:\n%s', '\n'.join(problems)))
        internal(content.version_ids.filtered(lambda v: v.state == 'approved' and v != rec)).write({'state': 'superseded'})
        internal(rec).write({'state': 'approved', 'approved_by': actor.id, 'approved_at': self.env.cr.now(), 'content_hash': rec._hash()})
        content._set_state('approved', update_reason=False)
        self.env['pi.spec.impact'].sudo().search([('res_model', '=', 'pi.content'), ('res_id', '=', content.id), ('state', '=', 'open')]).action_done()
        self.env['pi.decision']._log('content_approval', content, 'approved', self.env._('Konten %s disetujui', rec.display_name),
                                     approval=request, user=actor, evidence={'version': rec.id, 'hash': rec.content_hash,
                                                                             'spec': rec.spec_snapshot_json, 'offers': rec.offer_version_ids.ids})
        content.message_post(body=self.env._('Versi %(v)s disetujui oleh %(u)s.', v=rec.version_no, u=actor.name))
        self.env['clickerp.domain.event']._emit('pi.content.approved', content, {'version': rec.id}, key=f'pi.content.approved:{rec.id}')

    def _on_approval_cancelled(self, request):
        if self.state == 'in_review' and self.approval_request_id == request:
            internal(self.sudo()).write({'state': 'draft', 'approval_request_id': False})
            self.content_id._set_state('drafting')
