from odoo import fields, models


class ClickerpMergeLog(models.Model):
    """Jejak penggabungan. Data lama disimpan sebagai teks dan nomor, bukan tautan, supaya jejaknya tetap utuh."""
    _name = 'clickerp.merge.log'
    _description = 'Jejak Penggabungan Produk & Kategori'
    _order = 'id desc'
    _rec_name = 'loser_name'

    kind = fields.Selection([('product', 'Produk'), ('category', 'Kategori')], 'Jenis', required=True, readonly=True)
    winner_name = fields.Char('Yang Dipertahankan', readonly=True)
    winner_ref = fields.Integer('ID yang Dipertahankan', readonly=True, index=True)
    loser_name = fields.Char('Yang Diarsipkan', readonly=True)
    loser_ref = fields.Integer('ID yang Diarsipkan', readonly=True, index=True)
    user_id = fields.Many2one('res.users', 'Digabung Oleh', readonly=True, default=lambda self: self.env.user)
    date = fields.Datetime('Waktu', readonly=True, default=fields.Datetime.now)
    moved = fields.Text('Yang Dipindahkan', readonly=True)
    kept = fields.Text('Tetap di Data Lama', readonly=True)
    stock = fields.Text('Pemindahan Stok', readonly=True)
    stock_value = fields.Text('Nilai Persediaan', readonly=True, groups='clickerp_pi_core.group_pi_cost')
    effects = fields.Text('Yang Ikut Berubah', readonly=True)
    filled = fields.Text('Isian yang Dilengkapi', readonly=True)

    def action_open_winner(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'product.template' if self.kind == 'product' else 'product.category',
                'res_id': self.winner_ref, 'view_mode': 'form'}
