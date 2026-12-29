"""Riwayat alamat halaman: bahan pengalihan 301. Alamat lama tidak boleh hilang tanpa jejak, dan jejaknya tidak bisa diubah siapa pun."""
from odoo import api, fields, models
from odoo.exceptions import AccessError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .website import LIVE, url_key

KINDS = [('moved', 'Halaman dipindah'), ('version', 'Diganti versi baru'), ('edited', 'Diubah di daftar'), ('merged', 'Produk digabung'),
         ('correction', 'Salah catat'), ('planned', 'Diubah sebelum tayang'), ('removed', 'Barisnya dihapus')]
REDIRECT_KINDS = ('moved', 'version', 'edited', 'merged')


class UrlHistory(models.Model):
    _name = 'pi.url.history'
    _description = 'Riwayat Alamat Halaman'
    _order = 'id desc'

    name = fields.Char('Halaman', readonly=True, help='Nama halaman saat alamatnya diganti.')
    website_id = fields.Many2one('pi.website', 'Website', required=True, readonly=True, ondelete='restrict', index=True)
    old_url = fields.Char('Alamat Lama', required=True, readonly=True, index=True)
    new_url = fields.Char('Alamat Baru', readonly=True)
    kind = fields.Selection(KINDS, 'Sebab', required=True, readonly=True)
    reason = fields.Char('Keterangan', readonly=True)
    was_live = fields.Boolean('Pernah Tayang', readonly=True, index=True, help='Alamat lamanya pernah dipakai pengunjung dan mesin pencari.')
    redirect = fields.Boolean('Calon Pengalihan', compute='_compute_redirect', search='_search_redirect',
                              help='Perlu dialihkan (301) di website. Dihitung saat dibuka: alamat yang kini dipakai lagi, atau yang halaman akhirnya sudah turun, tidak ikut.')
    target_url = fields.Char('Dialihkan Ke', compute='_compute_redirect', help='Alamat terakhir halaman ini, walau sudah berpindah beberapa kali.')
    user_id = fields.Many2one('res.users', 'Diganti Oleh', required=True, readonly=True)
    create_date = fields.Datetime('Waktu', readonly=True)
    res_model = fields.Char('Model', readonly=True, index=True)
    res_id = fields.Many2oneReference('Rekaman', model_field='res_model', readonly=True, index=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', related='website_id.company_id', store=True)

    @api.model
    def _record(self, record, old_url, new_url, kind, reason=False, website=None):
        """Catat satu pergantian. Tidak ada yang dicatat bila alamat lamanya kosong atau tidak berubah."""
        if not old_url or old_url == new_url:
            return self.browse()
        return internal(self.sudo()).create({
            'name': record.display_name, 'website_id': (website or record.website_id).id, 'old_url': old_url, 'new_url': new_url or False, 'kind': kind,
            'reason': reason or False, 'was_live': kind in REDIRECT_KINDS, 'user_id': self.env.uid,
            'res_model': record._name, 'res_id': record.id})

    @api.model
    def _redirects(self, website):
        """{id riwayat: alamat tujuan} yang masih perlu dialihkan di satu website, langsung ke alamat terakhirnya dan tanpa putaran."""
        live = {url_key(url) for url in [
            *self.env['pi.publication'].sudo().search([('website_id', '=', website.id), ('state', 'in', LIVE), ('url', '!=', False)]).mapped('url'),
            *self.env['pi.product.website'].sudo().search([('website_id', '=', website.id), ('url', '!=', False)]).mapped('url')]}
        latest = {}
        for row in self.sudo().search([('website_id', '=', website.id), ('new_url', '!=', False), ('kind', '!=', 'planned')], order='id'):
            latest[url_key(row.old_url)] = row
        out = {}
        for key, row in latest.items():
            seen, target = {key}, row
            while url_key(target.new_url) not in live and url_key(target.new_url) not in seen and url_key(target.new_url) in latest:
                seen.add(url_key(target.new_url))
                target = latest[url_key(target.new_url)]
            if row.was_live and key not in live and url_key(target.new_url) in live:
                out[row.id] = target.new_url
        return out

    @api.depends('website_id')
    def _compute_redirect(self):
        for website, rows in self.grouped('website_id').items():
            targets = self._redirects(website) if website else {}
            for row in rows:
                row.target_url = targets.get(row.id, False)
                row.redirect = row.id in targets

    @api.model
    def _search_redirect(self, operator, value):
        if operator != 'in':
            return NotImplemented
        sites = self.sudo().search([('was_live', '=', True)]).website_id
        ids = [row for site in sites for row in self._redirects(site)]
        wanted = set(value)
        if wanted == {True, False}:
            return fields.Domain.TRUE
        return [('id', 'in' if True in wanted else 'not in', ids)]

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Riwayat alamat dicatat otomatis saat alamat halaman diganti.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('Riwayat alamat tidak dapat diubah.'))

    def unlink(self):
        raise AccessError(self.env._('Riwayat alamat tidak dapat dihapus.'))
