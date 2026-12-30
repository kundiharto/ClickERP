"""Adopsi mixin lintas modul (gelombang 2/3 audit integrasi).

Modul ini sengaja menjadi satu-satunya tempat yang "mengenal" banyak modul sekaligus, sehingga modul inti
(Persetujuan, Sign, Planning, ...) tetap tidak saling bergantung."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error


# --------------------------------------------------------------------------- persetujuan transaksi
class PurchaseOrder(models.Model):
    _name = 'purchase.order'
    _inherit = ['purchase.order', 'clickerp.approval.window']

    def _approval_applicable(self):
        return self.state in ('draft', 'sent', 'to approve')

    def _approval_date(self):
        return fields.Date.context_today(self, self.date_order) if self.date_order else super()._approval_date()

    def _approval_items(self):
        return {str(line.product_id.id): line.product_id.display_name for line in self.order_line if line.product_id}

    def button_confirm(self):
        self._approval_check()
        return super().button_confirm()


class BatchPayment(models.Model):
    _name = 'account.batch.payment'
    _inherit = ['account.batch.payment', 'clickerp.approval.mixin']

    def _approval_applicable(self):
        return self.state != 'reconciled'

    def _approval_date(self):
        return self.date or super()._approval_date()

    def _approval_parts(self, gate):
        # `amount` menjumlahkan pembayaran apa adanya, jadi mata uangnya dibaca per pembayaran
        if gate.amount_field == 'amount':
            return [(payment.amount, payment.currency_id) for payment in self.payment_ids]
        return super()._approval_parts(gate)

    def _approval_items(self):
        # Penerima beserta rekeningnya: mengganti rekening tujuan sesudah disetujui sama berbahayanya dengan menaikkan nilainya.
        # Pembayarannya ikut dikenali, supaya satu persetujuan tidak dipakai lagi untuk pembayaran lain ke penerima yang sama.
        return {f'{payment.id}:{payment.partner_id.id}:{payment.partner_bank_id.id or 0}:{payment.partner_bank_id.sanitized_account_number or ""}': ' '.join(filter(None, [
            payment.partner_id.display_name, payment.partner_bank_id.account_number])) for payment in self.payment_ids}

    def action_request_approval(self):
        # Rekening yang akan dibayar harus sudah terlihat penyetuju, jadi dilengkapi sebelum diajukan dan bukan saat divalidasi.
        for batch in self.filtered(lambda b: b.state == 'draft' and b.batch_type == 'outbound'):
            batch._fill_bank_accounts()
            if batch.export_format:
                batch._check_bank_accounts()
        return super().action_request_approval()

    def validate_batch(self):
        # Tanpa format file pun batchnya menjadi Dikirim, jadi tidak cukup dijaga saat filenya dibuat.
        self.filtered(lambda b: b.batch_type == 'outbound' and b.state == 'draft')._approval_check()
        return super().validate_batch()

    def action_generate_file(self):
        self._approval_check()
        return super().action_generate_file()


class PayslipRun(models.Model):
    _name = 'hr.payslip.run'
    _inherit = ['hr.payslip.run', 'clickerp.approval.mixin']

    def _approval_applicable(self):
        return self.state == 'draft'

    def _approval_content(self):
        # Gerbangnya tanpa nominal, jadi total gaji bersih dan karyawannya dicatat di sini.
        return {**super()._approval_content(), 'totals': {str(self.company_id.currency_id.id): self.total_net},
                'items': {str(slip.employee_id.id): slip.employee_id.name for slip in self.slip_ids}}

    def action_validate(self):
        self._approval_check()
        return super().action_validate()


class VatPeriod(models.Model):
    _name = 'clickerp.tax.vat.period'
    _inherit = ['clickerp.tax.vat.period', 'clickerp.approval.mixin']
    # action_close memanggil _approval_check() bila mixin tersedia (gerbang `gate_vat_period`, nonaktif bawaan)

    def _approval_applicable(self):
        return self.state != 'closed'


class Eco(models.Model):
    _name = 'clickerp.eco'
    _inherit = ['clickerp.eco', 'clickerp.approval.mixin']

    def _approval_applicable(self):
        return self.state not in ('done', 'cancel')

    def _approval_items(self):
        return {f'{line.product_id.id}:{line.product_qty}': line.product_id.display_name for line in self.new_bom_id.bom_line_ids}

    def action_apply(self):
        self._approval_check()
        return super().action_apply()


# --------------------------------------------------------------------------- tanda tangan dari rekaman
class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'clickerp.sign.mixin']

    def _clickerp_on_signed(self, request):
        """Setelah ditandatangani: konfirmasi pesanan otomatis bila diaktifkan (Pengaturan Sign)."""
        if self.env['ir.config_parameter'].sudo().get_bool('clickerp_sign.confirm_order_on_signed') \
                and self.state in ('draft', 'sent'):
            self.action_confirm()


class HrEmployee(models.Model):
    _name = 'hr.employee'
    _inherit = ['hr.employee', 'clickerp.sign.mixin']

    def _clickerp_sign_partner(self):
        self.ensure_one()
        return self.sudo().work_contact_id

    @api.model
    def _clickerp_sign_folder(self):
        """Kontrak kerja memuat gaji: hasilnya masuk folder SDM dan hanya terbaca petugasnya."""
        return self.env.ref('clickerp_documents.folder_hr', raise_if_not_found=False) or self.env['clickerp.documents.folder']


class ResPartner(models.Model):
    _name = 'res.partner'
    _inherit = ['res.partner', 'clickerp.sign.mixin']
    _clickerp_sign_follow = False

    def _clickerp_sign_partner(self):
        self.ensure_one()
        return self


class ProjectTask(models.Model):
    _name = 'project.task'
    _inherit = ['project.task', 'clickerp.sign.mixin']


# --------------------------------------------------------------------------- cuti → shift Planning
class HrLeave(models.Model):
    _inherit = 'hr.leave'

    def write(self, vals):
        res = super().write(vals)
        if vals.get('state') == 'validate':
            self._clickerp_handle_planning_conflicts()
        return res

    def _clickerp_handle_planning_conflicts(self):
        """Cuti disetujui: shift Planning yang bertabrakan menjadi shift terbuka (bila diaktifkan) dan dicatat."""
        opens = self.env['ir.config_parameter'].sudo().get_bool('clickerp_planning.leave_opens_shifts', True)
        Slot = self.env['clickerp.planning.slot'].sudo()
        for leave in self.filtered(lambda l: l.state == 'validate'):
            resource = leave.employee_id.resource_id
            if not resource:
                continue
            slots = Slot.search([('resource_id', '=', resource.id), ('start_datetime', '<', leave.date_to), ('end_datetime', '>', leave.date_from)])
            for slot in slots:
                if opens:
                    slot.with_context(planning_known=True).write({'resource_id': False, 'request_to_switch': False})
                    slot.message_post(body=self.env._('Dibuka kembali karena cuti %s disetujui.', leave.employee_id.name))
                else:
                    slot.message_post(body=self.env._('Bertabrakan dengan cuti %s yang disetujui.', leave.employee_id.name))


# --------------------------------------------------------------------------- Janji Temu ↔ Planning
class AppointmentType(models.Model):
    _inherit = 'clickerp.appointment.type'

    planning_mode = fields.Selection([
        ('none', 'Abaikan Planning'), ('in_shift', 'Hanya saat tuan rumah sedang shift'),
        ('out_of_shift', 'Hanya saat tuan rumah tidak sedang shift')], 'Jadwal Planning', default='none', required=True,
        help='Gabungkan ketersediaan janji temu dengan shift Planning tuan rumah (pengguna).')

    def _is_available(self, assignee, start, stop, guests=1):
        ok = super()._is_available(assignee, start, stop, guests)
        if not ok or self.book_on != 'user' or self.planning_mode == 'none':
            return ok
        employee = self.env['hr.employee'].sudo().search([('user_id', '=', assignee.id)], limit=1)
        if not employee.resource_id:
            return self.planning_mode == 'out_of_shift'
        Slot = self.env['clickerp.planning.slot'].sudo()
        covering = Slot.search_count([('resource_id', '=', employee.resource_id.id), ('state', '=', 'published'),
                                      ('start_datetime', '<=', start), ('end_datetime', '>=', stop)])
        overlapping = Slot.search_count([('resource_id', '=', employee.resource_id.id), ('state', '=', 'published'),
                                         ('start_datetime', '<', stop), ('end_datetime', '>', start)])
        return bool(covering) if self.planning_mode == 'in_shift' else not overlapping


# --------------------------------------------------------------------------- Payroll → batch pembayaran
class HrPayslip(models.Model):
    _inherit = 'hr.payslip'

    payment_id = fields.Many2one('account.payment', 'Pembayaran Gaji', copy=False, readonly=True)

    def _payment_reference(self):
        return self.payment_id.id or super()._payment_reference()


class PayslipRunPayment(models.Model):
    _inherit = 'hr.payslip.run'

    payment_batch_id = fields.Many2one('account.batch.payment', 'Batch Pembayaran Gaji', copy=False, readonly=True)

    def _salary_payment_journal(self):
        self.ensure_one()
        param = self.env['ir.config_parameter'].sudo().get_int('clickerp_payroll.payment_journal_id', 0)
        journal = self.env['account.journal'].sudo().browse(param).exists() if param else self.env['account.journal']
        return journal or self.env['account.journal'].sudo().search(
            [('type', '=', 'bank'), ('company_id', '=', self.company_id.id if 'company_id' in self._fields else self.env.company.id)], limit=1)

    def _post_salary_payment(self, payment):
        payment.action_post()

    def action_create_payment_batch(self):
        """Buat pembayaran keluar per slip yang divalidasi lalu kumpulkan dalam satu batch pembayaran (file bank)."""
        self.ensure_one()
        if not self.env.user.has_group('clickerp_payroll.group_payroll_manager'):
            raise UserError(self.env._('Hanya Administrator Payroll yang dapat membuat batch pembayaran gaji.'))
        if self.payment_batch_id:
            raise UserError(self.env._('Batch pembayaran sudah dibuat: %s.', self.payment_batch_id.display_name))
        # Karyawan yang gajinya dikoreksi dibayar selisihnya saja, sama seperti di File Transfer Bank.
        groups = self.slip_ids.filtered(lambda s: s.state == 'validated' and not s.payment_id)._payment_groups()
        left_out = [lead.employee_id.name for lead, _slips, net, held in groups if held or net < 0]
        groups = [group for group in groups if group[2] > 0 and not group[3]]
        if not groups:
            raise UserError(self.env._('Tidak ada slip gaji berstatus Divalidasi dengan gaji bersih positif.') + (
                ' ' + self.env._('Tidak ada yang perlu ditransfer untuk: %s.', ', '.join(left_out)) if left_out else ''))
        missing = self.env['hr.payslip'].union(*(lead for lead, *_rest in groups)).filtered(lambda s: not s.employee_id.sudo().work_contact_id)
        if missing:
            raise UserError(self.env._('Karyawan tanpa kontak kerja: %s.', ', '.join(missing.employee_id.mapped('name'))))
        journal = self._salary_payment_journal()
        if not journal:
            raise guide_error(self.env, self.env._('Belum ada jurnal bank untuk membayar gaji. Tambahkan di Keuangan & Akuntansi ▸ Konfigurasi ▸ Jurnal.'),
                              'account.action_account_journal_form', self.env._('Buka Jurnal'), {'default_type': 'bank'}, operation='create')
        method = journal.outbound_payment_method_line_ids[:1]
        if not method:
            raise guide_error(self.env, self.env._('Jurnal "%s" belum punya metode pembayaran keluar. Isi di jurnalnya, tab Pembayaran Keluar.', journal.name),
                              'account.action_account_journal_form', self.env._('Buka Jurnalnya'), res_id=journal.id)
        Payment = self.env['account.payment'].sudo()
        payments = Payment
        for slip, members, net, _held in groups:
            payment = Payment.create({
                'payment_type': 'outbound', 'partner_type': 'supplier', 'partner_id': slip.employee_id.sudo().work_contact_id.id,
                'amount': net, 'journal_id': journal.id, 'payment_method_line_id': method.id,
                'memo': self.env._('Gaji %(who)s %(p)s', who=slip.employee_id.name, p=slip.date_to), 'date': fields.Date.context_today(self)})
            self._post_salary_payment(payment)
            members.sudo().payment_id = payment
            payments |= payment
        batch = self.env['account.batch.payment'].sudo().create({
            'batch_type': 'outbound', 'journal_id': journal.id, 'payment_method_line_id': method.id, 'payment_ids': [(6, 0, payments.ids)]})
        self.sudo().payment_batch_id = batch
        self.message_post(body=self.env._('Batch pembayaran gaji %(b)s dibuat untuk %(n)s slip.', b=batch.display_name, n=len(groups)) + (
            ' ' + self.env._('Tidak masuk batch karena kelebihan bayar atau slip asalnya belum divalidasi: %s.', ', '.join(left_out)) if left_out else ''))
        return {'type': 'ir.actions.act_window', 'res_model': batch._name, 'res_id': batch.id, 'view_mode': 'form'}
