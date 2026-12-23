"""Penilaian dan pendampingan. Menumpang Appraisal; tidak satu pun dari sini mengubah angka kinerja."""
from odoo import api, fields, models
from odoo.addons.clickerp_appraisals.models.appraisal import APPRAISER_FIELDS
from odoo.exceptions import AccessError, UserError

APPRAISER_FIELDS.add('kpi_snapshot_id')


class Appraisal(models.Model):
    _inherit = 'hr.appraisal'

    kpi_snapshot_id = fields.Many2one('clickerp.kpi.snapshot', 'Hasil Kinerja', copy=False, domain="[('employee_id', '=', employee_id), ('scope', '=', 'employee')]",
                                      help='Bahan penilaian, bukan satu-satunya dasar keputusan. Angkanya tidak berubah oleh penilaian ini.')
    kpi_summary = fields.Char('Ringkasan Kinerja', compute='_compute_kpi_summary')
    acknowledgement_ids = fields.One2many('clickerp.performance.acknowledgement', 'appraisal_id', 'Tanggapan Karyawan', readonly=True)
    coaching_note_ids = fields.One2many('clickerp.coaching.note', 'appraisal_id', 'Catatan Pendampingan')
    can_acknowledge = fields.Boolean(compute='_compute_can_acknowledge')

    @api.depends('kpi_snapshot_id')
    def _compute_kpi_summary(self):
        labels = {'speed': 'Kecepatan', 'throughput': 'Produktivitas', 'quality': 'Kualitas', 'composite': 'Gabungan'}
        for rec in self:
            snapshot = rec.kpi_snapshot_id.sudo()
            rec.kpi_summary = ' · '.join(f'{label} {snapshot[name]:.0f}' if snapshot[f'has_{name}'] else f'{label} tidak tersedia' for name, label in labels.items()) if snapshot else False

    @api.depends_context('uid')
    @api.depends('state', 'employee_id')
    def _compute_can_acknowledge(self):
        for rec in self:
            rec.can_acknowledge = rec.state != 'draft' and rec.sudo().employee_id.user_id == self.env.user

    def action_attach_kpi(self):
        for rec in self:
            snapshot = self.env['clickerp.kpi.snapshot']._latest([('employee_id', '=', rec.employee_id.id), ('scope', '=', 'employee')]).sorted(lambda s: (s.status == 'closed_locked', s.date_from), reverse=True)[:1]
            if not snapshot:
                raise UserError(self.env._('Belum ada hasil kinerja untuk karyawan ini.'))
            rec.kpi_snapshot_id = snapshot
        return True

    def action_acknowledge(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tanggapan Saya'), 'res_model': 'clickerp.performance.acknowledgement', 'view_mode': 'form', 'target': 'new',
                'context': {'default_appraisal_id': self.id}}


class PerformanceAcknowledgement(models.Model):
    _name = 'clickerp.performance.acknowledgement'
    _description = 'Tanggapan Karyawan'
    _order = 'id desc'
    _rec_name = 'response'

    appraisal_id = fields.Many2one('hr.appraisal', 'Penilaian', required=True, index=True, ondelete='restrict')
    employee_id = fields.Many2one('hr.employee', 'Karyawan', related='appraisal_id.employee_id', store=True, index=True)
    company_id = fields.Many2one(related='appraisal_id.company_id', store=True)
    response = fields.Selection([('agree', 'Sudah dibaca dan setuju'), ('disagree', 'Sudah dibaca, tidak setuju'), ('clarify', 'Perlu penjelasan')], 'Tanggapan', required=True, default='agree')
    comment = fields.Text('Catatan')
    acknowledged_at = fields.Datetime('Waktu', readonly=True, default=fields.Datetime.now)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create([{**vals, 'acknowledged_at': fields.Datetime.now()} for vals in vals_list])
        for rec in records:
            if rec.appraisal_id.sudo().employee_id.user_id != self.env.user:
                raise AccessError(self.env._('Tanggapan hanya diberikan oleh karyawan yang dinilai.'))
            if rec.appraisal_id.state == 'draft':
                raise UserError(self.env._('Penilaian ini belum dimulai.'))
            if rec.response != 'agree' and not (rec.comment or '').strip():
                raise UserError(self.env._('Tuliskan catatannya supaya bisa ditindaklanjuti.'))
            rec.appraisal_id.sudo().message_post(body=self.env._('Tanggapan karyawan: %s', dict(self._fields['response'].selection)[rec.response]))
        return records

    def write(self, vals):
        raise UserError(self.env._('Tanggapan tidak dapat diubah. Kirim tanggapan baru bila perlu.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Tanggapan tidak dapat dihapus.'))


