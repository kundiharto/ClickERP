from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_hcm.models.policy import CONFIGURABLE

CONFIGURABLE['approve_manpower'] = 'manpower'
CONFIGURABLE['calibrate_review'] = 'calibrate'
LOAD = [('wpi', 40, 'Beban terhadap Kapasitas'), ('overtime', 20, 'Lembur'), ('overdue', 15, 'Pekerjaan Lewat Target'), ('share', 10, 'Porsi di Timnya'), ('leave', 5, 'Cuti yang Menumpuk'),
        ('late', 5, 'Terlambat Berulang'), ('skill', 5, 'Keahlian yang Hanya Ia Kuasai')]


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    def _groups(*xmlids):
        return lambda self: [g.id for x in xmlids if (g := self.env.ref(x, raise_if_not_found=False))]

    setup_step = fields.Selection(selection_add=[('growth', 'Kinerja dan Beban'), ('offboarding',)], ondelete={'growth': 'set default'})

    # Penilaian
    calibrate_group_ids = fields.Many2many('res.groups', 'hcm_policy_calibrate_group_rel', string='Peran yang Menyesuaikan Nilai', default=_groups('hr.group_hr_manager'), tracking=True,
                                           help='Kalibrasi menyamakan ukuran antarpenilai. Nilai asalnya tetap tersimpan, dan alasannya wajib ditulis.')
    calibrate_user_ids = fields.Many2many('res.users', 'hcm_policy_calibrate_user_rel', string='Orang Tertentu untuk Kalibrasi', domain="[('share', '=', False)]", tracking=True)

    # Permintaan tenaga
    manpower_group_ids = fields.Many2many('res.groups', 'hcm_policy_manpower_group_rel', string='Peran yang Menyetujui Tambahan Orang', default=_groups('hr.group_hr_manager'), tracking=True)
    manpower_user_ids = fields.Many2many('res.users', 'hcm_policy_manpower_user_rel', string='Orang Tertentu untuk Tambahan Orang', domain="[('share', '=', False)]", tracking=True)

    # Beban kerja
    load_on = fields.Boolean('Hitung Beban Kerja Tiap Minggu', default=True, tracking=True, help='Petunjuk pekerjaan dari catatan yang sudah ada, bukan penilaian kesehatan.')
    load_wpi = fields.Integer('Bobot Beban terhadap Kapasitas', default=40, tracking=True)
    load_overtime = fields.Integer('Bobot Lembur', default=20, tracking=True)
    load_overdue = fields.Integer('Bobot Pekerjaan Lewat Target', default=15, tracking=True)
    load_share = fields.Integer('Bobot Porsi di Timnya', default=10, tracking=True)
    load_leave = fields.Integer('Bobot Cuti yang Menumpuk', default=5, tracking=True)
    load_late = fields.Integer('Bobot Terlambat Berulang', default=5, tracking=True)
    load_skill = fields.Integer('Bobot Keahlian yang Hanya Ia Kuasai', default=5, tracking=True)
    load_watch = fields.Integer('Perlu Diperhatikan Mulai', default=40, tracking=True)
    load_high = fields.Integer('Tinggi Mulai', default=60, tracking=True)
    load_critical = fields.Integer('Kritis Mulai', default=80, tracking=True)
    load_overtime_full = fields.Integer('Lembur Penuh pada (% jam kerja)', default=25, tracking=True, help='Lembur sebanyak ini atau lebih dihitung 100 pada bagian lembur.')

    # Keahlian
    skill_ready = fields.Integer('Dianggap Menguasai Mulai (%)', default=60, tracking=True, help='Bandingkan dengan persen pada tingkat keahlian. Bawaannya Menengah ke atas.')
    certificate_days = fields.Integer('Ingatkan Sertifikat Habis (hari)', default=60, tracking=True)

    _growth_numbers = models.Constraint(
        'CHECK(load_wpi >= 0 AND load_overtime >= 0 AND load_overdue >= 0 AND load_share >= 0 AND load_leave >= 0 AND load_late >= 0 AND load_skill >= 0 '
        'AND load_watch > 0 AND load_high > load_watch AND load_critical > load_high AND load_critical <= 100 AND load_overtime_full > 0 AND skill_ready BETWEEN 1 AND 100 AND certificate_days >= 0)',
        'Periksa angkanya: bobot tidak boleh negatif, dan batas Perlu Diperhatikan < Tinggi < Kritis, paling banyak 100.')

    @api.constrains(*(f'load_{code}' for code, _w, _l in LOAD))
    def _check_load_weights(self):
        for policy in self:
            total = sum(policy[f'load_{code}'] for code, _w, _l in LOAD)
            if total != 100:
                raise ValidationError(self.env._('Bobot beban kerja harus berjumlah 100. Sekarang %s.', total))

    @api.constrains('calibrate_group_ids', 'calibrate_user_ids', 'manpower_group_ids', 'manpower_user_ids')
    def _check_growth_holders(self):
        for policy in self:
            for prefix, what in (('calibrate', self.env._('menyesuaikan nilai')), ('manpower', self.env._('menyetujui tambahan orang'))):
                if not (policy[f'{prefix}_group_ids'] or policy[f'{prefix}_user_ids']):
                    raise ValidationError(self.env._('Pilih siapa yang %s.', what))

    def _step_keys(self):
        keys = super()._step_keys()
        at = keys.index('offboarding')
        return [*keys[:at], 'growth', *keys[at:]]

    def _summary_lines(self):
        _ = self.env._
        return super()._summary_lines() + [(_('Kalibrasi nilai'), _('oleh %s', self._people('calibrate'))), (_('Tambahan orang'), _('disetujui oleh %s', self._people('manpower'))),
                                           (_('Beban kerja'), _('dihitung tiap minggu') if self.load_on else _('tidak dihitung'))]

    @api.model
    def _name_learning_menu(self):
        """Nama menu bawaan ditulis per bahasa: terjemahan bawaannya masih "Learning". Yang sudah diganti pengguna dibiarkan."""
        menu = self.env.ref('hr_skills.hr_skill_learning_menu', raise_if_not_found=False)
        for code, _name in self.env['res.lang'].get_installed() if menu else []:
            named = menu.with_context(lang=code)
            if named.name == 'Learning':
                named.name = 'Keahlian dan Pelatihan'
