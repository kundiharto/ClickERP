import io
import logging
import re

from PyPDF2 import PdfReader, PdfWriter

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import email_normalize

_logger = logging.getLogger(__name__)
BATCH = 20


class HrPayslip(models.Model):
    _inherit = 'hr.payslip'

    email_requested = fields.Boolean(readonly=True, copy=False, index='btree_not_null')
    email_mail_id = fields.Many2one('mail.mail', readonly=True, copy=False, ondelete='set null', groups='clickerp_payroll.group_payroll_user')
    email_date = fields.Datetime('Dikirim Pada', readonly=True, copy=False)
    email_problem = fields.Char('Kendala Email', readonly=True, copy=False)
    email_status = fields.Selection([('no', 'Belum Dikirim'), ('queued', 'Dalam Antrean'), ('sent', 'Terkirim'), ('failed', 'Gagal')],
                                    string='Email Slip', compute='_compute_email_status', compute_sudo=True)

    @api.depends('email_requested', 'email_date', 'email_problem', 'email_mail_id.state')
    def _compute_email_status(self):
        for slip in self:
            if slip.email_problem or slip.email_mail_id.state in ('exception', 'cancel'):
                slip.email_status = 'failed'
            elif slip.email_requested or slip.email_mail_id.state == 'outgoing':
                slip.email_status = 'queued'
            else:       # email yang sudah berangkat dihapus dari antreannya
                slip.email_status = 'sent' if slip.email_date else 'no'

    # ------------------------------------------------------------------ alamat dan sandi
    def _slip_mail_policy(self):
        self.ensure_one()
        policies = self.env['hr.payroll.policy']._for_company(self.company_id)
        return self.policy_id.sudo() or policies._pick(self.version_id.sudo(), self.date_to)

    def _slip_mail_plan(self):
        """(alamat, sandi, petunjuk sandi, kendala)"""
        self.ensure_one()
        _, employee, policy = self.env._, self.employee_id.sudo(), self._slip_mail_policy()
        work, private = email_normalize(employee.work_email or ''), email_normalize(employee.private_email or '')
        address = (private or work) if policy.slip_email_to == 'private' else (work or private)
        kind = policy.slip_password or 'birthday'
        password, hint, missing = False, False, False
        if kind == 'birthday':
            password = employee.birthday and employee.birthday.strftime('%d%m%Y')
            hint, missing = _('tanggal lahir Anda, delapan angka tanpa spasi: tanggal, bulan, tahun. Contoh 17 Agustus 1990 menjadi 17081990'), _('tanggal lahirnya belum diisi')
        elif kind == 'identity':
            digits = re.sub(r'\D', '', employee.identification_id or '')
            password, hint, missing = digits[-6:] if len(digits) >= 6 else False, _('6 angka terakhir NIK Anda'), _('NIK-nya belum diisi')
        elif kind == 'phone':
            digits = re.sub(r'\D', '', employee.private_phone or employee.mobile_phone or '')
            password, hint, missing = digits[-6:] if len(digits) >= 6 else False, _('6 angka terakhir nomor HP Anda'), _('nomor HP-nya belum diisi')
        problems = [] if address else [_('alamat emailnya belum diisi')]
        if kind != 'none' and not password:
            problems.append(missing)
        return address, password, hint, ', '.join(problems)

    def _sendable(self):
        return self.filtered(lambda s: s.state in ('validated', 'paid') and not s.refund_of_id and s.email_status != 'queued')

    # ------------------------------------------------------------------ kirim
    def action_send_slip(self):
        """Antrekan pengirimannya; yang datanya kurang langsung disebutkan namanya."""
        if not self.env.user.has_group('clickerp_payroll.group_payroll_user'):
            raise UserError(self.env._('Slip gaji hanya bisa dikirim petugas payroll.'))
        slips = self._sendable()
        if not slips:
            raise UserError(self.env._('Tidak ada slip yang bisa dikirim. Slip harus sudah divalidasi, dan yang masih dalam antrean tidak dikirim dua kali.'))
        ready = slips._queue_slips()
        missing = slips - ready
        text = self.env._('%s slip masuk antrean email.', len(ready))
        if missing:
            text += ' ' + self.env._('Belum bisa dikirim: %s.', '; '.join(f'{s.employee_id.name} ({s.email_problem})' for s in missing[:8]) + (self.env._('; dan %s lainnya', len(missing) - 8) if len(missing) > 8 else ''))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'warning' if missing else 'success', 'title': self.env._('Slip Gaji lewat Email'), 'message': text, 'sticky': bool(missing),
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def _queue_slips(self):
        ready = self.browse()
        for slip in self:
            problem = slip._slip_mail_plan()[3]
            slip.sudo().write({'email_problem': problem or False, 'email_requested': not problem})
            ready |= slip if not problem else slip.browse()
        if ready:
            self.env.ref('clickerp_payroll_policy.ir_cron_send_slips').sudo()._trigger()
        return ready

    def _queue_automatic(self, moment):
        slips = self._sendable().filtered(lambda s: not s.email_date and s._slip_mail_policy().slip_email_when == moment)
        slips._queue_slips()

    def _slip_pdf(self, password):
        self.ensure_one()
        content = self.env['ir.actions.report'].sudo()._render_qweb_pdf('clickerp_payroll.action_report_payslip', res_ids=self.ids)[0]
        return self._protect_pdf(content, password) if password else content

    @api.model
    def _protect_pdf(self, content, password):
        writer, out = PdfWriter(), io.BytesIO()
        for page in PdfReader(io.BytesIO(content)).pages:
            writer.add_page(page)
        writer.encrypt(password)
        writer.write(out)
        return out.getvalue()

    def _send_slip(self):
        self.ensure_one()
        address, password, hint, problem = self._slip_mail_plan()
        if problem:
            self.write({'email_problem': problem, 'email_requested': False})
            return
        name = re.sub(r'[\\/:*?"<>|]+', '-', self.env._('Slip Gaji %(name)s %(period)s.pdf', name=self.employee_id.name, period=self.date_to.strftime('%m-%Y')))
        # Terikat pada pesannya, jadi ikut terhapus begitu emailnya berangkat dan tidak tertinggal di dokumen.
        attachment = self.env['ir.attachment'].create({'name': name, 'raw': self._slip_pdf(password), 'mimetype': 'application/pdf', 'res_model': 'mail.message', 'res_id': 0})
        mail_id = self.env.ref('clickerp_payroll_policy.mail_template_slip').clickerp_send(self, address, attachment_ids=attachment.ids, password_hint=hint)
        self.write({'email_requested': False, 'email_problem': False, 'email_mail_id': mail_id, 'email_date': fields.Datetime.now()})

    @api.model
    def _cron_send_slips(self):
        Slip = self.sudo()
        pending = Slip.search([('email_requested', '=', True)])
        Cron = self.env['ir.cron']
        Cron._commit_progress(remaining=len(pending))
        for slip in pending:
            try:
                with self.env.cr.savepoint():
                    slip._send_slip()
            except Exception as error:  # noqa: BLE001 — satu slip yang gagal tidak menahan yang lain
                _logger.exception('Slip gaji %s gagal dibuatkan email', slip.id)
                slip.write({'email_requested': False, 'email_problem': self.env._('PDF-nya gagal dibuat: %s', str(error)[:120])})
            if not Cron._commit_progress(1):
                break

    # ------------------------------------------------------------------ otomatis
    def action_validate(self):
        drafts = self.filtered(lambda s: s.state == 'draft')
        result = super().action_validate()
        drafts._queue_automatic('validated')
        return result

    def action_payslip_done(self):
        result = super().action_payslip_done()
        self._queue_automatic('paid')
        return result
