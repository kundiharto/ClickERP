from odoo import api, fields, models
from odoo.exceptions import UserError

KINDS = [('owner', 'Penanggung Jawab'), ('first_touch', 'Pencatat Pertama'), ('lead_source', 'Sumber Lead'), ('merged', 'Digabung Dari')]


class OwnershipHistory(models.Model):
    """Buku catatan yang hanya bertambah. Tidak ada peran yang dapat mengubah atau menghapus barisnya, termasuk admin."""
    _name = 'clickerp.ownership.history'
    _description = 'Riwayat Penanggung Jawab'
    _order = 'changed_at desc, id desc'
    _rec_name = 'summary'

    res_model = fields.Char('Model', required=True, readonly=True, index=True)
    res_id = fields.Many2oneReference('ID Dokumen', model_field='res_model', required=True, readonly=True, index=True)
    res_name = fields.Char('Dokumen', readonly=True)
    kind = fields.Selection(KINDS, 'Yang Berubah', required=True, readonly=True)
    summary = fields.Char('Perubahan', readonly=True, help='Nama saat perubahan terjadi. Tetap terbaca walau akun atau sumbernya dihapus kemudian.')
    previous_owner_id = fields.Many2one('res.users', 'PJ Sebelumnya', readonly=True, ondelete='set null')
    new_owner_id = fields.Many2one('res.users', 'PJ Baru', readonly=True, ondelete='set null', index='btree_not_null')
    previous_first_touch_user_id = fields.Many2one('res.users', 'Pencatat Pertama Sebelumnya', readonly=True, ondelete='set null')
    first_touch_user_id = fields.Many2one('res.users', 'Pencatat Pertama', readonly=True, ondelete='set null')
    previous_lead_source = fields.Char('Sumber Lead Sebelumnya', readonly=True)
    lead_source = fields.Char('Sumber Lead', readonly=True)
    changed_by_user_id = fields.Many2one('res.users', 'Diubah Oleh', readonly=True, ondelete='set null', index=True)
    is_system = fields.Boolean('Oleh Sistem', readonly=True, help='Perubahan dijalankan otomatis oleh sistem, bukan diketik langsung.')
    change_reason = fields.Char('Alasan', readonly=True)
    changed_at = fields.Datetime('Waktu', required=True, readonly=True, default=fields.Datetime.now, index=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True, index=True)

    def write(self, vals):
        raise UserError(self.env._('Riwayat penanggung jawab tidak dapat diubah.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Riwayat penanggung jawab tidak dapat dihapus.'))

    def action_open_document(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': self.res_model, 'res_id': self.res_id, 'views': [(False, 'form')]}
