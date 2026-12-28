"""Ditanyakan hanya bila halaman yang dicatat terbit tidak bisa dibuka server atau judulnya lain. Orangnya yang memutuskan."""
from odoo import api, fields, models


class PublicationConfirm(models.TransientModel):
    _name = 'pi.publication.confirm'
    _description = 'Pastikan Halaman Sebelum Dicatat Terbit'

    doubts = fields.Json(readonly=True)     # {id publikasi: peringatan}
    note = fields.Text('Hasil Pemeriksaan', compute='_compute_note')

    @api.depends('doubts')
    def _compute_note(self):
        for rec in self:
            publications = self.env['pi.publication'].browse(map(int, rec.doubts or {}))
            rec.note = '\n\n'.join(f'{p.website_id.name}: {p.url}\n{rec.doubts[str(p.id)]}' for p in publications)

    def action_confirm(self):
        self.ensure_one()
        doubts = {int(key): note for key, note in (self.doubts or {}).items()}
        return self.env['pi.publication'].browse(doubts)._publish(accepted=doubts)
