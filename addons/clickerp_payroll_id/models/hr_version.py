from odoo import api, fields, models

PTKP_STATUS = [
    ('TK/0', 'TK/0 — Tidak Kawin, 0 tanggungan'), ('TK/1', 'TK/1 — Tidak Kawin, 1 tanggungan'),
    ('TK/2', 'TK/2 — Tidak Kawin, 2 tanggungan'), ('TK/3', 'TK/3 — Tidak Kawin, 3 tanggungan'),
    ('K/0', 'K/0 — Kawin, 0 tanggungan'), ('K/1', 'K/1 — Kawin, 1 tanggungan'),
    ('K/2', 'K/2 — Kawin, 2 tanggungan'), ('K/3', 'K/3 — Kawin, 3 tanggungan'),
]


class HrVersion(models.Model):
    _inherit = 'hr.version'

    l10n_id_ptkp = fields.Selection(PTKP_STATUS, string='Status PTKP', default='TK/0', tracking=1,
                                    groups='hr.group_hr_manager')
    l10n_id_ter_category = fields.Selection(
        [('A', 'Kategori A'), ('B', 'Kategori B'), ('C', 'Kategori C')], string='Kategori TER',
        compute='_compute_ter_category', groups='hr.group_hr_manager')
    l10n_id_has_npwp = fields.Boolean('Punya NPWP', default=True, tracking=1, groups='hr.group_hr_manager',
                                      help='Tanpa NPWP, PPh 21 dikenai tambahan 20%.')
    l10n_id_npwp = fields.Char('NPWP / NIK', groups='hr.group_hr_manager')
    l10n_id_bpjs_kes = fields.Boolean('Peserta BPJS Kesehatan', default=True, tracking=1, groups='hr.group_hr_manager')
    l10n_id_bpjs_kes_no = fields.Char('No. BPJS Kesehatan', groups='hr.group_hr_manager')
    l10n_id_bpjs_tk = fields.Boolean('Peserta BPJS Ketenagakerjaan', default=True, tracking=1, groups='hr.group_hr_manager')
    l10n_id_bpjs_tk_no = fields.Char('No. BPJS Ketenagakerjaan', groups='hr.group_hr_manager')
    l10n_id_jp = fields.Boolean('Ikut Jaminan Pensiun (JP)', default=True, groups='hr.group_hr_manager')
    l10n_id_jkk_class = fields.Selection(
        [('1', 'Kelompok I'), ('2', 'Kelompok II'), ('3', 'Kelompok III'), ('4', 'Kelompok IV'), ('5', 'Kelompok V')],
        string='Kelompok Risiko JKK', default='1', groups='hr.group_hr_manager',
        help='Tingkat risiko lingkungan kerja untuk tarif JKK.')

    @api.depends('l10n_id_ptkp')
    def _compute_ter_category(self):
        mapping = {'TK/0': 'A', 'TK/1': 'A', 'K/0': 'A', 'TK/2': 'B', 'TK/3': 'B', 'K/1': 'B', 'K/2': 'B', 'K/3': 'C'}
        for v in self:
            v.l10n_id_ter_category = mapping.get(v.l10n_id_ptkp or 'TK/0', 'A')
