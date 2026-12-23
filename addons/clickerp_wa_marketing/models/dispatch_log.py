from datetime import timedelta

from odoo import fields, models

from .campaign import STOPPED
from .inbox import DEAD


class WaDispatchLog(models.Model):
    _inherit = 'clickerp.wa.dispatch.log'

    is_automated = fields.Boolean('Dari Kampanye', readonly=True, index=True)
    slot_at = fields.Datetime('Jatah Kirim', readonly=True, index=True)
    marketing_trace_id = fields.Many2one('marketing.trace', 'Jejak Kampanye', readonly=True, index=True, ondelete='set null')
    marketing_activity_id = fields.Many2one('marketing.activity', 'Langkah', readonly=True, ondelete='set null')
    marketing_campaign_id = fields.Many2one('marketing.campaign', 'Kampanye', readonly=True, index=True, ondelete='set null')

    def _access_options(self):
        if not self.is_automated:
            return super()._access_options()
        campaign = self.marketing_campaign_id
        return {'bulk': True, 'approved': bool(campaign and campaign._wa_is_approved())}

    def _recheck(self):
        """Selain izin dan STOP: kampanyenya masih berjalan, dan alasannya masih berlaku (mis. faktur belum lunas)."""
        log = self.sudo()
        if log.is_automated:
            campaign, step, trace = log.marketing_campaign_id, log.marketing_activity_id, log.marketing_trace_id
            if not (campaign and step and trace) or campaign.state != 'running' or campaign.wa_state != 'live':
                return 'campaign_stopped', STOPPED
            binding = self.env['clickerp.wa.model.binding']._for_model(log.res_model)
            if binding.dispatch_mode != 'auto_enabled':
                return 'module_not_automatic', self.env._('Jenis dokumen ini tidak lagi “Manual + Otomatis”.')
            record = self.env[log.res_model].browse(log.res_id)
            reason = step._wa_stale_reason(record)
            if not reason and log.template_id:
                facts = self.env['clickerp.wa.adapter'].with_user(log.sent_by_user_id)._read(record.with_user(log.sent_by_user_id))['facts']
                if not step._wa_facts_match(log.template_id, facts):
                    reason = self.env._('Keadaan dokumen sudah berubah.')
            if reason:
                return 'condition_changed', reason
        return super()._recheck()

    def _hold_until(self):
        """Saklar henti, jam kerja, jeda, dan jatah harian diperiksa sekali lagi. Antrean yang menumpuk tidak keluar sekaligus."""
        log = self.sudo()
        if not log.is_automated:
            return super()._hold_until()
        now, inbox, tz = fields.Datetime.now(), log.sent_via_inbox_id, log.sent_by_user_id.tz or 'Asia/Jakarta'
        if inbox._auto_paused():
            return now + timedelta(minutes=30)
        opening = inbox._next_open(now, tz)
        if opening > now:
            return opening
        start, end = inbox._auto_day(now, tz)
        others = self.sudo().with_context(active_test=False).search([
            ('sent_via_inbox_id', '=', inbox.id), ('is_automated', '=', True), ('accepted_at', '>=', start), ('id', '!=', log.id), ('state', 'not in', DEAD)], order='accepted_at desc')
        promo = others.filtered(lambda o: o.message_category == 'marketing')
        if len(others) >= inbox.auto_daily_limit or (log.message_category == 'marketing' and len(promo) >= inbox.auto_promo_limit):
            return inbox._next_open(end, tz)
        ready = others[:1].accepted_at + timedelta(seconds=inbox.auto_gap_seconds) if others else now
        return ready if ready > now else False

    def _cancel(self, code, message):
        res = super()._cancel(code, message)
        for log in self.sudo().filtered(lambda l: l.is_automated and l.marketing_trace_id.state == 'processed'):
            log.marketing_trace_id._wa_withdraw('canceled' if code == 'campaign_stopped' else 'rejected', message)
        return res

    def _apply_status(self, status, moment=None, error='', message=''):
        changed = super()._apply_status(status, moment, error, message)
        if changed and status == 'failed' and self.sudo().marketing_campaign_id:
            self.sudo().marketing_campaign_id._wa_check_failures()
        return changed
