"""Ganti Alamat: satu-satunya jalan memindahkan halaman yang sudah tayang. Alamat lamanya tersimpan di Riwayat Alamat."""
from odoo import api, fields, models
from odoo.exceptions import UserError


class UrlChange(models.TransientModel):
    _name = 'pi.url.change.wizard'
    _description = 'Ganti Alamat Halaman'

    publication_id = fields.Many2one('pi.publication', readonly=True)
    mapping_id = fields.Many2one('pi.product.website', readonly=True)
    old_url = fields.Char('Alamat Sekarang', compute='_compute_old_url')
    new_url = fields.Char('Alamat Baru', required=True)
    kind = fields.Selection([('moved', 'Halamannya dipindah'), ('correction', 'Alamatnya salah catat')], 'Sebab', default='moved', required=True,
                            help='Dipindah: alamat lama disimpan sebagai calon pengalihan 301. Salah catat: alamat lama tidak pernah dipakai, jadi tidak perlu dialihkan.')
    reason = fields.Char('Keterangan')
    waiting = fields.Boolean(compute='_compute_old_url')

    def _target(self):
        return self.publication_id or self.mapping_id

    @api.depends('publication_id', 'mapping_id')
    def _compute_old_url(self):
        for rec in self:
            live = rec.publication_id._live_page() if rec.publication_id.state == 'scheduled' else rec.publication_id.browse()
            rec.waiting = bool(live)
            rec.old_url = (live or rec._target()).url

    def action_apply(self):
        self.ensure_one()
        new_url = self.new_url.strip()
        if new_url == self._target().url:
            raise UserError(self.env._('Alamatnya masih sama. Isi alamat yang baru.'))
        self._target()._change_url(new_url, self.kind, self.reason)
        return {'type': 'ir.actions.act_window_close'}