class CoachingNote(models.Model):
    _name = 'clickerp.coaching.note'
    _description = 'Catatan Pendampingan'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'

    name = fields.Char('Topik', required=True, tracking=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, tracking=True)
    company_id = fields.Many2one(related='employee_id.company_id', store=True)
    author_id = fields.Many2one('res.users', 'Pendamping', readonly=True, default=lambda s: s.env.user)
    date = fields.Date('Tanggal', default=fields.Date.context_today)
    note = fields.Html('Catatan')
    shared = fields.Boolean('Bagikan ke Karyawan', tracking=True, help='Karyawan baru bisa membacanya setelah dibagikan.')
    followup_date = fields.Date('Tindak Lanjut', tracking=True)
    state = fields.Selection([('open', 'Berjalan'), ('done', 'Selesai')], 'Status', default='open', required=True, tracking=True)
    snapshot_id = fields.Many2one('clickerp.kpi.snapshot', 'Hasil Kinerja', domain="[('employee_id', '=', employee_id)]")
    appraisal_id = fields.Many2one('hr.appraisal', 'Penilaian', index='btree_not_null', domain="[('employee_id', '=', employee_id)]")
    goal_ids = fields.One2many('hr.appraisal.goal', 'coaching_note_id', 'Rencana Perbaikan')

    def action_done(self):
        self.write({'state': 'done'})
        return True

    def action_reopen(self):
        self.write({'state': 'open'})
        return True

    def action_plan(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Rencana Perbaikan'), 'res_model': 'hr.appraisal.goal', 'view_mode': 'form', 'target': 'current',
                'context': {'default_employee_id': self.employee_id.id, 'default_coaching_note_id': self.id, 'default_is_improvement': True, 'default_name': self.name, 'default_deadline': self.followup_date}}


class Goal(models.Model):
    _inherit = 'hr.appraisal.goal'

    is_improvement = fields.Boolean('Rencana Perbaikan', index=True)
    kpi_metric = fields.Selection([('speed', 'Kecepatan'), ('throughput', 'Produktivitas'), ('quality', 'Kualitas'), ('composite', 'Nilai Gabungan')], 'Ukuran yang Diperbaiki')
    kpi_target = fields.Float('Target Perbaikan')
    kpi_latest = fields.Char('Capaian Terakhir', compute='_compute_kpi_latest')
    followup_date = fields.Date('Tinjau Lagi Pada')
    coaching_note_id = fields.Many2one('clickerp.coaching.note', 'Catatan Pendampingan', index='btree_not_null', ondelete='set null')

    @api.depends('employee_id', 'kpi_metric')
    def _compute_kpi_latest(self):
        for rec in self:
            snapshot = self.env['clickerp.kpi.snapshot'].search([('employee_id', '=', rec.employee_id.id), ('scope', '=', 'employee')], order='date_from desc, revision desc', limit=1) if rec.kpi_metric and rec.employee_id else None
            value = snapshot._value(rec.kpi_metric) if snapshot else None
            rec.kpi_latest = f'{value:.0f} ({snapshot.period_id.name})' if value is not None else self.env._('Tidak tersedia') if rec.kpi_metric else False
