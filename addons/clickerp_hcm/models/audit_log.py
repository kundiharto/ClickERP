from odoo import api, fields, models
from odoo.exceptions import UserError

ACTIONS = [('view_pii', 'Membuka data pribadi'), ('update_pii', 'Mengubah data pribadi'), ('view_medical', 'Membuka dokumen medis'),
           ('request_bank_change', 'Mengajukan perubahan rekening'), ('approve_bank_change', 'Menyetujui perubahan rekening'),
           ('reject_bank_change', 'Menolak perubahan rekening'), ('export_hr', 'Mengekspor data karyawan'),
           ('waive_asset', 'Melepas kewajiban aset'), ('encryption', 'Mengatur sandi data pribadi')]


class HcmAuditLog(models.Model):
    _name = 'hcm.audit.log'
    _description = 'Jejak Akses Data Pribadi'
    _order = 'id desc'
    _log_access = False

    date = fields.Datetime('Waktu', required=True, readonly=True, default=fields.Datetime.now, index=True)
    user_id = fields.Many2one('res.users', 'Pengguna', required=True, readonly=True, ondelete='restrict', index=True)
    action = fields.Selection(ACTIONS, 'Kegiatan', required=True, readonly=True, index=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', readonly=True, ondelete='set null', index=True)
    employee_name = fields.Char('Nama Karyawan', readonly=True)
    field_label = fields.Char('Data', readonly=True)
    note = fields.Char('Keterangan', readonly=True, help='Tidak pernah memuat isi datanya.')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True)

    @api.depends('action', 'employee_name')
    def _compute_display_name(self):
        labels = dict(self._fields['action']._description_selection(self.env))
        for log in self:
            log.display_name = ' · '.join(filter(None, (labels.get(log.action), log.employee_name)))

    @api.model
    def _record(self, action, employee=None, label=False, note=False):
        employees = employee or [None]
        return self.sudo().create([{
            'action': action, 'user_id': self.env.uid, 'employee_id': person.id if person else False, 'employee_name': person.sudo().name if person else False,
            'field_label': label, 'note': note, 'company_id': (person.sudo().company_id if person else self.env.company).id or self.env.company.id} for person in employees])

    # Hanya bertambah, juga bagi kode server.
    def write(self, vals):
        raise UserError(self.env._('Jejak akses tidak bisa diubah.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Jejak akses tidak bisa dihapus.'))
