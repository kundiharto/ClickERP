from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_hcm.models.policy import CONFIGURABLE

CONFIGURABLE['read_pulse_comment'] = 'pulse'


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    def _groups(*xmlids):
        return lambda self: [g.id for x in xmlids if (g := self.env.ref(x, raise_if_not_found=False))]

    pulse_min = fields.Integer('Penjawab Paling Sedikit', default=5, tracking=True, help='Hasil kelompok yang lebih kecil dari ini disembunyikan. Tidak bisa di bawah 5.')
    pulse_group_ids = fields.Many2many('res.groups', 'hcm_policy_pulse_group_rel', string='Peran yang Membaca Komentar Survei', default=_groups('hr.group_hr_manager'), tracking=True)
    pulse_user_ids = fields.Many2many('res.users', 'hcm_policy_pulse_user_rel', string='Orang Tertentu untuk Komentar Survei', domain="[('share', '=', False)]", tracking=True)
    pulse_comment_days = fields.Integer('Simpan Komentar Survei (hari)', default=90, tracking=True, help='Dihitung sejak surveinya ditutup. Sesudahnya komentar dihapus, angkanya tetap ada.')
    brief_on = fields.Boolean('Siapkan Lima Hal Tiap Minggu', default=True, tracking=True)

    _pulse_numbers = models.Constraint('CHECK(pulse_min >= 5 AND pulse_comment_days BETWEEN 1 AND 730)', 'Penjawab paling sedikit 5 orang, dan komentar disimpan 1 sampai 730 hari.')

    @api.constrains('pulse_group_ids', 'pulse_user_ids')
    def _check_pulse_readers(self):
        for policy in self:
            if not (policy.pulse_group_ids or policy.pulse_user_ids):
                raise ValidationError(self.env._('Pilih siapa yang membaca komentar survei.'))

    def _summary_lines(self):
        _ = self.env._
        return super()._summary_lines() + [(_('Survei karyawan'), _('tampil mulai %(min)s penjawab, komentar dibaca %(who)s selama %(days)s hari', min=self.pulse_min, who=self._people('pulse'), days=self.pulse_comment_days))]
