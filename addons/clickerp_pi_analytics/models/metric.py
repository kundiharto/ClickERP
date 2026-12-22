"""Katalog metrik: satu tempat untuk definisi, rumus, sumber, dan pemilik setiap angka di dasbor."""
from odoo import fields, models
from odoo.exceptions import AccessError

AREAS = [('demand', 'Permintaan'), ('sourcing', 'Sourcing'), ('commercial', 'Komersial'), ('content', 'Konten'), ('presence', 'Kehadiran Digital')]
UNITS = [('count', 'Jumlah'), ('percent', 'Persen'), ('days', 'Hari'), ('number', 'Angka')]
# Definisi menyatu dengan kode perhitungannya; yang boleh diatur admin hanya pemilik, urutan, dan tampil/tidaknya.
EDITABLE = {'owner_id', 'active', 'sequence'}


class Metric(models.Model):
    _name = 'pi.metric'
    _description = 'Katalog Metrik Product Intelligence'
    _order = 'area, sequence, id'

    name = fields.Char('Metrik', required=True)
    code = fields.Char('Kode', required=True, index=True, readonly=True)
    area = fields.Selection(AREAS, 'Bidang', required=True, index=True, readonly=True)
    definition = fields.Text('Definisi', required=True, readonly=True)
    formula = fields.Text('Rumus', required=True, readonly=True)
    source = fields.Char('Sumber Data', required=True, readonly=True)
    unit = fields.Selection(UNITS, 'Satuan', required=True, default='count', readonly=True)
    good = fields.Selection([('up', 'Makin tinggi makin baik'), ('down', 'Makin rendah makin baik'), ('neutral', 'Netral')], 'Arah Baik',
                            required=True, default='neutral', readonly=True)
    owner_role = fields.Char('Peran Pemilik', required=True, readonly=True)
    owner_id = fields.Many2one('res.users', 'Penanggung Jawab', domain=[('share', '=', False)],
                               help='Orang yang ditanya bila angka ini janggal. Boleh dikosongkan; yang tampil adalah peran pemiliknya.')
    cost_only = fields.Boolean('Hanya untuk yang Berhak Melihat Biaya', readonly=True,
                               help='Memuat harga beli atau margin. Peran lain melihat keterangan "terbatas", bukan angkanya.')
    unavailable_reason = fields.Text('Mengapa Tidak Tersedia', readonly=True,
                                     help='Terisi bila sumber datanya belum ada. Dasbor menampilkan "Tidak tersedia", bukan nol.')
    sequence = fields.Integer('Urutan', default=10)
    active = fields.Boolean('Tampil di Dasbor', default=True)

    _code_unique = models.Constraint('unique(code)', 'Kode metrik sudah dipakai.')

    def write(self, vals):
        if not self.env.su and set(vals) - EDITABLE:
            raise AccessError(self.env._('Definisi metrik menyatu dengan cara menghitungnya, jadi tidak dapat diubah di sini. '
                                         'Yang dapat diatur: penanggung jawab, urutan, dan tampil atau tidaknya.'))
        return super().write(vals)
