import base64
import csv
import io
from datetime import timedelta

from odoo import fields, models, Command
from odoo.exceptions import UserError
from odoo.tools import BinaryBytes
from odoo.tools.misc import format_date


class HrPayslipRunWizard(models.TransientModel):
    _name = 'hr.payslip.run.wizard'
    _description = 'Buat Pay Run'

    date_start = fields.Date('Mulai', required=True, default=lambda s: fields.Date.today().replace(day=1))
    date_end = fields.Date('Akhir', required=True,
                           default=lambda s: (fields.Date.today().replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1))
    struct_id = fields.Many2one('hr.payroll.structure', string='Struktur Gaji', required=True,
                                default=lambda s: s.env['hr.payslip.run'].search([('struct_id', '!=', False), ('company_id', '=', s.env.company.id)], order='id desc', limit=1).struct_id)
    employee_type_ids = fields.Many2many('hr.employee.type', string='Tipe Karyawan',
                                         help='Kosong: semua tipe karyawan.')
    warning_text = fields.Text('Peringatan', compute='_compute_warning_text')

    def _compute_warning_text(self):
        for w in self:
            msgs = []
            if w.date_start and w.date_end:
                pending = self.env['hr.leave'].sudo().search_count([
                    ('state', 'in', ('confirm', 'validate1')), ('date_from', '<=', w.date_end), ('date_to', '>=', w.date_start)])
                if pending:
                    msgs.append(self.env._('Cuti yang perlu ditinjau: %s permintaan belum disetujui.', pending))
                total = self.env['hr.leave'].sudo().search_count([
                    ('state', '=', 'validate'), ('date_from', '<=', w.date_end), ('date_to', '>=', w.date_start)])
                if not total:
                    msgs.append(self.env._('Tidak ada cuti tercatat pada periode ini; mungkin belum diinput.'))
            w.warning_text = '\n'.join(msgs) or False

    def action_create(self):
        self.ensure_one()
        run = self.env['hr.payslip.run'].create({
            'name': '%s - %s' % (self.struct_id.name, format_date(self.env, self.date_end, date_format='MMMM yyyy')),
            'date_start': self.date_start, 'date_end': self.date_end, 'struct_id': self.struct_id.id,
            'employee_type_ids': [Command.set(self.employee_type_ids.ids)],
        })
        run.action_generate_slips()
        return run.action_open_slips()


class HrPayslipPayWizard(models.TransientModel):
    _name = 'hr.payslip.pay.wizard'
    _description = 'Bayar Slip Gaji'

    payslip_ids = fields.Many2many('hr.payslip', string='Slip Gaji')
    mode = fields.Selection([('manual', 'Manual'), ('csv', 'File Transfer Bank (CSV)')], string='Mode', default='manual', required=True)
    payment_date = fields.Date('Tanggal Pembayaran', required=True, default=fields.Date.context_today)
    include_unpaid = fields.Boolean('Sertakan yang Belum Memiliki Rekening', default=False,
                                    help='Bila tidak dicentang, karyawan tanpa rekening bank tidak masuk file transfer dan slipnya tetap Divalidasi.')
    file = fields.Binary('File', readonly=True)
    filename = fields.Char('Nama File')
    skipped_note = fields.Text('Belum Dibayar', readonly=True)

    def action_pay(self):
        self.ensure_one()
        slips = self.payslip_ids.filtered(lambda s: s.state == 'validated')
        if not slips:
            raise UserError(self.env._('Tidak ada slip gaji berstatus Divalidasi.'))
        if self.mode == 'csv':
            # Rekening bisa saja baru diisi sesudah slipnya dibuat.
            slips.filtered(lambda s: not s.bank_account_id)._compute_bank_account()
            # Yang tidak masuk berkas belum dibayar, jadi statusnya jangan ikut berubah.
            skipped = slips.browse() if self.include_unpaid else slips.filtered(lambda s: not s.bank_account_id)
            names = ', '.join(skipped.mapped('employee_id.name'))
            slips -= skipped
            if not slips:
                raise UserError(self.env._('Tidak ada yang bisa ditransfer. Isi dulu rekening bank karyawan ini: %s.', names))
            buf = io.StringIO()
            wr = csv.writer(buf)
            wr.writerow(['Karyawan', 'Bank', 'No. Rekening', 'Pemilik Rekening', 'Jumlah', 'Referensi'])
            for s in slips:
                acc = s.bank_account_id
                wr.writerow([s.employee_id.name, acc.bank_name or '', acc.account_number or '',
                             acc.holder_name or '', '%.2f' % s.net_wage, s.number or s.name])
            self.write({
                'file': BinaryBytes(buf.getvalue().encode(), 'transfer_gaji.csv'), 'filename': 'transfer_gaji.csv',
                'skipped_note': self.env._(
                    'Tidak masuk file ini dan belum dibayar karena rekening banknya kosong: %s. Isi rekeningnya, lalu klik Bayar lagi.',
                    names) if skipped else False,
            })
        slips.with_context(payment_date=self.payment_date).action_payslip_done()
        if self.mode == 'csv':
            return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id,
                    'view_mode': 'form', 'target': 'new', 'name': self.env._('File Transfer Bank')}
        return {'type': 'ir.actions.act_window_close'}


