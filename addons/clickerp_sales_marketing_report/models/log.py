"""Buku catatan tindakan penting: ekspor, penguncian, revisi, target, dan pengaturan. Hanya bertambah."""
from odoo import api, fields, models
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal
from odoo.exceptions import AccessError

ACTIONS = [('export', 'Ekspor'), ('lock', 'Kunci Periode'), ('revise', 'Revisi Laporan'), ('target', 'Ubah Target'), ('policy', 'Ubah Pengaturan'), ('sign', 'Minta Tanda Tangan')]


class SalesReportLog(models.Model):
    _name = 'clickerp.sales.report.log'
    _description = 'Catatan Laporan Penjualan'
    _order = 'id desc'
    _rec_name = 'detail'

    action = fields.Selection(ACTIONS, 'Tindakan', required=True, readonly=True, index=True)
    detail = fields.Char('Rincian', required=True, readonly=True)
    user_id = fields.Many2one('res.users', 'Oleh', required=True, readonly=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True, ondelete='cascade')

    @api.model
    def _note(self, action, detail, company=None):
        return internal(self.sudo()).create({'action': action, 'detail': detail, 'user_id': self.env.uid, 'company_id': (company or self.env.company).id})

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Catatan ini ditulis otomatis oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('Catatan ini tidak dapat diubah.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise AccessError(self.env._('Catatan ini tidak dapat dihapus.'))
