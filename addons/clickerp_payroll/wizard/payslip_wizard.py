import base64
import csv
import io
from datetime import timedelta

from odoo import api, fields, models, Command
from odoo.exceptions import UserError
from odoo.tools import BinaryBytes
from odoo.tools.misc import format_date, formatLang


def _plain_text(value):
    """Teks yang tampak seperti rumus tidak dijalankan program lembar kerja. Hanya untuk teks; jumlah uang tidak disentuh."""
    value = str(value or '')
    return "'" + value if value.lstrip()[:1] in ('=', '+', '-', '@') or value[:1] in ('\t', '\r') else value


class HrPayslipRunWizard(models.TransientModel):
    _name = 'hr.payslip.run.wizard'
    _description = 'Buat Pay Run'

    date_start = fields.Date('Mulai', required=True, default=lambda s: fields.Date.today().replace(day=1))
    date_end = fields.Date('Akhir', required=True,
                           default=lambda s: (fields.Date.today().replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1))
    struct_id = fields.Many2one('hr.payroll.structure', string='Struktur Gaji', required=True,
                                default=lambda s: s._default_struct())
    employee_type_ids = fields.Many2many('hr.employee.type', string='Tipe Karyawan',
                                         help='Kosong: semua tipe karyawan.')
    warning_text = fields.Text('Peringatan', compute='_compute_warning_text')
    existing_run_ids = fields.Many2many('hr.payslip.run', compute='_compute_existing', string='Pay Run yang Sudah Ada')
    existing_note = fields.Text(compute='_compute_existing')
    missing_count = fields.Integer(compute='_compute_existing')
    extra_slips = fields.Boolean('Tetap Buat Slip Tambahan', help='Semua karyawan dibuatkan slip lagi, juga yang sudah punya slip pada periode ini.')
    extra_reason = fields.Char('Alasan')

    def _default_struct(self):
        """Struktur yang terakhir dipakai. Pay run lama bisa saja tidak mencatatnya, jadi slipnya juga dilihat."""
        mine = [('struct_id', '!=', False), ('company_id', '=', self.env.company.id)]
        return self.env['hr.payslip.run'].search(mine, order='id desc', limit=1).struct_id or self.env['hr.payslip'].search(
            [*mine, ('struct_id.use_worked_day_lines', '=', True)], order='id desc', limit=1).struct_id

    def _run_vals(self):
        return {'company_id': self.env.company.id, 'date_start': self.date_start, 'date_end': self.date_end, 'struct_id': self.struct_id.id, 'employee_type_ids': [Command.set(self.employee_type_ids.ids)]}

    @api.depends('date_start', 'date_end', 'struct_id', 'employee_type_ids')
    def _compute_existing(self):
        """Pay run lain yang sudah membuat gaji periode ini, dan berapa orang yang masih belum punya slip."""
        for wizard in self:
            wizard.existing_run_ids, wizard.existing_note, wizard.missing_count = False, False, 0
            if not (wizard.date_start and wizard.date_end and wizard.struct_id) or wizard.date_start > wizard.date_end:
                continue
            missing, covering = self.env['hr.payslip.run'].new(wizard._run_vals())._sort_employees()
            wizard.missing_count = len(missing)
            if not covering:
                continue
            wizard.existing_run_ids = covering.payslip_run_id
            names = ', '.join(f'“{run.name}”' for run in covering.payslip_run_id) or self.env._('slip di luar pay run')
            note = self.env._('Gaji periode ini sudah dibuat di %(names)s untuk %(count)s karyawan.', names=names, count=len(covering.employee_id))
            wizard.existing_note = note + ' ' + (self.env._('Yang dibuatkan slip sekarang hanya %s karyawan yang belum punya.', len(missing)) if missing else self.env._('Semua karyawan sudah punya slip.'))

    @api.depends('date_start', 'date_end')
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
        reason = (self.extra_reason or '').strip() if self.extra_slips and self.existing_note else ''
        if self.extra_slips and self.existing_note and not reason:
            raise UserError(self.env._('Tulis dulu alasan membuat slip tambahan.'))
        if self.existing_note and not self.missing_count and not reason:
            raise UserError(self.env._('Semua karyawan sudah punya slip untuk periode ini. Buka pay run yang sudah ada.'))
        run = self.env['hr.payslip.run'].create({
            **self._run_vals(), 'name': '%s - %s' % (self.struct_id.name, format_date(self.env, self.date_end, date_format='MMMM yyyy')), 'extra_reason': reason or False})
        run.action_generate_slips()
        return run.action_open_slips()

    def action_open_existing(self):
        self.ensure_one()
        runs = self.existing_run_ids
        action = {'type': 'ir.actions.act_window', 'name': self.env._('Pay Run'), 'res_model': 'hr.payslip.run'}
        if len(runs) == 1:
            return {**action, 'name': runs.name, 'res_id': runs.id, 'view_mode': 'form'}
        return {**action, 'view_mode': 'list,form', 'domain': [('id', 'in', runs.ids)]}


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
    settlement_note = fields.Text('Hasil Koreksi', compute='_compute_settlement_note')

    @api.depends('payslip_ids')
    def _compute_settlement_note(self):
        """Yang akan ditransfer untuk karyawan yang gajinya dikoreksi, supaya terlihat sebelum dibayar."""
        for wizard in self:
            notes = []
            for lead, slips, net, held in wizard.payslip_ids._origin._payment_groups():   # jendelanya belum tersimpan
                if not slips.refund_of_id:
                    continue
                name, amount = lead.employee_id.name, formatLang(self.env, abs(net), currency_obj=lead.currency_id)
                if held:
                    notes.append(self.env._('%s: slip asalnya belum divalidasi, jadi koreksinya belum bisa dibayar.', name))
                elif net > 0:
                    notes.append(self.env._('%(who)s: yang ditransfer %(amount)s, sudah dihitung dengan koreksinya.', who=name, amount=amount))
                elif net < 0:
                    notes.append(self.env._('%(who)s: kelebihan bayar %(amount)s, jadi tidak ada yang ditransfer. Pilih Manual bila uangnya sudah '
                                            'kembali, atau bayar bersama slip gaji berikutnya supaya terpotong.', who=name, amount=amount))
                else:
                    notes.append(self.env._('%s: tidak ada yang perlu ditransfer.', name))
            wizard.settlement_note = '\n'.join(notes) or False

    def action_pay(self):
        self.ensure_one()
        slips = self.payslip_ids.filtered(lambda s: s.state == 'validated')
        if not slips:
            raise UserError(self.env._('Tidak ada slip gaji berstatus Divalidasi.'))
        groups = slips._payment_groups()
        held = [group for group in groups if group[3]]
        if held and (self.mode == 'manual' or len(held) == len(groups)):
            raise UserError(self.env._('Validasi dulu slip asal karyawan ini, karena koreksinya belum membalik apa pun: %s.', self._names(held)))
        if self.mode == 'csv':
            groups = self._write_file([group for group in groups if not group[3]], held)
        for lead, members, _net, _held in groups:
            members.with_context(payment_date=self.payment_date).action_payslip_done()
            (members - lead).paid_with_id = lead
        if self.file:
            return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id,
                    'view_mode': 'form', 'target': 'new', 'name': self.env._('File Transfer Bank')}
        return {'type': 'ir.actions.act_window_close'}

    def _names(self, groups):
        return ', '.join(lead.employee_id.name for lead, *_rest in groups)

    def _write_file(self, groups, held):
        """Isi berkas transfer, lalu kembalikan kelompok yang boleh ditandai Dibayar. Yang tidak masuk berkas belum dibayar,
        jadi statusnya jangan ikut berubah."""
        # Rekening bisa saja baru diisi sesudah slipnya dibuat.
        self.env['hr.payslip'].union(*(lead for lead, *_rest in groups)).filtered(lambda s: not s.bank_account_id)._compute_bank_account()
        over = [group for group in groups if group[2] < 0]
        settled = [group for group in groups if not group[2] and group[1].refund_of_id]   # slip asal dan pembaliknya saling menutup
        payable = [group for group in groups if group not in over and group not in settled]
        no_bank = [] if self.include_unpaid else [group for group in payable if not group[0].bank_account_id]
        payable = [group for group in payable if group not in no_bank]
        notes = []
        if no_bank:
            notes.append(self.env._('Tidak masuk file ini dan belum dibayar karena rekening banknya kosong: %s. Isi rekeningnya, lalu klik Bayar lagi.',
                                    self._names(no_bank)))
        if over:
            notes.append(self.env._(
                'Tidak masuk file ini karena sudah kelebihan bayar: %s. Bila uangnya sudah kembali, klik Bayar lagi dengan mode Manual. '
                'Bila dipotong dari gaji berikutnya, centang slip koreksi dan slip gaji berikutnya di daftar Slip Gaji, lalu pilih Bayar di menu Tindakan.',
                ', '.join(f'{lead.employee_id.name} ({formatLang(self.env, -net, currency_obj=lead.currency_id)})' for lead, _slips, net, _held in over)))
        if held:
            notes.append(self.env._('Tidak masuk file ini karena slip asalnya belum divalidasi: %s.', self._names(held)))
        if not payable:
            if notes:
                raise UserError(self.env._('Tidak ada yang bisa ditransfer.') + '\n' + '\n'.join(notes))
            return settled
        buf = io.StringIO()
        wr = csv.writer(buf)
        wr.writerow(['Karyawan', 'Bank', 'No. Rekening', 'Pemilik Rekening', 'Jumlah', 'Referensi'])
        for lead, _slips, net, _held in payable:
            acc = lead.bank_account_id
            wr.writerow([*map(_plain_text, [lead.employee_id.name, acc.bank_name, acc.account_number, acc.holder_name]), '%.2f' % net, _plain_text(lead.number or lead.name)])
        self.write({
            'file': BinaryBytes(buf.getvalue().encode(), 'transfer_gaji.csv'), 'filename': 'transfer_gaji.csv',
            'skipped_note': '\n'.join(notes) or False})
        return payable + settled


