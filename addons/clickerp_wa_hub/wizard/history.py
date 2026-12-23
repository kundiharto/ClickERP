import json

from odoo import api, fields, models
from odoo.exceptions import AccessError

from ..models.dispatch_log import DELETE_GROUP, STATES


class WaHistory(models.TransientModel):
    """Riwayat WhatsApp sebuah dokumen. Siapa pun yang boleh membaca dokumennya boleh melihat riwayat ini."""
    _name = 'clickerp.wa.history'
    _description = 'Riwayat WhatsApp Dokumen'

    res_model = fields.Char(required=True, readonly=True)
    res_id = fields.Integer(required=True, readonly=True)
    line_ids = fields.One2many('clickerp.wa.history.line', 'history_id', readonly=True)

    @api.model
    def action_open(self, res_model, res_id):
        record = self.env['clickerp.wa.access']._target(res_model, res_id)
        record.check_access('read')
        history = self.create({'res_model': res_model, 'res_id': record.id})
        logs = self.env['clickerp.wa.dispatch.log'].sudo().search([('res_model', '=', res_model), ('res_id', '=', record.id)], limit=50)
        self.env['clickerp.wa.history.line'].create([history._line(log) for log in logs])
        return {'type': 'ir.actions.act_window', 'name': self.env._('WhatsApp: %s', record.display_name), 'res_model': self._name, 'res_id': history.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def _line(self, log):
        user = self.env.user
        operator = user in (log.sent_by_user_id | log.on_behalf_of_user_id) or user.has_group('clickerp_wa_hub.group_wa_manager')
        links = log.link_ids.filtered(lambda l: l.kind == 'portal')
        return {'history_id': self.id, 'log_ref': log.id, 'state': log.state, 'when': log.sent_at or log.create_date, 'scheduled_at': log.scheduled_at,
                'sent_by': log.sent_by_user_id.name, 'on_behalf_of': log.on_behalf_of_user_id.name if log.on_behalf_of_user_id != log.sent_by_user_id else False,
                'via': log.sent_via_inbox_id.display_name, 'phone': log.recipient_phone_e164, 'body': log.rendered_body_snapshot,
                'attachments': ', '.join(a['name'] for a in json.loads(log.attachments_snapshot_json or '[]')), 'edited': log.is_manual_override_body,
                'has_link': bool(links), 'awaiting_approval': log.awaiting_approval and log.state == 'accepted', 'human_open': sum(links.mapped('human_open_count')), 'replied_at': log.replied_at, 'reply_summary': log.reply_summary,
                'error': log.error_message, 'thread_url': log.omnicrm_conversation_url, 'can_operate': operator, 'can_delete': user.has_group(DELETE_GROUP),
                'candidate_ids': [(0, 0, {'contact_ref': c['id'], 'name': c['name'] or c['id'], 'updated_at': (c['updated_at'] or '')[:10]})
                                  for c in json.loads(log.contact_candidates_json or '[]')]}


class WaHistoryLine(models.TransientModel):
    _name = 'clickerp.wa.history.line'
    _description = 'Pesan pada Riwayat WhatsApp'
    _order = 'log_ref desc'

    history_id = fields.Many2one('clickerp.wa.history', required=True, ondelete='cascade')
    log_ref = fields.Integer(readonly=True)
    state = fields.Selection(STATES, 'Status', readonly=True)
    when = fields.Datetime('Waktu', readonly=True)
    scheduled_at = fields.Datetime('Dijadwalkan', readonly=True)
    sent_by = fields.Char('Dikirim Oleh', readonly=True)
    on_behalf_of = fields.Char('Atas Nama', readonly=True)
    via = fields.Char('Dari Nomor', readonly=True)
    phone = fields.Char('Ke Nomor', readonly=True)
    body = fields.Text('Isi', readonly=True)
    attachments = fields.Char('Lampiran', readonly=True)
    edited = fields.Boolean(readonly=True)
    has_link = fields.Boolean(readonly=True)
    awaiting_approval = fields.Boolean(readonly=True)
    human_open = fields.Integer('Tautan Dibuka', readonly=True)
    replied_at = fields.Datetime('Dibalas', readonly=True)
    reply_summary = fields.Char('Ringkasan Balasan', readonly=True)
    error = fields.Char('Penyebab Gagal', readonly=True)
    thread_url = fields.Char(readonly=True)
    can_operate = fields.Boolean(readonly=True)
    can_delete = fields.Boolean(readonly=True)
    candidate_ids = fields.One2many('clickerp.wa.history.candidate', 'line_id', readonly=True)

    def _log(self):
        """Baris ini hanya cermin, jadi kepemilikan dokumennya diperiksa ulang; pemeriksaan pelaku ada di metode log."""
        self.ensure_one()
        history = self.history_id
        self.env['clickerp.wa.access']._target(history.res_model, history.res_id).check_access('read')
        log = self.env['clickerp.wa.dispatch.log'].browse(self.log_ref)
        if (log.sudo().res_model, log.sudo().res_id) != (history.res_model, history.res_id):
            raise AccessError(self.env._('Pesan ini bukan milik dokumen yang sedang dibuka.'))
        return log

    def _refresh(self):
        return self.env['clickerp.wa.history'].action_open(self.history_id.res_model, self.history_id.res_id)

    def action_open_thread(self):
        self.ensure_one()
        url = self.env['clickerp.wa.config']._safe_thread_url(self.sudo()._log().omnicrm_conversation_url)
        return {'type': 'ir.actions.act_url', 'url': url, 'target': 'new'} if url else False

    def action_view_candidates(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pilih Kontak'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form',
                'views': [(self.env.ref('clickerp_wa_hub.view_wa_history_line_contacts').id, 'form')], 'target': 'new'}

    def action_cancel(self):
        self._log().action_cancel()
        return self._refresh()

    def action_delete(self):
        return self._log().action_delete()


class WaHistoryCandidate(models.TransientModel):
    _name = 'clickerp.wa.history.candidate'
    _description = 'Pilihan Kontak OmniCRM'

    line_id = fields.Many2one('clickerp.wa.history.line', required=True, ondelete='cascade')
    contact_ref = fields.Char(readonly=True)
    name = fields.Char('Nama', readonly=True)
    updated_at = fields.Char('Terakhir Diubah', readonly=True)

    def action_choose(self):
        self.ensure_one()
        self.line_id._log().action_choose_contact(self.contact_ref)
        return self.line_id._refresh()
