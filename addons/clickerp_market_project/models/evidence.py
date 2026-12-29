from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

KINDS = [('notice', 'Pengumuman atau rencana pengadaan'), ('meeting', 'Catatan rapat'), ('need', 'Spesifikasi yang diminta'), ('proposal', 'Rekomendasi produk yang kita berikan'), ('talk', 'Percakapan dengan pihak proyek'),
         ('visit', 'Kunjungan lokasi'), ('result', 'Pengumuman pemenang'), ('other', 'Lainnya')]


class MarketEvidence(models.Model):
    _name = 'clickerp.market.evidence'
    _description = 'Bukti Proyek'
    _order = 'date desc, id desc'

    project_id = fields.Many2one('clickerp.market.project', required=True, index=True, ondelete='cascade')
    kind = fields.Selection(KINDS, 'Jenis', required=True)
    source_class = fields.Selection([('public', 'Publik'), ('business', 'Hubungan bisnis kita')], 'Sifatnya', required=True, default='business',
                                    help='Publik: bisa dibuka siapa pun. Dokumen pengadaan yang belum diumumkan dan penawaran pesaing tidak boleh disimpan di sini.')
    name = fields.Char('Keterangan', required=True)
    link = fields.Char('Tautan atau Nomor')
    date = fields.Date('Tanggal', required=True, default=lambda s: s.env.company._clickerp_local_day())
    attachment_ids = fields.Many2many('ir.attachment', string='Lampiran')
    user_id = fields.Many2one('res.users', 'Dicatat Oleh', readonly=True, default=lambda s: s.env.user)

    def _official(self):
        """Rujukan resmi hanya yang publik dan bisa dibuka lagi."""
        return self.filtered(lambda e: e.source_class == 'public' and e.kind in ('notice', 'result') and (e.link or '').strip())

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            vals_list = [{**vals, 'user_id': self.env.uid} for vals in vals_list]
        records = super().create(vals_list)
        records._own_files()
        records.project_id._touch()
        return records

    def _own_files(self):
        """Lampiran ikut bukti ini, supaya pemeriksanya juga bisa membukanya."""
        for rec in self.sudo():
            rec.attachment_ids.filtered(lambda a: not a.res_id).write({'res_model': rec._name, 'res_id': rec.id})

    def write(self, vals):
        if not self.env.su and self.filtered(lambda e: e.user_id != self.env.user) and not self.env.user.has_group('sales_team.group_sale_manager'):
            raise AccessError(self.env._('Bukti hanya diubah pencatatnya atau Manajer Penjualan.'))
        if not self.env.su and self.project_id.filtered(lambda p: p.verify_state == 'verified') and {'kind', 'source_class', 'link', 'date', 'project_id', 'name', 'attachment_ids'} & set(vals):
            raise UserError(self.env._('Bukti yang dipakai saat verifikasi tidak diubah. Tambahkan bukti baru.'))
        res = super().write(vals)
        if 'attachment_ids' in vals:
            self._own_files()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_open(self):
        if not self.env.su and self.project_id.filtered(lambda p: p.verify_state == 'verified'):
            raise UserError(self.env._('Bukti proyek yang sudah diverifikasi tidak dihapus.'))