class HrPayslipCorrectionWizard(models.TransientModel):
    _name = 'hr.payslip.correction.wizard'
    _description = 'Koreksi Slip Gaji'

    payslip_ids = fields.Many2many('hr.payslip', string='Slip Gaji')
    scope = fields.Selection(
        [('this', 'Slip gaji ini saja'), ('all', 'Semua slip karyawan ini yang ditandai')], string='Berlaku untuk',
        default='this', required=True)
    change_note = fields.Text('Yang Berubah', compute='_compute_change')
    flagged_count = fields.Integer(compute='_compute_change')
    currency_id = fields.Many2one(related='payslip_ids.currency_id')
    net_now = fields.Monetary('Gaji Bersih di Slip Ini', readonly=True)
    net_new = fields.Monetary('Setelah Diperbarui', readonly=True)
    net_gap = fields.Monetary('Selisih', readonly=True)
    preview_error = fields.Char(readonly=True)
    keep_reason = fields.Char('Alasan Dibiarkan', help='Wajib diisi bila slipnya dibiarkan apa adanya. Tersimpan di riwayat slip.')

    @api.depends('payslip_ids')
    def _compute_change(self):
        for wizard in self:
            slips = wizard.payslip_ids._origin
            wizard.change_note = '\n'.join(filter(None, slips.mapped('change_note'))) or False
            wizard.flagged_count = len(wizard._flagged(slips))

    @api.model
    def default_get(self, fields):
        """Selisih bersihnya dihitung saat jendela dibuka, sebelum ada isian yang bisa hilang karena hitungannya dibatalkan lagi."""
        values = super().default_get(fields)
        slip = self.env['hr.payslip'].browse(self.env.context.get('default_payslip_ids') or [])
        if 'net_new' in fields and len(slip) == 1 and slip.state in ('validated', 'paid'):
            now = slip.net_wage
            try:
                new = slip._preview_replacement()
                values.update(net_now=now, net_new=new, net_gap=new - now)
            except UserError as error:
                values['preview_error'] = str(error)
        return values

    def _flagged(self, slips):
        return self.env['hr.payslip'].search([('employee_id', 'in', slips.employee_id.ids), ('leave_modified', '=', True)])

    def _correct(self, slips, revert_only):
        run_model = self.env['hr.payslip.run']
        for slip in slips:
            if slip.state == 'paid':   # sebelum pembaliknya ada, supaya bonus dan potongannya masuk lagi ke slip pengganti
                slip._counted_attachments()._give_back(slip)
            # pembalik = cerminan slip asli (nilai negatif), bukan hasil hitung ulang
            refund = slip._as_engine().copy({'refund_of_id': slip.id, 'payslip_run_id': False, 'name': self.env._('Pembalikan: %s', slip.name)}).with_env(self.env)
            refund._as_engine().write({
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
                prefix = self.env._('Koreksi: %s', '')
                new = slip._as_engine().copy({'payslip_run_id': run.id, 'refund_of_id': False, 'name': prefix + (slip.name or '').removeprefix(prefix)}).with_env(self.env)
                new.action_compute_sheet()
            slip.write({'leave_modified': False, 'change_causes': False})
        return True

    def action_correct(self):
        slips = self.payslip_ids
        if self.scope == 'all':
            slips = self._flagged(slips)
        self._correct(slips, revert_only=False)
        return {'type': 'ir.actions.act_window_close'}

    def action_revert(self):
        self._correct(self.payslip_ids, revert_only=True)
        return {'type': 'ir.actions.act_window_close'}

    def action_keep(self):
        reason = (self.keep_reason or '').strip()
        if not reason:
            raise UserError(self.env._('Tulis dulu alasan slip ini dibiarkan. Alasannya tersimpan di riwayat slip.'))
        slips = self._flagged(self.payslip_ids) if self.scope == 'all' else self.payslip_ids
        for slip in slips:
            slip._message_log(body=self.env._('Dibiarkan tanpa koreksi: %s', reason))
        slips.write({'leave_modified': False, 'change_causes': False})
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
