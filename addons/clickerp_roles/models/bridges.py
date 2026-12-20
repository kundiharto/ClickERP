"""Jembatan lintas modul: daftar putih aksi AI, peristiwa Pemasaran, dan artikel bantu Knowledge untuk Helpdesk."""
from odoo import fields, models
from odoo.tools import html2plaintext

from odoo.addons.clickerp_ai.models.ai_tools import METHOD_WHITELIST

# Aksi yang BOLEH diusulkan AI (tetap wajib disetujui pengguna). Sengaja tidak mencakup menyetujui/menolak persetujuan.
EXTRA_WHITELIST = {
    'clickerp.helpdesk.ticket': {'action_close'},
    'clickerp.planning.slot': {'action_publish'},
    'clickerp.sign.request': {'action_send', 'action_cancel'},
    'clickerp.appointment.booking': {'action_confirm', 'action_decline'},
    'clickerp.approval.request': {'action_confirm'},
    'project.task': {'action_fsm_validate'},
}
for _model, _methods in EXTRA_WHITELIST.items():
    METHOD_WHITELIST.setdefault(_model, set()).update(_methods)


class MarketingCampaign(models.Model):
    _inherit = 'marketing.campaign'

    event_type = fields.Selection(selection_add=[
        ('ticket_closed', 'Tiket Helpdesk Ditutup'), ('booking_confirmed', 'Janji Temu Dikonfirmasi'),
        ('sign_completed', 'Dokumen Selesai Ditandatangani')], ondelete={
        'ticket_closed': 'set null', 'booking_confirmed': 'set null', 'sign_completed': 'set null'})


class HelpdeskTicket(models.Model):
    _inherit = 'clickerp.helpdesk.ticket'

    def _on_stage_entered(self):
        super()._on_stage_entered()
        if self.stage_id.fold and self.partner_id:
            self.env['marketing.campaign']._trigger_event('ticket_closed', self.partner_id)

    def _knowledge_suggestions(self):
        """Artikel Knowledge yang cocok dengan subjek tiket (hanya yang boleh dilihat agen)."""
        self.ensure_one()
        words = [w for w in (self.name or '').replace('/', ' ').split() if len(w) > 3][:5]
        if not words:
            return []
        domain = ['&', ('is_template', '=', False), ('trashed', '=', False)]
        domain += ['|'] * (len(words) - 1) + [('name', 'ilike', w) for w in words]
        articles = self.env['clickerp.knowledge.article'].search(domain, limit=5)
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url')
        return [{'name': a.name, 'url': '%s/odoo/action-clickerp_knowledge.action_article/%s' % (base, a.id),
                 'snippet': html2plaintext(a.body or '')[:300]} for a in articles]

    def action_suggest_articles(self):
        self.ensure_one()
        articles = self._knowledge_suggestions()
        if not articles:
            body = self.env._('Tidak ada artikel Knowledge yang cocok dengan subjek tiket.')
        else:
            body = self.env._('Artikel bantu yang mungkin relevan:') + '<ul>' + ''.join(
                '<li><a href="%s">%s</a></li>' % (a['url'], a['name']) for a in articles) + '</ul>'
        self.message_post(body=body, message_type='comment', subtype_xmlid='mail.mt_note')
        return articles


class AppointmentBooking(models.Model):
    _inherit = 'clickerp.appointment.booking'

    def _after_create(self):
        super()._after_create()
        if self.state == 'confirmed':
            self.env['marketing.campaign']._trigger_event('booking_confirmed', self.partner_id)

    def action_confirm(self):
        res = super().action_confirm()
        for rec in self:
            self.env['marketing.campaign']._trigger_event('booking_confirmed', rec.partner_id)
        return res


class SignRequest(models.Model):
    _inherit = 'clickerp.sign.request'

    def _complete(self):
        super()._complete()
        for partner in self.signer_ids.partner_id:
            self.env['marketing.campaign']._trigger_event('sign_completed', partner)
