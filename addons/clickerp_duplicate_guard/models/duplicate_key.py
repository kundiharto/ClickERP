import hashlib
from datetime import timedelta

from odoo import api, fields, models

KEEP_DAYS = 90


class DuplicateKey(models.Model):
    _name = 'clickerp.duplicate.key'
    _description = 'Kunci Simpan'
    _log_access = False

    name = fields.Char('Sidik', required=True, readonly=True)
    touched = fields.Datetime('Terakhir', readonly=True, index=True)
    res_model = fields.Char('Model', readonly=True)
    res_id = fields.Many2oneReference('Rekaman', model_field='res_model', readonly=True)
    content = fields.Char('Sidik isi', readonly=True)

    _name_unique = models.Constraint('unique(name)', 'Kunci ini sudah ada.')

    @api.model
    def _digest(self, text):
        return hashlib.sha256(text.encode()).hexdigest()

    @api.model
    def _touch(self, text):
        """Pegang satu kunci sampai transaksi selesai. Dua transaksi yang memegang kunci yang sama pada saat bersamaan tidak bisa sama-sama
        berhasil: yang kedua gagal serialisasi, diulang otomatis oleh Odoo, lalu melihat data yang disimpan transaksi pertama."""
        self.env.cr.execute(
            'INSERT INTO clickerp_duplicate_key (name, touched) VALUES (%s, %s) ON CONFLICT (name) DO UPDATE SET touched = EXCLUDED.touched RETURNING id',
            [self._digest(text), fields.Datetime.now()], log_exceptions=False)
        return self.browse(self.env.cr.fetchone()[0])

    @api.autovacuum
    def _gc_keys(self):
        self.search([('touched', '<', fields.Datetime.now() - timedelta(days=KEEP_DAYS))]).unlink()
