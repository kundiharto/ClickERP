"""Siklus pemeriksaan gaji: disiapkan satu orang, disetujui orang lain, lalu dikunci. Status slip bawaan (Draf, Divalidasi, Dibayar) tetap dipakai apa adanya;
pemeriksaan ini berdiri di depannya dan hanya berlaku bila dinyalakan di Kebijakan SDM."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error

REVIEW = [('draft', 'Belum Dihitung'), ('simulated', 'Simulasi'), ('under_review', 'Diperiksa'), ('approved', 'Disetujui'), ('closed_locked', 'Terkunci'), ('paid', 'Dibayar')]
STAMPS = {'prepared_by_id', 'prepared_at', 'pay_approved_by_id', 'pay_approved_at', 'locked_by_id', 'locked_at', 'reviewer_ids'}
FROZEN = {'employee_id', 'company_id', 'date_from', 'date_to', 'struct_id', 'version_id', 'payslip_run_id', 'line_ids', 'worked_days_line_ids', 'input_line_ids', 'basis_note', 'refund_of_id', 'bank_account_id'}


class HrPayslip(models.Model):
    _inherit = 'hr.payslip'

    pay_controlled = fields.Boolean('Diperiksa Dua Orang', compute='_compute_pay_controlled')
    review_state = fields.Selection(REVIEW, 'Pemeriksaan', compute='_compute_review_state', store=True)
    prepared_by_id = fields.Many2one('res.users', 'Disiapkan Oleh', readonly=True, copy=False)
    prepared_at = fields.Datetime('Disiapkan Pada', readonly=True, copy=False)
    pay_approved_by_id = fields.Many2one('res.users', 'Gaji Disetujui Oleh', readonly=True, copy=False)
    pay_approved_at = fields.Datetime('Gaji Disetujui Pada', readonly=True, copy=False)
    locked_by_id = fields.Many2one('res.users', 'Dikunci Oleh', readonly=True, copy=False)
    locked_at = fields.Datetime('Dikunci Pada', readonly=True, copy=False)
    reviewer_ids = fields.Many2many('res.users', 'hr_payslip_reviewer_rel', string='Pemeriksa', readonly=True, copy=False)
    finding_ids = fields.One2many('hcm.payroll.finding', 'payslip_id', 'Kejanggalan', readonly=True)
    blocker_count = fields.Integer('Penghalang', compute='_compute_finding_counts')
    question_count = fields.Integer('Perlu Penjelasan', compute='_compute_finding_counts')
    snapshot_ids = fields.One2many('hcm.payroll.snapshot', 'payslip_id', 'Potret', readonly=True)

    @api.depends('company_id', 'locked_by_id')
    def _compute_pay_controlled(self):
        policies = {company: self.env['hcm.policy']._for(company).pay_control for company in self.company_id}
        for slip in self:
            slip.pay_controlled = bool(slip.locked_by_id or policies.get(slip.company_id))

    @api.depends('state', 'line_ids', 'prepared_by_id', 'pay_approved_by_id', 'locked_by_id')
    def _compute_review_state(self):
        for slip in self:
            slip.review_state = ('paid' if slip.state == 'paid' else 'closed_locked' if slip.locked_by_id or slip.state == 'validated' else 'approved' if slip.pay_approved_by_id
                                 else 'under_review' if slip.prepared_by_id else 'simulated' if slip.line_ids else 'draft')

    @api.depends('finding_ids.state', 'finding_ids.severity')
    def _compute_finding_counts(self):
        for slip in self:
            open_rows = slip.finding_ids.filtered(lambda f: f.state == 'open')
            slip.blocker_count = len(open_rows.filtered(lambda f: f.severity == 'block'))
            slip.question_count = len(open_rows) - slip.blocker_count

    # ------------------------------------------------------------------ penjagaan
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:
                for name in STAMPS & set(vals):
                    vals.pop(name)
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and STAMPS & set(vals):
            raise UserError(self.env._('Tanda pemeriksaan gaji hanya berubah lewat tombolnya.'))
        if FROZEN & set(vals):
            self._check_not_frozen()
        if not self.env.su and vals.get('state') in ('validated', 'paid'):
            loose = self.filtered(lambda s: s.pay_controlled and not s.locked_by_id)
            if loose:
                raise UserError(self.env._('Gaji harus disetujui dan dikunci dulu lewat pemeriksaan: %s.', ', '.join(loose.mapped('employee_id.name'))))
        return super().write(vals)

    def _check_not_frozen(self):
        """Yang sudah dikunci tidak berubah lagi, juga oleh administrator. Yang sedang diperiksa ditarik dulu."""
        slips = self.sudo()
        if locked := slips.filtered('locked_by_id'):
            raise UserError(self.env._('Slip %s sudah dikunci. Selisihnya diurus lewat Perbarui Slip Gaji, yang membuat slip koreksi.', ', '.join(locked.mapped('employee_id.name')[:5])))
        if slips.filtered(lambda s: s.prepared_by_id and s.state == 'draft'):
            raise UserError(self.env._('Slip ini sedang diperiksa. Tarik dulu dengan tombol Tarik untuk Diperbaiki.'))

    def action_compute_sheet(self):
        self.filtered(lambda s: s.state == 'draft')._check_not_frozen()
        return super().action_compute_sheet()

    def _is_exact_mirror(self):
        """Pembalik yang benar-benar cermin slip terkunci: tidak ada angka baru yang perlu diperiksa orang."""
        self.ensure_one()
        origin = self.sudo().refund_of_id
        if not origin.locked_by_id or origin.employee_id != self.employee_id or self.search_count([('refund_of_id', '=', origin.id), ('id', '!=', self.id), ('state', '!=', 'cancel')], limit=1):
            return False
        total = lambda slip, sign: sorted((line.code, round(sign * line.total, 2)) for line in slip.sudo().line_ids)
        return total(self, -1) == total(origin, 1)

    def action_validate(self):
        mirrors = self.filtered(lambda s: s.state == 'draft' and s.pay_controlled and not s.locked_by_id and s.refund_of_id and s._is_exact_mirror())
        if mirrors:
            mirrors.check_access('write')
            mirrors._lock()
            return (self - mirrors).action_validate() if self - mirrors else True
        waiting = self.filtered(lambda s: s.state == 'draft' and s.pay_controlled and not s.locked_by_id)
        if waiting:
            raise UserError(self.env._('Di perusahaan ini gaji diperiksa orang lain dulu. Pilih Kirim untuk Diperiksa.'))
        return super().action_validate()

    def action_payslip_draft(self):
        self._refuse_reopen()
        return super().action_payslip_draft()

    def action_payslip_cancel(self):
        self._refuse_reopen()
        return super().action_payslip_cancel()

    def _refuse_reopen(self):
        if self.sudo().filtered('locked_by_id'):
            raise UserError(self.env._('Slip yang sudah dikunci tidak bisa dibuka lagi. Pakai Perbarui Slip Gaji untuk membuat slip koreksinya.'))

    # ------------------------------------------------------------------ pemeriksaan
    def _in_review(self, *states):
        return self.filtered(lambda s: s.state == 'draft' and s.review_state in states)

    def action_send_review(self):
        """Hitung bila belum, cari kejanggalan, lalu serahkan ke penyetuju. Penghalang ditunjukkan sekaligus, tidak satu per satu."""
        self.check_access('write')
        slips = self._in_review('draft', 'simulated')
        if not slips:
            raise UserError(self.env._('Tidak ada slip draf yang bisa dikirim.'))
        if off := slips.filtered(lambda s: not s.pay_controlled):
            raise guide_error(self.env, self.env._('Pemeriksaan gaji belum dinyalakan untuk %s. Nyalakan di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.', off[0].company_id.name),
                              'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'))
        slips.filtered(lambda s: not s.line_ids).action_compute_sheet()
        slips.action_find()
        if slips._blockers():       # bukan galat: galat membatalkan catatan temuannya, padahal itulah yang perlu dibuka
            return {**slips.action_open_findings(), 'name': self.env._('Selesaikan Dulu Sebelum Dikirim'), 'context': {'search_default_open': 1, 'search_default_block': 1, 'search_default_g_evidence': len(slips) > 1}}
        for company, group in slips.grouped('company_id').items():
            policy = self.env['hcm.policy']._for(company)
            people = policy._holders('approve_payroll') - self.env.user
            if not people:
                raise guide_error(self.env, self.env._('Belum ada orang lain yang berhak menyetujui gaji di %s. Atur di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.', company.name),
                                  'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'))
            group.sudo().write({'prepared_by_id': self.env.uid, 'prepared_at': fields.Datetime.now(), 'pay_approved_by_id': False, 'pay_approved_at': False, 'reviewer_ids': [(6, 0, people.ids)]})
            # Pay run hanya terbuka bagi yang diminta memeriksanya, bukan bagi semua karyawan.
            reviewers = self.env.ref('clickerp_hcm_payroll.group_payroll_reviewer').sudo()
            if new := people - reviewers.user_ids:
                reviewers.user_ids = [(4, user.id) for user in new]
            for target in group.payslip_run_id or group:
                for user in people:
                    target.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=self.env._('Periksa %s', target.display_name))
        return True

    def _blockers(self):
        return self.finding_ids.filtered(lambda f: f.state == 'open' and f.severity == 'block')

    def _refuse_blocked(self):
        if stuck := self._blockers():
            rows = [(rows[0].employee_id.name if len(rows) == 1 else self.env._('%s orang', len(rows)), text) for text, rows in stuck.grouped('evidence').items()]
            lines = '\n'.join(f'• {who}: {text}' for who, text in rows[:10])
            more = self.env._('\n… dan %s masalah lainnya.', len(rows) - 10) if len(rows) > 10 else ''
            raise UserError(self.env._('Selesaikan dulu yang menghalangi:\n%s', lines) + more)

    def action_withdraw(self):
        slips = self._in_review('under_review', 'approved')
        if slips and not (self.env.user.has_group('clickerp_payroll.group_payroll_user') or self.env.user in slips.sudo().reviewer_ids):
            raise AccessError(self.env._('Hanya petugas penggajian atau pemeriksanya yang bisa menarik.'))
        slips.sudo().write({'prepared_by_id': False, 'prepared_at': False, 'pay_approved_by_id': False, 'pay_approved_at': False, 'reviewer_ids': [(5,)]})
        slips._close_review_activities()
        return True

    def _check_may_review(self, others):
        """`others`: kolom orang yang tidak boleh sama dengan pemutusnya."""
        for slip in self.sudo():
            if not self.env['hcm.policy']._can('approve_payroll', slip.company_id):
                raise UserError(self.env._('Kebijakan SDM belum memberi Anda hak menyetujui gaji.'))
            if self.env.user in (slip[name] for name in others):
                raise UserError(self.env._('Gaji harus disetujui dan dikunci orang yang berbeda dari penyiapnya. Minta rekan yang berhak.'))

    def action_approve_pay(self):
        slips = self._in_review('under_review')
        if not slips:
            raise UserError(self.env._('Tidak ada slip yang sedang menunggu persetujuan.'))
        slips._check_may_review(['prepared_by_id'])
        slips.sudo().action_find()
        slips._refuse_blocked()
        slips.sudo().write({'pay_approved_by_id': self.env.uid, 'pay_approved_at': fields.Datetime.now()})
        slips._close_review_activities()
        slips.filtered(lambda s: self.env['hcm.policy']._for(s.company_id).pay_lock == 'approve')._lock()
        return True

    def action_lock_pay(self):
        slips = self._in_review('approved')
        if not slips:
            raise UserError(self.env._('Tidak ada slip yang sudah disetujui dan menunggu dikunci.'))
        slips._check_may_review(['prepared_by_id', 'pay_approved_by_id'])
        slips.sudo().action_find()
        slips._refuse_blocked()
        slips._lock()
        return True

    def _lock(self):
        """Validasi bawaan (nomor slip dan jurnal), lalu potret datanya."""
        slips = self.sudo()
        slips.write({'locked_by_id': self.env.uid, 'locked_at': fields.Datetime.now()})
        slips.action_validate()
        self.env['hcm.payroll.snapshot']._take(slips)

    def _close_review_activities(self):
        for record in (self.payslip_run_id, self.filtered(lambda s: not s.payslip_run_id)):
            record.sudo().activity_unlink(['mail.mail_activity_data_todo'])

    # ------------------------------------------------------------------ kejanggalan
    def action_find(self):
        self.env['hcm.payroll.finding']._sync(self)
        return True

    def action_open_findings(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kejanggalan Gaji'), 'res_model': 'hcm.payroll.finding', 'view_mode': 'list,form',
                'domain': [('payslip_id', 'in', self.ids)], 'context': {'search_default_open': 1}}

    # ------------------------------------------------------------------ jejak
    def action_print_payslip(self):
        self.env['hcm.audit.log']._record('print_payslip', self.employee_id, note=', '.join(self.mapped('display_name'))[:200])
        return super().action_print_payslip()


class PayslipPart(models.AbstractModel):
    """Isi slip ikut terkunci bersama slipnya."""
    _name = 'hcm.payslip.part'
    _description = 'Bagian Slip Gaji'

    def _hcm_slip(self):
        return self['slip_id' if 'slip_id' in self._fields else 'payslip_id']

    @api.model_create_multi
    def create(self, vals_list):
        parts = super().create(vals_list)
        parts._hcm_slip()._check_not_frozen()
        return parts

    def write(self, vals):
        self._hcm_slip()._check_not_frozen()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _hcm_keep_locked(self):
        self._hcm_slip()._check_not_frozen()


class HrPayslipLine(models.Model):
    _name = 'hr.payslip.line'
    _inherit = ['hr.payslip.line', 'hcm.payslip.part']


class HrPayslipWorkedDays(models.Model):
    _name = 'hr.payslip.worked.days'
    _inherit = ['hr.payslip.worked.days', 'hcm.payslip.part']


class HrPayslipInput(models.Model):
    _name = 'hr.payslip.input'
    _inherit = ['hr.payslip.input', 'hcm.payslip.part']


class HrPayslipPayWizard(models.TransientModel):
    _inherit = 'hr.payslip.pay.wizard'

    def _write_file(self, groups, held):
        paid = super()._write_file(groups, held)
        if self.file:
            people = self.env['hr.employee'].union(*(lead.employee_id for lead, *_rest in paid))
            self.env['hcm.audit.log']._record('export_bank', people, note=self.env._('Berkas transfer gaji, tanggal bayar %s', self.payment_date))
        return paid


class HcmAuditLog(models.Model):
    _inherit = 'hcm.audit.log'

    action = fields.Selection(selection_add=[('verify_rule', 'Memeriksa tarif'), ('print_payslip', 'Mencetak slip gaji'), ('export_bank', 'Mengekspor berkas transfer'), ('export_payroll', 'Mengekspor data gaji')],
                              ondelete=dict.fromkeys(['verify_rule', 'print_payslip', 'export_bank', 'export_payroll'], 'cascade'))
