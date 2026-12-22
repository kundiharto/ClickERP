"""Bagian bersama URL yang diperiksa (halaman produk dan publikasi) serta riwayat pemeriksaannya."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

CONTENT = 'clickerp_pi_core.group_pi_content'
CHECK_FIELDS = {'http_status', 'last_checked_at', 'last_error', 'fail_count'}
HARD_FAILS_NEEDED = 1
SOFT_FAILS_NEEDED = 2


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
        if not is_internal(self.env):
            vals_list = [{k: v for k, v in vals.items() if k not in CHECK_FIELDS | {'broken'}} for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if (CHECK_FIELDS | {'broken'}) & set(vals):
                raise AccessError(self.env._('Status tautan diisi oleh pemeriksa tautan, bukan diedit langsung.'))
            if 'url' in vals or 'website_id' in vals:
                vals = dict(vals)
                res = super().write(vals)
                internal(self).write({'broken': False, 'fail_count': 0, 'http_status': 0, 'last_checked_at': False, 'last_error': False})
                return res
        return super().write(vals)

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
