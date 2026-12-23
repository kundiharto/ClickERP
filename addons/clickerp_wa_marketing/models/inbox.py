"""Batas volume kirim otomatis per nomor: jatah harian, jatah promosi, dan jeda antarpesan."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError

PAUSE_KEY = 'clickerp_wa_marketing.paused'
UNOFFICIAL_MAX = 200     # jalur biasa hanya untuk volume kecil (K3)
UNOFFICIAL_GAP = 20
DEAD = ('dry_run', 'cancelled', 'failed')


class WaInbox(models.Model):
    _inherit = 'clickerp.wa.inbox'

    auto_daily_limit = fields.Integer('Pesan Otomatis per Hari', default=50, tracking=True,
                                      help='Jumlah pesan kampanye paling banyak dari nomor ini dalam sehari. Sisanya dilanjutkan hari kerja berikutnya.')
    auto_promo_limit = fields.Integer('Promosi per Hari', default=20, tracking=True, help='Bagian dari jatah harian yang boleh dipakai promosi.')
    auto_gap_seconds = fields.Integer('Jeda Antarpesan (detik)', default=60, tracking=True, help='Jarak paling pendek antara dua pesan kampanye dari nomor ini.')

    @api.constrains('auto_daily_limit', 'auto_promo_limit', 'auto_gap_seconds', 'channel_type')
    def _check_auto_limits(self):
        for rec in self:
            if min(rec.auto_daily_limit, rec.auto_promo_limit, rec.auto_gap_seconds) < 0:
                raise ValidationError(self.env._('Batas kirim otomatis tidak boleh negatif. Isi 0 untuk mematikannya.'))
            if rec.auto_promo_limit > rec.auto_daily_limit:
                raise ValidationError(self.env._('“Promosi per Hari” tidak boleh melebihi “Pesan Otomatis per Hari”.'))
            if rec.channel_type != 'official_api' and (rec.auto_daily_limit > UNOFFICIAL_MAX or rec.auto_gap_seconds < UNOFFICIAL_GAP):
                raise ValidationError(self.env._('WhatsApp Biasa dibatasi %(max)s pesan otomatis per hari dengan jeda minimal %(gap)s detik. Untuk volume lebih besar, pakai WhatsApp Resmi.',
                                                 max=UNOFFICIAL_MAX, gap=UNOFFICIAL_GAP))

    @api.model
    def _auto_paused(self):
        return self.env['ir.config_parameter'].sudo().get_bool(PAUSE_KEY)

    def _auto_day(self, moment, tz):
        """→ (awal, akhir) hari setempat dalam UTC."""
        local = fields.Datetime.context_timestamp(self.with_context(tz=tz), moment)
        start = moment - timedelta(hours=local.hour, minutes=local.minute, seconds=local.second, microseconds=local.microsecond)
        return start, start + timedelta(days=1)

    def _auto_used(self, moment, tz, category=None):
        self.ensure_one()
        start, end = self._auto_day(moment, tz)
        domain = [('sent_via_inbox_id', '=', self.id), ('is_automated', '=', True), ('slot_at', '>=', start), ('slot_at', '<', end), ('state', 'not in', DEAD)]
        if category:
            domain.append(('message_category', '=', category))
        return self.env['clickerp.wa.dispatch.log'].sudo().with_context(active_test=False).search_count(domain)

    def _auto_slot(self, category, tz):
        """→ (waktu kirim, False), atau (False, waktu mencoba lagi) bila jatah hari ini habis atau di luar jam kerja.

        Hanya memberi waktu untuk hari yang sama, supaya syarat tiap pesan selalu diperiksa pada hari kirimnya."""
        self.ensure_one()
        inbox, now = self.sudo(), fields.Datetime.now()
        self.env.cr.execute('SELECT id FROM clickerp_wa_inbox WHERE id = %s FOR UPDATE', [inbox.id])
        _start, tomorrow = inbox._auto_day(now, tz)
        next_day = inbox._next_open(tomorrow, tz)
        if inbox._auto_used(now, tz) >= inbox.auto_daily_limit or (category == 'marketing' and inbox._auto_used(now, tz, 'marketing') >= inbox.auto_promo_limit):
            return False, next_day
        last = self.env['clickerp.wa.dispatch.log'].sudo().with_context(active_test=False).search(
            [('sent_via_inbox_id', '=', inbox.id), ('is_automated', '=', True), ('slot_at', '!=', False), ('state', 'not in', DEAD)], order='slot_at desc', limit=1)
        at = max(now, last.slot_at + timedelta(seconds=inbox.auto_gap_seconds)) if last else now
        at = inbox._next_open(at, tz)
        return (at, False) if at < tomorrow else (False, at)
