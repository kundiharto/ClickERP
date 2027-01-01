from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_approvals.models.adjust import term
from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_hcm.lib.text import plain

KINDS = [('load', 'Beban berlebih'), ('replace', 'Mengganti yang keluar'), ('growth', 'Perluasan usaha'), ('skill', 'Keahlian yang belum ada')]
PRIVATE = 3         # biaya rata-rata hanya ditampilkan bila berasal dari sedikitnya tiga orang


class HcmManpowerRequest(models.Model):
    _name = 'hcm.manpower.request'
    _description = 'Permintaan Tambahan Orang'
    _inherit = ['hcm.adjust', 'mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    _adjust_names = ('job_id', 'count', 'needed_on', 'budget')

    job_id = fields.Many2one('hr.job', 'Jabatan', required=True, tracking=True)
    department_id = fields.Many2one('hr.department', 'Departemen', required=True, tracking=True, default=lambda s: s.env.user.sudo().employee_id.department_id)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    count = fields.Integer('Jumlah Orang', default=1, required=True, tracking=True)
    kind = fields.Selection(KINDS, 'Karena', default='load', required=True, tracking=True)
    reason = fields.Text('Alasan', required=True)
    needed_on = fields.Date('Dibutuhkan Mulai')
    budget = fields.Monetary('Perkiraan Biaya Sebulan per Orang', help='Kosong berarti memakai rata-rata jabatan yang sama, bila orangnya cukup banyak.')
    user_id = fields.Many2one('res.users', 'Pengaju', default=lambda s: s.env.user, readonly=True, index=True)
    state = fields.Selection([('draft', 'Draf'), ('submitted', 'Menunggu'), ('approved', 'Disetujui'), ('rejected', 'Ditolak'), ('cancelled', 'Dibatalkan')], 'Status', default='draft', required=True, readonly=True, tracking=True, index=True)
    approver_ids = fields.Many2many('res.users', 'hcm_manpower_approver_rel', string='Penyetuju', readonly=True, copy=False)
    decided_by_id = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True, copy=False)
    reject_reason = fields.Char('Alasan Ditolak', copy=False, tracking=True)
    snapshot = fields.Json(readonly=True, copy=False)
    snapshot_text = fields.Text('Keadaan Saat Diajukan', compute='_compute_snapshot_text')
    can_decide = fields.Boolean(compute='_compute_can_decide')

    _count = models.Constraint('CHECK("count" BETWEEN 1 AND 100)', 'Jumlah orang antara 1 dan 100.')

    @api.depends('job_id', 'count')
    def _compute_display_name(self):
        for request in self:
            request.display_name = self.env._('%(count)s orang untuk %(job)s', count=request.count, job=request.job_id.name or '')

    @api.depends_context('uid')
    @api.depends('state', 'user_id')
    def _compute_can_decide(self):
        for request in self:
            request.can_decide = request.state == 'submitted' and request.user_id != self.env.user and self.env['hcm.policy']._can('approve_manpower', request.company_id)

    @api.depends('snapshot')
    def _compute_snapshot_text(self):
        for request in self:
            request.snapshot_text = '\n'.join(f'{label}: {value}' for label, value in request.snapshot or []) or False

    def _facts(self):
        """Keadaan pada hari pengajuan. Yang belum ada datanya disebut belum ada."""
        self.ensure_one()
        _, today, none = self.env._, fields.Date.context_today(self), self.env._('belum ada datanya')
        self = self.sudo()
        people = self.env['hr.employee'].search([('department_id', '=', self.department_id.id), ('company_id', '=', self.company_id.id)])
        same = people.filtered(lambda e: e.job_id == self.job_id)
        signals = self.env['hcm.workload.signal'].search([('employee_id', 'in', people.ids), ('is_latest', '=', True), ('overload_level', '!=', 'incomplete')])
        loads = self.env['clickerp.workload.snapshot'].search([('employee_id', 'in', people.ids), ('date', '>=', today - timedelta(days=27))])
        known = loads.filtered(lambda r: r.wpi_status == 'ok')
        last = loads.filtered(lambda r: r.date == max(loads.mapped('date'))) if loads else loads
        capacity, load = sum(last.mapped('capacity_seconds')), sum(last.mapped('load_seconds'))
        overtime = self.env['hr.overtime.request'].search([('employee_id', 'in', people.ids), ('state', '=', 'approved'), ('date', '>=', today - timedelta(days=27)), ('date', '<=', today)]) if 'hr.overtime.request' in self.env else None
        wages = [e.version_id.wage for e in self.env['hr.employee'].search([('job_id', '=', self.job_id.id), ('company_id', '=', self.company_id.id)]) if e.version_id.wage]
        cost = self.budget or (sum(wages) / len(wages) if len(wages) >= PRIVATE else 0)
        gap = max(load - capacity, 0) / (capacity / len(last)) if capacity and last else None
        return [
            (_('Karyawan di departemen'), _('%(all)s orang, %(same)s di jabatan ini', all=len(people), same=len(same))),
            (_('Rata-rata beban empat minggu'), _('%s%% dari kapasitas', f'{100 * sum(known.mapped("wpi")) / len(known):.0f}') if known else none),
            (_('Beban tinggi atau kritis minggu lalu'), _('%(high)s dari %(all)s orang', high=len(signals.filtered(lambda s: s.overload_level in ('high', 'critical'))), all=len(signals)) if signals else none),
            (_('Lembur empat minggu'), _('%s jam', plain(sum(overtime.mapped("hours")))) if overtime is not None else none),
            (_('Pekerjaan lewat target'), str(sum(last.mapped('overdue_count'))) if last else none),
            (_('Kekurangan kapasitas'), _('setara %s orang', plain(gap, 1)) if gap is not None else none),
            (_('Perkiraan biaya sebulan'), self.currency_id.format(cost * self.count) if cost else _('belum diisi'))]

    def write(self, vals):
        if not self.env.su:
            if {'state', 'snapshot', 'approver_ids', 'decided_by_id', 'user_id'} & set(vals):
                raise UserError(self.env._('Status permintaan berubah lewat tombolnya.'))
            locked = {'job_id', 'department_id', 'count', 'budget', 'needed_on', 'reason', 'kind', 'company_id'} & set(vals)
            if locked and self.filtered(lambda r: r.state != 'draft' and not (locked <= set(r._adjust_names) and r._adjust_open())):
                raise UserError(self.env._('Permintaan yang sudah diajukan tidak bisa diubah. Tarik dulu.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_draft(self):
        if self.filtered(lambda r: r.state not in ('draft', 'cancelled')):
            raise UserError(self.env._('Permintaan yang sudah diajukan tidak bisa dihapus.'))

    def action_submit(self):
        self.check_access('write')
        for request in self.filtered(lambda r: r.state == 'draft'):
            people = self.env['hcm.policy']._for(request.company_id)._holders('approve_manpower') - request.user_id
            if not people:
                raise guide_error(self.env, self.env._('Belum ada orang lain yang berhak menyetujui. Atur di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.'),
                                  'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'))
            request.sudo().write({'state': 'submitted', 'snapshot': request._facts(), 'approver_ids': [(6, 0, people.ids)]})
            request._adjust_freeze()
            for user in people:
                request.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=self.env._('Putuskan permintaan %s', request.display_name))
        return True

    def action_withdraw(self):
        for request in self.filtered(lambda r: r.state == 'submitted'):
            if request.user_id != self.env.user:
                raise UserError(self.env._('Hanya pengajunya yang bisa menarik.'))
            request.sudo().write({'state': 'draft', 'snapshot': False})
            request.sudo().activity_unlink(['mail.mail_activity_data_todo'])
        return True

    def _decide(self, state):
        for request in self:
            request.lock_for_update()
            request.invalidate_recordset(['state'])
            if not request.can_decide:
                raise UserError(self.env._('Permintaan ini tidak bisa Anda putuskan. Pengaju tidak memutuskan permintaannya sendiri.'))
            request.sudo().write({'state': state, 'decided_by_id': self.env.uid})
            request.sudo().activity_unlink(['mail.mail_activity_data_todo'])

    def action_approve(self):
        """Menambah target lowongan di jabatan yang sudah ada. Lowongannya tidak langsung diumumkan."""
        self._adjust_check(final=True)
        self._decide('approved')
        for request in self.sudo():
            request.job_id.no_of_recruitment += request.count
        for request in self:
            request._adjust_done()
        return True

    def _adjust_terms(self):
        _, env = self.env._, self.env
        return {'job': term(env, _('Jabatan'), self.job_id.id, text=self.job_id.sudo().name), 'count': term(env, _('Jumlah Orang'), self.count, 'number'),
                'needed_on': term(env, _('Dibutuhkan Mulai'), self.needed_on, 'date'),
                # biaya yang semula kosong baru diisi penyetuju, bukan dinaikkan
                'budget': term(env, _('Biaya Sebulan per Orang'), self.budget, 'amount' if self.budget else 'choice', currency=self.currency_id)}

    def _adjust_decider(self):
        return self.can_decide

    def _adjust_owner(self):
        return self.sudo().user_id.sudo(False)

    def action_reject(self):
        if any(not (r.reject_reason or '').strip() for r in self):
            raise UserError(self.env._('Tulis alasan penolakannya.'))
        self._decide('rejected')
        return True
