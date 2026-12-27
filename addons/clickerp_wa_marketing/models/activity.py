"""Langkah “Kirim WhatsApp”. Isi, izin, STOP, antrean, dan log memakai mesin clickerp_wa_hub; di sini hanya keputusan khusus kampanye."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.clickerp_marketing_automation.models.campaign import eval_domain
from odoo.addons.clickerp_wa_hub.lib import text

from .inbox import DEAD

WA = 'send_whatsapp'
SENT = ('sent', 'delivered', 'read')
UNPAID = ('not_paid', 'partial')


class MarketingActivity(models.Model):
    _inherit = 'marketing.activity'

    activity_type = fields.Selection(selection_add=[('send_sms',), (WA, 'Kirim WhatsApp')], ondelete={WA: 'cascade'})
    interaction = fields.Selection(selection_add=[('sent', 'Terkirim (WhatsApp)')], ondelete={'sent': 'set default'},
                                   help='Untuk WhatsApp: Dibuka berarti dibaca, Diklik berarti tautannya dibuka, dan Bounce berarti gagal terkirim.')
    source_activity_id = fields.Many2one(domain="[('campaign_id', '=', campaign_id), ('activity_type', 'in', ('send_email', 'send_sms', 'send_whatsapp'))]")
    wa_template_id = fields.Many2one('clickerp.wa.template', 'Template WhatsApp', ondelete='restrict',
                                     domain="[('binding_id.res_model', 'in', (model_name, 'generic')), ('owner_user_id', '=', False)]", help='Menentukan isi, jenis pesan, tautan, dan lampiran.')
    wa_inbox_id = fields.Many2one('clickerp.wa.inbox', 'Dari Nomor', domain=[('is_active', '=', True)], ondelete='restrict',
                                  help='Kosongkan agar nomor dipilih otomatis dari nomor yang boleh dipakai penanggung jawab kampanye.')
    wa_valid_days = fields.Integer('Batal Setelah (hari)', default=3,
                                   help='Pesan yang tertahan lebih lama dari ini dibatalkan. Isi 0 bila boleh menunggu tanpa batas, misalnya promosi untuk banyak penerima.')
    wa_recheck_filter = fields.Boolean('Batalkan Bila Tidak Lagi Cocok', default=True,
                                       help='Sebelum setiap pesan keluar, filter kampanye diperiksa lagi. Contoh: faktur yang sudah lunas tidak ditagih.')
    wa_category = fields.Selection(related='wa_template_id.message_category', string='Jenis Pesan')
    wa_body = fields.Text(related='wa_template_id.body', string='Isi Template')
    stat_opened = fields.Integer(help='Untuk WhatsApp: jumlah yang dibaca.')
    stat_clicked = fields.Integer(help='Untuk WhatsApp: jumlah yang membuka tautan aman.')
    stat_bounced = fields.Integer(help='Untuk WhatsApp: jumlah yang gagal terkirim.')

    @api.onchange('wa_template_id')
    def _onchange_wa_template(self):
        if self.wa_template_id and not self.name:
            self.name = self.wa_template_id.name

    @api.constrains('activity_type', 'wa_template_id', 'campaign_id')
    def _check_wa_template(self):
        for act in self.filtered(lambda a: a.activity_type == WA and a.wa_template_id):
            if act.wa_template_id.sudo().binding_id.res_model not in (act.campaign_id.model_name, 'generic'):
                raise ValidationError(self.env._('Template “%s” bukan untuk jenis dokumen kampanye ini. Pilih template lain.', act.wa_template_id.name))

    @api.model
    def _message_types(self):
        return (*super()._message_types(), WA)

    def _summary(self):
        self.ensure_one()
        return self.wa_template_id.name or self.env._('Template belum dipilih') if self.activity_type == WA else super()._summary()

    # ------------------------------------------------------------------ statistik dan syarat
    @api.depends('trace_ids.wa_log_ids.state', 'trace_ids.wa_log_ids.replied_at', 'trace_ids.wa_log_ids.link_ids.event_ids')
    def _compute_stats(self):
        whatsapp = self.filtered(lambda a: a.activity_type == WA)
        super(MarketingActivity, self - whatsapp)._compute_stats()
        for act in whatsapp:
            logs = act.sudo().trace_ids.wa_log_ids
            act.stat_sent = sum(self._wa_happened(log, 'sent') for log in logs)
            act.stat_opened = sum(self._wa_happened(log, 'open') for log in logs)
            act.stat_clicked = sum(self._wa_happened(log, 'click') for log in logs)
            act.stat_replied = sum(self._wa_happened(log, 'reply') for log in logs)
            act.stat_bounced = sum(self._wa_happened(log, 'bounce') for log in logs)

    @api.model
    def _wa_happened(self, log, kind):
        """Kejadian nyata pada satu pesan. Uji coba tidak pernah dihitung sebagai kejadian."""
        if log.state in ('dry_run', 'cancelled'):
            return False
        return bool({'sent': log.sent_at or log.state in SENT, 'open': log.read_at or log.state == 'read', 'reply': log.replied_at,
                     'bounce': log.state == 'failed', 'click': any(log.link_ids.mapped('human_open_count'))}[kind])

    def _interaction_met(self, participant):
        source = self._source_activity()
        if source.activity_type != WA:
            if source and self.interaction == 'sent':
                return any(t.trace_status in ('sent', 'open', 'reply') for t in participant.trace_ids.filtered(lambda t: t.activity_id == source).mailing_trace_ids)
            return super()._interaction_met(participant)
        logs = participant.sudo().trace_ids.filtered(lambda t: t.activity_id == source).wa_log_ids
        return any(self._wa_happened(log, self.interaction) for log in logs)

    # ------------------------------------------------------------------ alasan tidak mengirim
    def _wa_stale_reason(self, record):
        """'' bila pesan masih tepat dikirim. Dipanggil saat langkah berjalan dan sekali lagi tepat sebelum pesan keluar."""
        self.ensure_one()
        campaign, env = self.campaign_id.sudo(), self.env
        if not record.exists():
            return env._('Dokumennya sudah dihapus.')
        if self.wa_recheck_filter:
            domains = [campaign._get_domain(), eval_domain(self.activity_domain, env)]
            if any(domain and not record.sudo().filtered_domain(domain) for domain in domains):
                return env._('Tidak lagi cocok dengan filter kampanye.')
        if record._name == 'account.move' and self.wa_template_id.sudo().binding_id.res_model == 'account.move':
            return self._wa_followup_reason(record.sudo())
        return ''

    def _wa_followup_reason(self, move):
        """Faktur yang lewat jatuh tempo hanya ditagih satu jalur: Tindak Lanjut Piutang bila aktif untuk pelanggan itu, selain itu WhatsApp."""
        partner = move.commercial_partner_id
        if move._fields.get('followup_held') and move.followup_held:
            return self.env._('Penagihan faktur ini sedang ditunda.')
        if 'followup_reminder_type' not in partner._fields or move.payment_state not in UNPAID or not move.invoice_date_due:
            return ''
        if move.invoice_date_due < fields.Date.context_today(self.with_context(tz=self.env.user.tz or 'Asia/Jakarta')) \
                and move.company_id.clickerp_followup_enabled and partner.followup_reminder_type == 'automatic':
            return self.env._('Sudah ditangani Tindak Lanjut Piutang, supaya pelanggan tidak ditagih dua kali.')
        return ''

    @api.model
    def _wa_facts_match(self, template, facts):
        return all(facts.get(key) in (None, 'unknown', wanted) for key, wanted in text.facts_of(template.condition_facts).items())

    # ------------------------------------------------------------------ jalankan
    def _wa_hold(self, trace, until, message):
        """Tunda, dengan batas waktu sejak pertama kali tertahan."""
        now = fields.Datetime.now()
        if not trace.deadline and self.wa_valid_days:
            trace.deadline = now + timedelta(days=self.wa_valid_days)
        if trace.deadline and until > trace.deadline:
            return 'rejected', self.env._('Dibatalkan karena tertahan lebih dari %(days)s hari. %(why)s', days=self.wa_valid_days, why=message), 'default'
        trace.state_msg = message[:250]
        return 'wait', until, 'default'

    def _run_send_whatsapp(self, trace, record):
        self.ensure_one()
        env, campaign, template, user = self.env, self.campaign_id, self.wa_template_id.sudo(), self.campaign_id.user_id
        now = fields.Datetime.now()
        if not trace.try_lock_for_update(allow_referencing=True):
            return 'wait', now + timedelta(minutes=5), 'default'
        if not template or not template.active:
            return 'rejected', env._('Template WhatsApp belum dipilih atau sudah diarsipkan.'), 'default'
        if not user.active or not user._is_internal():
            return 'rejected', env._('Kampanye belum punya penanggung jawab yang aktif.'), 'default'
        reason = self._wa_stale_reason(record)
        if reason:
            return 'rejected', reason, 'default'

        promo = template.message_category == 'marketing'
        live = campaign.wa_state == 'live' and not trace.is_test
        if live and promo and not campaign._wa_is_approved():
            campaign._wa_ask_again()
            return self._wa_hold(trace, now + timedelta(hours=1), env._('Menunggu persetujuan promosi.'))
        if campaign.wa_state == 'waiting' and not trace.is_test:
            return self._wa_hold(trace, now + timedelta(hours=1), env._('Menunggu persetujuan promosi.'))
        if live and env['clickerp.wa.inbox']._auto_paused():
            return self._wa_hold(trace, now + timedelta(hours=1), env._('Semua kirim otomatis sedang dihentikan.'))

        # Mode dokumen ikut menentukan: hanya “Manual + Otomatis” yang boleh mengirim sungguhan dari kampanye.
        binding = env['clickerp.wa.model.binding']._for_model(record._name)
        simulated = not live or binding.dispatch_mode != 'auto_enabled'
        composer = env['clickerp.wa.composer'].with_user(user).with_company(campaign.company_id or env.company).with_context(
            wa_automation={'bulk': True, 'approved': simulated or campaign._wa_is_approved()}, tz=user.tz or 'Asia/Jakarta', lang=user.lang)
        try:
            composer = composer._prepare(record, template, self.wa_inbox_id)
            state = composer._analyse()
        except AccessError:
            return 'rejected', env._('%s tidak punya akses ke dokumen ini.', user.name), 'default'
        if not self._wa_facts_match(template, state['_data']['facts']):
            return 'rejected', env._('Keadaan dokumen tidak cocok dengan template ini.'), 'default'
        preference = env['clickerp.wa.contact.preference']._get(state['_phone'])
        if preference._blocks(template.message_category):
            if not trace.is_test:
                trace.participant_id.state = 'unsubscribed'
            return 'rejected', env._('Pelanggan meminta tidak dihubungi.'), 'default'
        if state['handover_active'] and not simulated:
            return self._wa_hold(trace, now + timedelta(hours=1), env._('Pelanggan sedang ditangani staf.'))
        if not state['can_send']:
            return 'rejected', state['lint'].replace('\n', ' ')[:240], 'default'

        inbox, tz = composer.inbox_id.sudo(), user.tz or 'Asia/Jakarta'
        extra = {'marketing_trace_id': trace.id, 'marketing_activity_id': self.id, 'marketing_campaign_id': campaign.id, 'is_automated': True}
        if simulated:
            composer._deliver(state, {'key': f'ma-uji-{trace.id}', 'dry_run': True, 'extra': extra})
            why = env._('jenis dokumen ini belum “Manual + Otomatis”') if live else env._('kampanye masih Uji Coba')
            return 'processed', env._('Uji coba, tidak dikirim: %s.', why), 'default'
        if self._wa_reached_today(inbox, state['_phone'], tz):
            return self._wa_hold(trace, inbox._next_open(inbox._auto_day(now, tz)[1], tz), env._('Penerima sudah mendapat satu pesan otomatis hari ini.'))
        at, retry = inbox._auto_slot(template.message_category, tz)
        if not at:
            return self._wa_hold(trace, retry, env._('Jatah hari ini habis atau di luar jam kerja.'))
        log = composer._deliver(state, {'key': self._wa_key(trace), 'dry_run': False, 'at': at, 'extra': {**extra, 'slot_at': at}})
        if log.marketing_trace_id != trace:
            return 'processed', env._('Pesan langkah ini sudah pernah dibuat, jadi tidak dikirim lagi.'), 'default'
        return 'processed', env._('Masuk antrean.'), 'default'

    def _wa_key(self, trace):
        """Satu peserta dan satu langkah = satu pesan, walau pekerjaan berjalan dua kali atau peserta di-reset. Hanya pesan yang dibatalkan boleh dibuat ulang."""
        base = f'ma-{self.id}-{trace.participant_id.id}'
        cancelled = self.env['clickerp.wa.dispatch.log'].sudo().with_context(active_test=False).search_count(
            [('idempotency_key', '=like', f'{base}.%'), ('state', '=', 'cancelled')])
        return f'{base}.{cancelled}'

    @api.model
    def _wa_reached_today(self, inbox, phone, tz):
        start, end = inbox._auto_day(fields.Datetime.now(), tz)
        return bool(self.env['clickerp.wa.dispatch.log'].sudo().with_context(active_test=False).search_count(
            [('recipient_phone_e164', '=', phone), ('is_automated', '=', True), ('slot_at', '>=', start), ('slot_at', '<', end), ('state', 'not in', DEAD)], limit=1))


class MarketingParticipant(models.Model):
    _inherit = 'marketing.participant'

    def action_reset(self):
        """Pesan yang masih antre ditarik dulu, supaya langkahnya bisa membuat pesan baru."""
        self.sudo().trace_ids.wa_log_ids.filtered(lambda l: l.state in ('queued', 'needs_contact'))._cancel('participant_reset', self.env._('Peserta di-reset'))
        return super().action_reset()


class MarketingTrace(models.Model):
    _inherit = 'marketing.trace'

    wa_log_ids = fields.One2many('clickerp.wa.dispatch.log', 'marketing_trace_id', 'Pesan WhatsApp')

    def _wa_withdraw(self, state, message):
        """Pesan batal keluar setelah langkahnya tercatat sukses: betulkan jejaknya dan tarik langkah lanjutannya."""
        for trace in self:
            children = self.search([('parent_id', '=', trace.id), ('state', 'in', ('scheduled', 'canceled'))])
            if state == 'canceled':
                children.unlink()      # langkah ini dijadwalkan ulang saat kampanye dimulai lagi
            else:
                children.write({'state': 'canceled', 'state_msg': self.env._('Langkah sebelumnya batal')})
            trace.write({'state': state, 'state_msg': message[:250]})
            if state != 'canceled':
                trace.participant_id._check_completion()
