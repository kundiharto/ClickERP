from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_hcm.models.policy import CONFIGURABLE

# kemampuan → awalan kolom pemegang hak; diperiksa lewat hcm.policy._can() yang sama
CONFIGURABLE.update({'approve_payroll': 'pay', 'verify_rule': 'verify', 'approve_advance': 'advance'})


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    def _groups(*xmlids):
        return lambda self: [g.id for x in xmlids if (g := self.env.ref(x, raise_if_not_found=False))]

    PAYERS = ('clickerp_payroll.group_payroll_manager', 'account.group_account_manager')

    setup_step = fields.Selection(selection_add=[('leave',), ('payroll', 'Penggajian'), ('expense', 'Kasbon dan Pengeluaran'), ('offboarding',)],
                                  ondelete={'payroll': 'set default', 'expense': 'set default'})

    # Penggajian
    pay_control = fields.Boolean('Gaji Diperiksa Orang Lain Sebelum Dikunci', tracking=True,
                                 help='Bila menyala, pay run disiapkan satu orang, disetujui orang lain, lalu dikunci. Slip yang terkunci hanya bisa dikoreksi lewat slip berikutnya.')
    pay_group_ids = fields.Many2many('res.groups', 'hcm_policy_pay_group_rel', string='Peran yang Menyetujui Gaji', default=_groups(*PAYERS), tracking=True)
    pay_user_ids = fields.Many2many('res.users', 'hcm_policy_pay_user_rel', string='Orang Tertentu untuk Gaji', domain="[('share', '=', False)]", tracking=True)
    pay_lock = fields.Selection([('approve', 'Langsung terkunci saat disetujui'), ('separate', 'Dikunci orang ketiga setelah disetujui')], 'Penguncian', default='approve', required=True, tracking=True)
    verify_rule = fields.Selection([('block', 'Gaji tidak bisa dikunci'), ('warn', 'Ingatkan saja')], 'Tarif Belum Diperiksa', default='block', required=True, tracking=True,
                                   help='Tarif pajak, BPJS, dan parameter lain yang dipakai slip harus diperiksa dulu terhadap sumber resminya.')
    verify_group_ids = fields.Many2many('res.groups', 'hcm_policy_verify_group_rel', string='Peran yang Memeriksa Tarif', default=_groups(*PAYERS), tracking=True)
    verify_user_ids = fields.Many2many('res.users', 'hcm_policy_verify_user_rel', string='Orang Tertentu untuk Tarif', domain="[('share', '=', False)]", tracking=True)
    thp_change_percent = fields.Integer('Gaji Bersih Berubah Lebih dari (%)', default=20, required=True, tracking=True, help='Dibandingkan dengan slip terakhir. 0 berarti tidak diperiksa.')
    bank_change_days = fields.Integer('Rekening Baru Berganti Kurang dari (hari)', default=14, required=True, tracking=True, help='0 berarti tidak diperiksa.')

    # Kasbon dan pengeluaran
    advance_on = fields.Boolean('Karyawan Boleh Mengajukan Kasbon', default=True, tracking=True)
    advance_group_ids = fields.Many2many('res.groups', 'hcm_policy_advance_group_rel', string='Peran yang Menyetujui Kasbon', default=_groups(*PAYERS), tracking=True)
    advance_user_ids = fields.Many2many('res.users', 'hcm_policy_advance_user_rel', string='Orang Tertentu untuk Kasbon', domain="[('share', '=', False)]", tracking=True)
    advance_percent = fields.Integer('Batas Kasbon (% gaji pokok)', default=100, required=True, tracking=True, help='Jumlah kasbon baru ditambah sisa yang belum lunas. 0 berarti tanpa batas.')
    advance_months = fields.Integer('Cicilan Paling Lama (bulan)', default=6, required=True, tracking=True)
    advance_journal_id = fields.Many2one('account.journal', 'Kas/Bank untuk Kasbon', domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', company_id)]", check_company=True)
    advance_account_id = fields.Many2one('account.account', 'Akun Piutang Kasbon', domain="[('account_type', '=', 'asset_receivable')]", check_company=True,
                                         help='Kasbon dicatat sebagai piutang karyawan di akun ini, lalu berkurang lewat potongan gaji.')
    expense_dual = fields.Boolean('Pengeluaran Sendiri Disetujui Orang Lain', default=True, tracking=True)
    expense_receipt_from = fields.Monetary('Wajib Berbukti Mulai', tracking=True, currency_field='company_currency_id', help='0 berarti bukti tidak diwajibkan.')
    expense_over = fields.Selection([('block', 'Tidak bisa disetujui'), ('warn', 'Ingatkan penyetuju')], 'Melebihi Batas Jabatan', default='warn', required=True, tracking=True,
                                    help='Batas per jabatan diisi di jenis pengeluarannya.')
    company_currency_id = fields.Many2one(related='company_id.currency_id')
    expense_twin = fields.Selection([('block', 'Tidak bisa disetujui'), ('warn', 'Ingatkan penyetuju')], 'Pengeluaran yang Diklaim Dua Kali', default='warn', required=True, tracking=True)

    _pay_numbers = models.Constraint('CHECK(thp_change_percent >= 0 AND bank_change_days >= 0 AND advance_percent >= 0 AND advance_months BETWEEN 1 AND 60)',
                                     'Periksa angka penggajian: tidak boleh negatif, dan cicilan antara 1 dan 60 bulan.')

    @api.constrains('pay_control', 'pay_group_ids', 'pay_user_ids')
    def _check_pay_approver(self):
        for policy in self:
            if policy.pay_control and not (policy.pay_group_ids or policy.pay_user_ids):
                raise ValidationError(self.env._('Pilih siapa yang menyetujui gaji, atau matikan pemeriksaannya.'))

    def _step_keys(self):
        keys = super()._step_keys()
        at = keys.index('offboarding')
        return [*keys[:at], 'payroll', 'expense', *keys[at:]]

    def _summary_lines(self):
        _ = self.env._
        label = lambda name: dict(self._fields[name]._description_selection(self.env))[self[name]]
        control = _('disetujui oleh %(who)s, %(lock)s', who=self._people('pay'), lock=label('pay_lock').lower()) if self.pay_control else _('langsung divalidasi petugas penggajian')
        return super()._summary_lines() + [
            (_('Pemeriksaan gaji'), control), (_('Tarif belum diperiksa'), label('verify_rule')),
            (_('Kasbon'), _('paling banyak %(percent)s%% gaji, dicicil sampai %(months)s bulan', percent=self.advance_percent or '∞', months=self.advance_months) if self.advance_on else _('tidak dibuka')),
            (_('Pengeluaran sendiri'), _('disetujui orang lain') if self.expense_dual else _('boleh disetujui sendiri')), (_('Pengeluaran melebihi batas'), label('expense_over')),
            (_('Pengeluaran yang diklaim dua kali'), label('expense_twin'))]

    def write(self, vals):
        res = super().write(vals)
        if 'advance_account_id' in vals:
            self._sync_advance_account()
        return res

    def _sync_advance_account(self):
        """Potongan kasbon di jurnal gaji mengurangi piutang yang sama dengan yang dibuat saat uangnya keluar.
        Struktur yang gajinya tidak dijurnal dibiarkan: satu akun saja sudah membuat slipnya meminta jurnal gaji."""
        rules = self.env['hr.salary.rule'].sudo().search([('code', '=', 'CICILAN_KASBON')])
        for policy in self.filtered('advance_account_id'):
            for rule in rules.with_company(policy.company_id):
                others = rule.struct_id.rule_ids - rule
                if any(r.account_debit_id or r.account_credit_id for r in others) and rule.account_debit_id != policy.advance_account_id:
                    rule.account_debit_id = policy.advance_account_id

    def action_expense_types(self):
        return self.env['ir.actions.act_window']._for_xml_id('hr_expense.hr_expense_product')
