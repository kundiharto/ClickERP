from odoo import fields, models


class WebSearchBatch(models.Model):
    """Satu tabel dari satu berkas ekspor Search Console. Situs, jenis, dan rentangnya unik, jadi berkas yang sama mengganti, bukan menambah."""
    _name = 'clickerp.web.search.batch'
    _description = 'Berkas Search Console'
    _order = 'date_to desc, id desc'
    _rec_name = 'file_name'

    website_id = fields.Many2one('website', 'Situs', required=True, readonly=True, ondelete='cascade')
    kind = fields.Selection([('page', 'Halaman'), ('query', 'Kata kunci')], 'Isi', required=True, readonly=True)
    page_path = fields.Char('Khusus Halaman', readonly=True, help='Terisi bila ekspornya disaring untuk satu halaman.')
    date_from = fields.Date('Dari', required=True, readonly=True)
    date_to = fields.Date('Sampai', required=True, readonly=True)
    file_name = fields.Char('Berkas', readonly=True)
    line_ids = fields.One2many('clickerp.web.search.line', 'batch_id', 'Isi Berkas', readonly=True)
    line_count = fields.Integer('Jumlah Baris', compute='_compute_line_count')

    _once = models.UniqueIndex("(website_id, kind, date_from, date_to, COALESCE(page_path, ''))", 'Rentang ini sudah pernah diimpor.')

    def _compute_line_count(self):
        counts = dict(self.env['clickerp.web.search.line']._read_group([('batch_id', 'in', self.ids)], ['batch_id'], ['__count']))
        for batch in self:
            batch.line_count = counts.get(batch, 0)


class WebSearchLine(models.Model):
    _name = 'clickerp.web.search.line'
    _description = 'Angka Search Console'
    _order = 'clicks desc, impressions desc, id'

    batch_id = fields.Many2one('clickerp.web.search.batch', required=True, readonly=True, ondelete='cascade', index=True)
    name = fields.Char('Halaman atau Kata Kunci', required=True, readonly=True)
    page_path = fields.Char(related='batch_id.page_path', string='Khusus Halaman')
    clicks = fields.Integer('Klik', readonly=True)
    impressions = fields.Integer('Tayangan', readonly=True)
    position = fields.Float('Posisi', digits=(6, 1), readonly=True)
