from urllib.parse import urlsplit

from odoo import fields, models
from odoo.exceptions import UserError
from odoo.fields import Command

from odoo.addons.clickerp_smartfill.lib.tabular import TableError

from ..lib.search_console import read_export


class WebSearchImport(models.TransientModel):
    _name = 'clickerp.web.search.import'
    _description = 'Impor dari Search Console'

    website_id = fields.Many2one('website', 'Situs', required=True, default=lambda self: self.env['clickerp.web.page.report']._default_website())
    file = fields.Binary('Berkas', required=True, attachment=False)
    file_name = fields.Char()
    date_from = fields.Date('Dari', help='Hanya untuk berkas CSV tunggal. Berkas ZIP sudah memuat tanggalnya.')
    date_to = fields.Date('Sampai')

    def _same_site(self, url):
        """Properti domain di Search Console bisa memuat beberapa subdomain; yang bukan alamat situs ini dilewati."""
        def host(address):
            return (urlsplit(address if '//' in address else f'//{address}').hostname or '').removeprefix('www.')
        try:
            own = host(self.website_id.sudo().domain or '')
            return not own or not host(url) or host(url) == own
        except ValueError:
            return False

    def _store(self, kind, rows, period, page_path=False):
        """Mengganti isi berkas dengan rentang yang sama, supaya impor ulang tidak dobel. sudo: haknya sudah diperiksa saat jendela ini dibuat."""
        Batch = self.env['clickerp.web.search.batch'].sudo()
        key = {'website_id': self.website_id.id, 'kind': kind, 'page_path': page_path, 'date_from': period[0], 'date_to': period[1]}
        batch = Batch.search([(name, '=', value) for name, value in key.items()], limit=1) or Batch.create(key)
        batch.write({'file_name': self.file_name, 'line_ids': [Command.clear(), *(Command.create(row) for row in rows)]})

    def _pages(self, rows):
        """Beberapa alamat bisa berujung ke halaman yang sama: klik dan tayangan dijumlahkan, posisinya ditimbang menurut tayangan."""
        merged = {}
        for url, clicks, impressions, position in rows:
            path = self._same_site(url) and self.website_id._page_path(url)
            if path:
                total = merged.setdefault(path, [0, 0, 0.0, 0])
                weight = max(impressions, 1)
                merged[path] = [total[0] + clicks, total[1] + impressions, total[2] + position * weight, total[3] + weight]
        return [{'name': path, 'clicks': c, 'impressions': i, 'position': p / w} for path, (c, i, p, w) in merged.items()]

    def action_import(self):
        self.ensure_one()
        _ = self.env._
        self.check_access('write')
        try:
            data = read_export(self.file.content, self.file_name or '')
        except TableError as error:
            raise UserError(str(error)) from None
        period = data['period'] or (self.date_from, self.date_to)
        if not all(period):
            raise UserError(_('Berkas ini tidak memuat tanggalnya. Isi tanggal Dari dan Sampai sesuai rentang di Search Console, atau unggah berkas ZIP-nya.'))
        if period[0] > period[1]:
            raise UserError(_('Tanggal “Dari” harus sebelum tanggal “Sampai”.'))
        page_path = bool(data['page_url']) and self.website_id._page_path(data['page_url'])
        pages = self._pages(data['page'])
        if data['page'] and not pages:
            raise UserError(_('Semua alamat di berkas ini milik situs lain. Pilih situs yang benar.'))
        if pages and not page_path:   # ekspor yang disaring satu halaman bukan rekap seluruh situs
            self._store('page', pages, period)
        if data['query']:
            queries = {name: {'name': name, 'clicks': c, 'impressions': i, 'position': p} for name, c, i, p in data['query']}
            self._store('query', queries.values(), period, page_path)
        return self.env['clickerp.web.page.report'].create({'website_id': self.website_id.id, 'date_from': period[0], 'date_to': period[1]})._action()