class HrPayslipCorrectionWizard(models.TransientModel):
    _name = 'hr.payslip.correction.wizard'
    _description = 'Koreksi Slip Gaji'

    payslip_ids = fields.Many2many('hr.payslip', string='Slip Gaji')
    scope = fields.Selection(
        [('this', 'Koreksi slip gaji ini saja'), ('all', 'Koreksi semua slip gaji terdampak')],
        default='this', required=True)

    def _correct(self, slips, revert_only):
        run_model = self.env['hr.payslip.run']
        for slip in slips:
            # pembalik = cerminan slip asli (nilai negatif), bukan hasil hitung ulang
            refund = slip.copy({'refund_of_id': slip.id, 'payslip_run_id': False, 'name': self.env._('Pembalikan: %s', slip.name)})
            refund.write({
                'worked_days_line_ids': [Command.create({
                    'work_entry_type_id': w.work_entry_type_id.id, 'number_of_days': -w.number_of_days,
                    'number_of_hours': -w.number_of_hours, 'amount': -w.amount}) for w in slip.worked_days_line_ids],
                'line_ids': [Command.create({
                    'salary_rule_id': l.salary_rule_id.id, 'name': l.name, 'code': l.code, 'category_id': l.category_id.id,
                    'sequence': l.sequence, 'quantity': l.quantity, 'rate': l.rate, 'amount': -l.amount,
                    'total': -l.total, 'partner_id': l.partner_id.id, 'manual': True}) for l in slip.line_ids],
                'version_id': slip.version_id.id,
            })
            label = self.env._('Koreksi (%s) %s', slip.date_to.strftime('%m/%y'), slip.struct_id.name)
            run = run_model.search([('name', '=', label), ('state', '=', 'draft')], limit=1) or run_model.create({
                'name': label, 'date_start': slip.date_from, 'date_end': slip.date_to, 'struct_id': slip.struct_id.id})
            refund.payslip_run_id = run
            refund.action_validate()
            if not revert_only:
                new = slip.copy({'payslip_run_id': run.id, 'refund_of_id': False, 'name': False})
                new.action_compute_sheet()
            slip.leave_modified = False
        return True

    def action_correct(self):
        slips = self.payslip_ids
        if self.scope == 'all':
            slips = self.env['hr.payslip'].search([('employee_id', 'in', slips.employee_id.ids), ('leave_modified', '=', True)])
        self._correct(slips, revert_only=False)
        return {'type': 'ir.actions.act_window_close'}

    def action_revert(self):
        self._correct(self.payslip_ids, revert_only=True)
        return {'type': 'ir.actions.act_window_close'}

    def action_keep(self):
        self.payslip_ids.write({'leave_modified': False})
        return {'type': 'ir.actions.act_window_close'}


class HrSalaryAttachmentWizard(models.TransientModel):
    _name = 'hr.salary.attachment.wizard'
    _description = 'Penyesuaian Slip Gaji Massal'

    employee_ids = fields.Many2many('hr.employee', string='Karyawan', required=True)
    salary_rule_id = fields.Many2one('hr.salary.rule', string='Aturan Gaji', required=True,
                                     domain="[('input_usage', 'in', ('employee', 'both'))]")
    amount = fields.Monetary('Jumlah per Karyawan', required=True, currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    date_start = fields.Date('Tanggal Mulai', required=True, default=fields.Date.context_today)
    is_recurring = fields.Boolean('Berulang')
    date_end = fields.Date('Sampai')
    description = fields.Char('Deskripsi Slip Gaji')

    def action_create(self):
        self.env['hr.salary.attachment'].create([{
            'employee_id': e.id, 'salary_rule_id': self.salary_rule_id.id, 'amount': self.amount,
            'date_start': self.date_start, 'is_recurring': self.is_recurring, 'date_end': self.date_end,
            'description': self.description} for e in self.employee_ids])
        return {'type': 'ir.actions.act_window_close'}
