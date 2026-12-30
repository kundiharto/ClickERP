"""Bagian bersama URL yang diperiksa (halaman produk dan publikasi) serta riwayat pemeriksaannya."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, sealed

from .website import LIVE  # noqa: F401  (dipakai bersama modul konten)

CONTENT = 'clickerp_pi_core.group_pi_content'
CHECK_FIELDS = {'http_status', 'last_checked_at', 'last_error', 'fail_count'}
HARD_FAILS_NEEDED = 1
SOFT_FAILS_NEEDED = 2
UNCHECKED = {'fail_count': 0, 'last_checked_at': False, 'http_status': 0, 'last_error': False}   # alamat baru belum pernah diperiksa


class LinkTarget(models.AbstractModel):
    _name = 'pi.link.target'
    _description = 'URL yang Diperiksa'

    url = fields.Char('URL', index=True, help='Alamat halaman persis seperti di peramban. Harus berada di domain website yang dipilih.')
    http_status = fields.Integer('Status HTTP', readonly=True, copy=False)
    last_checked_at = fields.Datetime('Terakhir Diperiksa', readonly=True, copy=False)
    last_error = fields.Char('Hasil Pemeriksaan', readonly=True, copy=False)
    fail_count = fields.Integer('Gagal Berturut-turut', readonly=True, copy=False)

    @api.constrains('url', 'website_id')
    def _check_url(self):
        for rec in self.filtered('url'):
            problem = rec.website_id._url_problem(rec.url)
            if problem:
                raise ValidationError(problem)

    def _link_broken_after(self, result):
        """True bila kegagalan ini sudah cukup untuk menyatakan tautan rusak (galat pasti: sekali; gangguan sesaat: dua kali)."""
        needed = HARD_FAILS_NEEDED if result['kind'] == 'hard' else SOFT_FAILS_NEEDED
        return self.fail_count >= needed

    def _apply_check(self, result):
        """Catat hasil pemeriksaan (jalur sistem). Hasil 'skip' hanya mencatat waktu."""
        self.ensure_one()
        vals = {'last_checked_at': self.env.cr.now(), 'http_status': result['status'], 'last_error': result['error'] or False}
        if result['kind'] == 'ok':
            vals['fail_count'] = 0
        elif result['kind'] != 'skip':
            vals['fail_count'] = self.fail_count + 1
        internal(self.sudo()).write(vals)
        internal(self.env['pi.link.check'].sudo()).create({
            'res_model': self._name, 'res_id': self.id, 'website_id': self.website_id.id, 'url': self.url,
            'http_status': result['status'], 'result': result['kind'], 'error': result['error'] or False,
            'duration_ms': result['duration_ms'], 'company_id': self.company_id.id or self.env.company.id})

    def action_change_url(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ganti Alamat'), 'res_model': 'pi.url.change.wizard', 'view_mode': 'form', 'target': 'new',
                'context': {'default_publication_id' if self._name == 'pi.publication' else 'default_mapping_id': self.id}}

    def _change_url(self, new_url, kind, reason=False):
        """Pindahkan alamatnya dengan sengaja (tombol "Ganti Alamat"); alamat lamanya tercatat."""
        self.ensure_one()
        self.check_access('write')
        if self._name == 'pi.product.website':
            self.website_id._refuse_clash(new_url, product=self.product_tmpl_id)
        old_url = self.url
        internal(self.sudo()).write({'url': new_url, **UNCHECKED, **({'broken': False} if 'broken' in self._fields else {})})
        self.env['pi.url.history']._record(self, old_url, new_url, kind, reason)

    def action_recheck(self):
        self.check_access('read')
        if not (self.env.su or self.env.user.has_group(CONTENT)):
            raise AccessError(self.env._('Hanya tim Konten & Web yang dapat memeriksa tautan.'))
        checker = self.env['pi.link.checker']
        for rec in self.filtered('url'):
            checker._check_target(rec)
        return True


class ProductWebsite(models.Model):
    _name = 'pi.product.website'
    _inherit = 'pi.link.target'
    _description = 'Halaman Produk per Website'
    _order = 'product_tmpl_id, website_id'

    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, ondelete='cascade', index=True)
    website_id = fields.Many2one('pi.website', 'Website', required=True, ondelete='restrict', index=True)
    intent = fields.Selection([('publish', 'Harus tampil di website ini'), ('do_not_publish', 'Jangan ditampilkan di sini')], 'Rencana',
                              default='publish', required=True, help='"Harus tampil" menjadikan website ini target: bila belum ada URL atau publikasi, sistem mengingatkan.')
    intent_reason = fields.Char('Alasan', help='Mengapa produk ini tidak boleh tampil di website ini. Ikut disebut saat publikasinya ditahan.')
    slug = fields.Char('Slug', help='Bagian akhir alamat yang direncanakan.')
    link_state = fields.Selection([('none', 'Belum ada URL'), ('unchecked', 'Belum diperiksa'), ('ok', 'Tautan sehat'), ('broken', 'Tautan rusak')],
                                  'Status Tautan', compute='_compute_link_state', store=True, index=True)
    broken = fields.Boolean('Rusak', readonly=True, copy=False)
    note = fields.Char('Catatan')
    company_id = fields.Many2one('res.company', 'Perusahaan', related='website_id.company_id', store=True)

    _unique_pair = models.Constraint('unique(product_tmpl_id, website_id)', 'Produk ini sudah dipetakan ke website tersebut. Ubah baris yang ada.')

    @api.depends('url', 'broken', 'last_checked_at', 'fail_count')
    def _compute_link_state(self):
        for rec in self:
            rec.link_state = 'none' if not rec.url else 'broken' if rec.broken else 'ok' if rec.last_checked_at and not rec.fail_count else 'unchecked'

    @api.depends('product_tmpl_id', 'website_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s @ %s' % (rec.product_tmpl_id.name or '', rec.website_id.name or '')

    @api.model_create_multi
    def create(self, vals_list):
        if is_internal(self.env):
            return super().create(vals_list)
        model, vals_list = sealed(self, vals_list, CHECK_FIELDS | {'broken', 'link_state'})
        records = super(ProductWebsite, model).create(vals_list).with_env(self.env)
        for rec in records:
            rec.website_id._refuse_clash(rec.url, product=rec.product_tmpl_id)
        records._apply_exclusion()
        return records

    def write(self, vals):
        if not is_internal(self.env):
            if (CHECK_FIELDS | {'broken'}) & set(vals):
                raise AccessError(self.env._('Status tautan diisi oleh pemeriksa tautan, bukan diedit langsung.'))
            before = [(rec, rec.url, rec.website_id, rec.product_tmpl_id, rec.intent == 'do_not_publish') for rec in self]
            res = super().write(vals)
            if 'url' in vals or 'website_id' in vals:
                internal(self).write({'broken': False, **UNCHECKED})
                for rec, url, website, _product, _excluded in before:
                    if url != rec.url:
                        rec.website_id._refuse_clash(rec.url, product=rec.product_tmpl_id)
                    self.env['pi.url.history']._record(rec, url, rec.url, 'edited', website=website)
            if {'intent', 'intent_reason', 'product_tmpl_id', 'website_id'} & set(vals):
                self._release_exclusion(before)
                self._apply_exclusion()
            return res
        return super().write(vals)

    def unlink(self):
        before = [(rec, rec.url, rec.website_id, rec.product_tmpl_id, rec.intent == 'do_not_publish') for rec in self]
        for rec, url, website, _product, _excluded in before:
            self.env['pi.url.history']._record(rec, url, False, 'removed', website=website)
        res = super().unlink()
        self._release_exclusion(before)
        return res

    # ------------------------------------------------------------------ rencana "Jangan ditampilkan di sini"
    def _exclusion(self):
        """Kalimat larangannya, atau False."""
        self.ensure_one()
        if self.intent != 'do_not_publish':
            return False
        reason = f' ({self.intent_reason})' if self.intent_reason else ''
        return self.env._('Produk "%(p)s" tidak boleh ditampilkan di %(w)s%(r)s. Bila sekarang boleh, ubah "Rencana" di Produk Intelijen ▸ Kehadiran Digital ▸ Halaman Produk per Website.',
                          p=self.product_tmpl_id.name, w=self.website_id.name, r=reason)

    @api.model
    def _excluded(self, products, websites):
        """Larangan tampil untuk produk dan website ini, satu kalimat per pasangan."""
        rows = self.sudo().search([('product_tmpl_id', 'in', products.ids), ('website_id', 'in', websites.ids), ('intent', '=', 'do_not_publish')])
        return [row._exclusion() for row in rows]

    def _apply_exclusion(self):
        """Halaman yang tayang diminta ditarik, dan yang terjadwal diberi tahu sebabnya."""
        Publication = self.env['pi.publication'].sudo()
        for rec in self.sudo().filtered(lambda r: r.intent == 'do_not_publish'):
            found = Publication.search([('website_id', '=', rec.website_id.id), ('content_id.product_ids', 'in', rec.product_tmpl_id.id)])
            found.filtered(lambda p: p.state in ('published', 'stale', 'broken'))._request_unpublish(rec._exclusion(), excluded=True)
            waiting = found.filtered(lambda p: p.state == 'scheduled')
            internal(waiting).write({'block_reason': rec._exclusion(), 'excluded': True})

    def _release_exclusion(self, before):
        for _rec, _url, website, product, excluded in before:
            if excluded:
                self.env['pi.publication'].sudo().search([
                    ('website_id', '=', website.id), ('content_id.product_ids', 'in', product.id), ('excluded', '=', True)])._release_exclusion()

    @api.model
    def _merge_effects(self, winner, loser):
        """Akibat menggabungkan `loser` ke `winner` bagi halaman website: larangan yang ikut pindah dan halaman yang akan diminta ditarik."""
        rows = self.sudo().search([('product_tmpl_id', 'in', (winner | loser).ids), ('intent', '=', 'do_not_publish')])
        own = rows.filtered(lambda r: r.product_tmpl_id == winner).website_id
        out = [self.env._('Larangan tampil di %(w)s%(r)s ikut berlaku untuk "%(p)s".', w=row.website_id.name, p=winner.name,
                          r=f' ({row.intent_reason})' if row.intent_reason else '') for row in rows if row.website_id not in own]
        live = self.env['pi.publication'].sudo().search([
            ('website_id', 'in', rows.website_id.ids), ('content_id.product_ids', 'in', (winner | loser).ids), ('state', 'in', ('published', 'stale', 'broken'))])
        if live:
            out.append(self.env._('Halaman tayang ini akan diminta ditarik: %s.', ', '.join(live.mapped('display_name'))))
        return out

    def _fold_into(self, keeper):
        """Produk digabung dan keduanya sudah punya baris di website ini: satukan ke `keeper`. Baris ini dikosongkan, tidak dihapus.
        Mengembalikan alamat yang tidak dipakai lagi (kini di Riwayat Alamat), atau False."""
        self.ensure_one()
        lost = self.url if keeper.url and keeper.url != self.url else False
        values = {f: self[f] for f in ('url', 'slug', 'note') if self[f] and not keeper[f]}
        if self.intent == 'do_not_publish' and keeper.intent != 'do_not_publish':   # larangan yang ditulis orang mengalahkan rencana bawaan
            values.update(intent='do_not_publish', intent_reason=self.intent_reason)
        self.env['pi.url.history']._record(keeper, lost, keeper.url, 'merged', self.env._('Milik "%s" sebelum digabung', self.product_tmpl_id.name))
        internal(self).write({'url': False, 'broken': False, **UNCHECKED, 'intent': 'do_not_publish',
                              'intent_reason': self.env._('Digabung ke "%s"', keeper.product_tmpl_id.name)})
        internal(keeper).write(values)
        return lost

    def _apply_check(self, result):
        super()._apply_check(result)
        if result['kind'] == 'ok':
            internal(self.sudo()).write({'broken': False})
        elif result['kind'] != 'skip' and self._link_broken_after(result) and not self.broken:
            internal(self.sudo()).write({'broken': True})
            self.env['clickerp.domain.event']._emit('pi.publication.broken', self, {'url': self.url, 'error': result['error']},
                                                    key=f'pi.publication.broken:{self._name}:{self.id}:{self.env.cr.now().isoformat()}')


class LinkCheck(models.Model):
    _name = 'pi.link.check'
    _description = 'Riwayat Pemeriksaan Tautan'
    _order = 'id desc'
    _rec_name = 'url'

    res_model = fields.Char('Model', readonly=True, index=True)
    res_id = fields.Many2oneReference('Rekaman', model_field='res_model', readonly=True, index=True)
    website_id = fields.Many2one('pi.website', 'Website', readonly=True, ondelete='cascade', index=True)
    url = fields.Char('URL', readonly=True)
    http_status = fields.Integer('Status HTTP', readonly=True)
    result = fields.Selection([('ok', 'Sehat'), ('soft', 'Gangguan (dicoba lagi)'), ('hard', 'Rusak'), ('skip', 'Dilewati')], 'Hasil', readonly=True)
    error = fields.Char('Keterangan', readonly=True)
    duration_ms = fields.Integer('Lama (ms)', readonly=True)
    create_date = fields.Datetime('Waktu', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Riwayat pemeriksaan dibuat oleh pemeriksa tautan.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('Riwayat pemeriksaan tidak dapat diubah.'))

    @api.autovacuum
    def _gc_old_checks(self):
        limit = fields.Datetime.subtract(self.env.cr.now(), days=180)
        self.sudo().search([('create_date', '<', limit)], limit=5000).unlink()
