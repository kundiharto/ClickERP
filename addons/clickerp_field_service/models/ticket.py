import logging

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)
REPORT = 'clickerp_field_service.action_report_fsm'
ACTIVITY = 'clickerp_field_service.activity_fsm_finished'


class Task(models.Model):
    _inherit = 'project.task'

    def action_fsm_validate(self):
        result = super().action_fsm_validate()
        for task in self:
            # Teknisi sering tidak punya hak ke Helpdesk; kabar selesainya tetap harus sampai ke agen tiket.
            tickets = task.sudo().fsm_ticket_ids
            if tickets:
                tickets._fsm_finished(task.sudo())
        return result

    def _fsm_report_pdf(self):
        """Laporan yang ditandatangani pelanggan. Gagal mencetak tidak boleh membatalkan pekerjaan yang sudah selesai."""
        self.ensure_one()
        try:
            with self.env.cr.savepoint():
                return self.env['ir.actions.report'].with_context(lang=self.partner_id.lang or self.env.lang)._render_qweb_pdf(REPORT, self.ids)[0]
        except Exception:      # noqa: BLE001 - alasannya dicatat dan agen diberi tahu lewat catatan tiket
            _logger.exception('Laporan kerja lapangan %s gagal dibuat', self.id)
            return None


class HelpdeskTicket(models.Model):
    _inherit = 'clickerp.helpdesk.ticket'

    fsm_done = fields.Boolean('Tugas Lapangan Selesai', compute='_compute_fsm_done', compute_sudo=True)
    fsm_report_id = fields.Many2one('ir.attachment', 'Laporan Kerja', copy=False, readonly=True, ondelete='set null')

    @api.depends('fsm_task_id.state', 'fsm_task_id.fsm_done_date')
    def _compute_fsm_done(self):
        for ticket in self:
            ticket.fsm_done = bool(ticket.fsm_task_id.fsm_done_date) and ticket.fsm_task_id.state == '1_done'

    def _fsm_activities(self):
        kind = self.env.ref(ACTIVITY, raise_if_not_found=False)
        return self.sudo().activity_ids.filtered(lambda a: kind and a.activity_type_id == kind)

    def _fsm_finished(self, task):
        """Laporan dilampirkan sekali per tiket; tugas yang dibuka lalu diselesaikan lagi memperbarui lampiran yang sama."""
        content = task._fsm_report_pdf()
        for ticket in self:
            if content and ticket.fsm_report_id.exists():
                ticket.fsm_report_id.raw = content
            elif content:
                ticket.fsm_report_id = self.env['ir.attachment'].create({
                    'name': self.env._('Laporan Kerja %s.pdf', ticket.code), 'raw': content, 'mimetype': 'application/pdf', 'res_model': ticket._name, 'res_id': ticket.id})
            note = self.env._('Laporannya terlampir di tiket ini.') if content else self.env._('Laporannya belum bisa dibuat otomatis; cetak dari tugasnya.')
            ticket.message_post(body=Markup('%s %s') % (self.env._('Tugas lapangan "%s" selesai.', task.name), note))
            if not ticket.closed and ticket.user_id and not ticket._fsm_activities():
                ticket.activity_schedule(ACTIVITY, user_id=ticket.user_id.id, summary=self.env._('Kabari pelanggan, lalu tutup tiket'))

    def _on_stage_entered(self):
        super()._on_stage_entered()
        if self.stage_id.fold:
            self._fsm_activities().action_feedback(feedback=self.env._('Tiket ditutup.'))

    def action_send_fsm_report(self):
        """Buka draf email berisi laporan kerja. Baru terkirim setelah agen menekan Kirim."""
        self.ensure_one()
        if not self.fsm_report_id:
            raise UserError(self.env._('Laporan kerjanya belum ada. Selesaikan dulu tugas lapangannya.'))
        if not self.partner_id:
            raise UserError(self.env._('Isi dulu pelanggan di tiket ini.'))
        body = Markup('<p>%s</p><p>%s</p><p>%s</p>') % (
            self.env._('Halo %s,', self.partner_id.name), self.env._('Pekerjaan untuk tiket %(code)s (%(name)s) sudah selesai. Laporan kerjanya kami lampirkan.', code=self.code, name=self.name),
            self.env._('Bila masih ada kendala, cukup balas email ini.'))
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kirim Laporan Kerja'), 'res_model': 'mail.compose.message', 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
                'context': {'default_model': self._name, 'default_res_ids': self.ids, 'default_composition_mode': 'comment', 'default_partner_ids': self.partner_id.ids,
                            'default_subject': self.env._('Laporan Kerja %s', self.code), 'default_body': body, 'default_attachment_ids': self.fsm_report_id.ids}}
