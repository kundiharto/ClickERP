from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error

from ..lib import vault as V
from .secret_char import SecretChar


class HcmBankChange(models.Model):
    _name = 'hcm.bank.change'
    _description = 'Pengajuan Ubah Rekening'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'hcm.secret.mixin']
    _order = 'id desc'

    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, ondelete='cascade', default=lambda s: s.env.user.employee_id)
    company_id = fields.Many2one('res.company', 'Perusahaan', related='employee_id.company_id', store=True, index=True)
    current_account = fields.Char('Rekening Sekarang', compute='_compute_current_account', compute_sudo=True)
    bank_name = fields.Char('Nama Bank', required=True, tracking=True)
    account_number = SecretChar('Nomor Rekening Baru', required=True, copy=False)
    holder_name = fields.Char('Atas Nama', required=True, compute='_compute_holder_name', store=True, readonly=False, precompute=True)
    reason = fields.Char('Alasan')
    proof = fields.Binary('Bukti Rekening', attachment=True, copy=False)
    proof_name = fields.Char()
    state = fields.Selection([('draft', 'Draf'), ('pending_verification', 'Menunggu Pemeriksaan'), ('approved', 'Disetujui'), ('rejected', 'Ditolak')],
                             'Status', default='draft', required=True, readonly=True, copy=False, tracking=True, index=True)
    requested_by_id = fields.Many2one('res.users', 'Diajukan Oleh', readonly=True, copy=False)
    decided_by_id = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True, copy=False)
    decided_date = fields.Datetime('Diputuskan', readonly=True, copy=False)
    refuse_reason = fields.Char('Alasan Ditolak', copy=False)
    can_decide = fields.Boolean(compute='_compute_can_decide')
    proof_required = fields.Boolean(compute='_compute_proof_required', compute_sudo=True)

    _one_pending = models.UniqueIndex("(employee_id) WHERE state = 'pending_verification'", 'Karyawan ini masih punya pengajuan rekening yang menunggu pemeriksaan.')

    @api.depends('employee_id')
    def _compute_display_name(self):
        for change in self:
            change.display_name = self.env._('Rekening %s', change.employee_id.name or '')

    @api.depends('employee_id')
    def _compute_current_account(self):
        for change in self:
            account = change.employee_id.primary_bank_account_id
            change.current_account = f"{account.bank_name or ''} {V.mask(account.account_number)}".strip() if account else self.env._('Belum ada')

    @api.depends('employee_id')
    def _compute_holder_name(self):
        for change in self:
            change.holder_name = change.holder_name or change.employee_id.name

    @api.depends('company_id')
    def _compute_proof_required(self):
        for change in self:
            change.proof_required = self.env['hcm.policy']._for(change.company_id).bank_proof

    @api.depends_context('uid')
    @api.depends('state', 'requested_by_id', 'employee_id')
    def _compute_can_decide(self):
        for change in self:
            change.can_decide = change.state == 'pending_verification' and not change._own() and self.env['hcm.policy']._can('approve_bank_change', change.company_id)

    def _own(self):
        """Pengaju dan pemilik rekening sama-sama tidak boleh memutuskan."""
        return self.env.user in (self.sudo().requested_by_id | self.sudo().employee_id.user_id | self.sudo().create_uid)

    def _hcm_may_reveal(self):
        return super()._hcm_may_reveal() or self.sudo().requested_by_id == self.env.user or self.env['hcm.policy']._can('approve_bank_change', self.company_id)

    def action_submit(self):
        for change in self.filtered(lambda c: c.state == 'draft'):
            person, policy = change.employee_id.sudo(), self.env['hcm.policy']._for(change.company_id)
            if person.user_id == self.env.user and not policy.bank_self:
                raise UserError(self.env._('Perubahan rekening diajukan lewat bagian SDM.'))
            digits = ''.join(c for c in change.sudo().account_number or '' if c.isdigit())
            if not 6 <= len(digits) <= 20:
                raise UserError(self.env._('Nomor rekening harus 6 sampai 20 angka.'))
            if policy.bank_proof and not change.proof:
                raise UserError(self.env._('Lampirkan foto buku tabungan atau tangkapan layar rekeningnya.'))
            change.sudo().write({'state': 'pending_verification', 'requested_by_id': self.env.uid})
            self.env['hcm.audit.log']._record('request_bank_change', person, note=self.env._('ke %s', change.bank_name))
            if not policy.bank_dual:
                change.sudo()._apply()
                continue
            holders = policy._holders('approve_bank_change') - (self.env.user | person.user_id)
            if not holders:
                raise guide_error(self.env, self.env._('Belum ada orang lain yang boleh menyetujui perubahan rekening. Tambahkan di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.'),
                                  'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'))
            for user in holders:
                change.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=self.env._('Periksa perubahan rekening %s', person.name), technical_usage='hcm_bank')
        return True

    def _check_may_decide(self):
        for change in self:
            if change._own():
                raise UserError(self.env._('Pengajuan rekening ini harus diperiksa orang lain: Anda pengaju atau pemilik rekeningnya.'))
            if not self.env['hcm.policy']._can('approve_bank_change', change.company_id):
                raise guide_error(self.env, self.env._('Yang boleh memutuskan perubahan rekening diatur di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.'),
                                  'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'), record=change, kind=AccessError)
            if change.state != 'pending_verification':
                raise UserError(self.env._('Pengajuan ini tidak sedang menunggu pemeriksaan.'))

    def action_approve(self):
        self._lock()
        self._check_may_decide()
        for change in self:
            change.sudo()._apply()
            self.env['hcm.audit.log']._record('approve_bank_change', change.employee_id.sudo(), note=self.env._('ke %s', change.bank_name))
            change._tell(self.env._('Rekening gaji Anda sudah diganti. Bila Anda tidak merasa mengajukannya, segera hubungi bagian SDM.'))
        return True

    def action_reject(self):
        self._lock()
        self._check_may_decide()
        for change in self:
            if not (change.refuse_reason or '').strip():
                raise UserError(self.env._('Tulis alasan ditolaknya supaya pengaju tahu apa yang harus dibetulkan.'))
            change.sudo().write({'state': 'rejected', 'decided_by_id': self.env.uid, 'decided_date': fields.Datetime.now()})
            change.sudo().activity_unlink(['mail.mail_activity_data_todo'])
            self.env['hcm.audit.log']._record('reject_bank_change', change.employee_id.sudo())
            change._tell(self.env._('Perubahan rekening Anda belum disetujui: %s', change.refuse_reason))
        return True

    def _lock(self):
        """Dua penyetuju yang menekan tombol bersamaan: yang kedua membaca status terbaru."""
        self.lock_for_update()
        self.invalidate_recordset(['state'])

    def _apply(self):
        self.ensure_one()
        person, Bank = self.employee_id, self.env['res.partner.bank'].with_context(hcm_bank_approved=True, active_test=False)
        if not person.work_contact_id:
            person._create_work_contacts()
        number = self.account_number
        account = Bank.search([('partner_id', '=', person.work_contact_id.id), ('account_number', '=', number)], limit=1)
        vals = {'bank_name': self.bank_name, 'holder_name': self.holder_name, 'allow_out_payment': True, 'active': True}
        if account:
            account.write(vals)
        else:
            account = Bank.create({'account_number': number, 'partner_id': person.work_contact_id.id, **vals})
        person.with_context(hcm_bank_approved=True).write({'bank_account_ids': [(6, 0, account.ids)]})
        self.write({'state': 'approved', 'decided_by_id': self.env.uid, 'decided_date': fields.Datetime.now()})
        self.activity_unlink(['mail.mail_activity_data_todo'])

    def _tell(self, text):
        users = self.sudo().employee_id.user_id | self.sudo().requested_by_id
        if users:
            self.sudo().message_notify(partner_ids=users.partner_id.ids, body=text, subject=self.display_name)

    def write(self, vals):
        if not self.env.su:
            if vals.keys() & {'state', 'requested_by_id', 'decided_by_id', 'decided_date'}:
                raise UserError(self.env._('Status pengajuan rekening diubah lewat tombolnya.'))
            if self.filtered(lambda c: c.state != 'draft') and vals.keys() & {'employee_id', 'bank_name', 'account_number', 'holder_name', 'proof'}:
                raise UserError(self.env._('Pengajuan yang sudah dikirim tidak bisa diubah. Minta ditolak dulu, lalu ajukan yang baru.'))
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:
                for name in ('state', 'requested_by_id', 'decided_by_id', 'decided_date'):
                    vals.pop(name, None)
        return super().create(vals_list)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft(self):
        if self.filtered(lambda c: c.state != 'draft'):
            raise UserError(self.env._('Pengajuan rekening yang sudah dikirim disimpan sebagai riwayat dan tidak bisa dihapus.'))


class ResPartnerBank(models.Model):
    _inherit = 'res.partner.bank'

    def _hcm_owner(self):
        """Karyawan yang gajinya masuk ke rekening ini."""
        return self.env['hr.employee'].sudo().with_context(active_test=False).search([('bank_account_ids', 'in', self.ids)]) if self.ids else self.env['hr.employee'].sudo()

    @api.depends('account_number', 'bank_name')
    def _compute_display_name(self):
        super()._compute_display_name()
        owned = set(self._hcm_owner().bank_account_ids.ids)
        for account in self.filtered(lambda a: a.id in owned):
            account.display_name = ' - '.join(filter(None, (V.mask(account.account_number), account.bank_name)))

    def write(self, vals):
        if (vals.keys() & {'account_number', 'sanitized_account_number', 'partner_id', 'bank_name', 'holder_name'} or vals.get('allow_out_payment')) \
                and not self.env.user._is_superuser() and not (self.env.su and self.env.context.get('hcm_bank_approved')):
            for person in self._hcm_owner():
                if self.env['hcm.policy']._for(person.company_id).bank_dual:
                    raise UserError(self.env._('Ini rekening gaji %s. Ubah lewat “Ajukan Ubah Rekening” di data karyawannya.', person.name))
        return super().write(vals)
