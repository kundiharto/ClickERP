"""Satu permintaan konfirmasi ke pelanggan untuk satu isi pesanan. Riwayatnya tidak pernah ditimpa: isi berubah berarti konfirmasi baru.

Catatannya hanya diubah oleh tombol di pesanan; siapa yang boleh menekannya diperiksa di `sale.order`."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .control import CHANNELS

WRITE_DENIED_MODELS.update({'clickerp.order.confirmation'})

SELF = 'self'
SENT_VIA = CHANNELS + [(SELF, 'Disampaikan sendiri')]
STATES = [('requested', 'Perlu Dikirim'), ('sent', 'Menunggu Jawaban'), ('confirmed', 'Disetujui Pelanggan'), ('revision', 'Perlu Direvisi'),
          ('bypassed', 'Dilewati'), ('void', 'Tidak Berlaku Lagi')]
ANSWERED_VIA = [('message', 'Dicatat petugas'), ('portal', 'Tanda tangan di portal'), ('payment', 'Pembayaran di portal')]
VALID, ACTIVE = ('confirmed', 'bypassed'), ('requested', 'sent', 'confirmed', 'bypassed')
ACTIVITY = 'clickerp_order_confirm.activity_order_confirm'


class OrderConfirmation(models.Model):
    _name = 'clickerp.order.confirmation'
    _description = 'Konfirmasi Order'
    _order = 'id desc'

    order_id = fields.Many2one('sale.order', 'Pesanan', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True)
    currency_id = fields.Many2one('res.currency', required=True, readonly=True)
    partner_id = fields.Many2one('res.partner', 'Pelanggan', readonly=True, ondelete='restrict')
    user_id = fields.Many2one('res.users', 'Salesperson', readonly=True)
    revision = fields.Integer('Revisi', readonly=True)
    amount_total = fields.Monetary('Total', readonly=True)
    fingerprint = fields.Char(readonly=True, help='Sidik isi pesanan yang dikirim ke pelanggan.')
    state = fields.Selection(STATES, 'Status', required=True, readonly=True, default='requested', index=True)
    requested_by = fields.Many2one('res.users', 'Diminta Oleh', readonly=True)
    requested_at = fields.Datetime('Diminta Pada', readonly=True)
    channel = fields.Selection(SENT_VIA, 'Dikirim Lewat', readonly=True)
    sent_by = fields.Many2one('res.users', 'Dikirim Oleh', readonly=True)
    sent_at = fields.Datetime('Dikirim Pada', readonly=True)
    body = fields.Text('Isi Pesan', readonly=True)
    wa_log_id = fields.Many2one('clickerp.wa.dispatch.log', 'Pesan WhatsApp', readonly=True, ondelete='set null', index='btree_not_null')
    mail_message_id = fields.Many2one('mail.message', 'Email', readonly=True, ondelete='set null', index='btree_not_null')
    replied_at = fields.Datetime('Pelanggan Membalas', readonly=True)
    answered_via = fields.Selection(ANSWERED_VIA, 'Jawaban Lewat', readonly=True)
    answered_by = fields.Many2one('res.users', 'Dicatat Oleh', readonly=True)
    answered_at = fields.Datetime('Dijawab Pada', readonly=True)
    note = fields.Text('Catatan', readonly=True, help='Yang perlu direvisi menurut pelanggan, atau alasan konfirmasinya dilewati.')
    problem = fields.Char('Kendala Kirim', compute='_compute_problem', compute_sudo=True)

    @api.depends('order_id', 'state')
    def _compute_display_name(self):
        labels = dict(self._fields['state']._description_selection(self.env))
        for rec in self:
            rec.display_name = f"{rec.order_id.sudo().name or '-'} · {labels.get(rec.state, '')}"

    @api.depends('state', 'wa_log_id.state', 'mail_message_id.notification_ids.notification_status')
    def _compute_problem(self):
        """Kiriman yang ternyata tidak sampai. Petugas tidak perlu membuka riwayat untuk mengetahuinya."""
        for rec in self:
            texts = []
            if rec.state == 'sent' and rec.wa_log_id.state in ('failed', 'cancelled'):
                texts.append(self.env._('WhatsApp tidak terkirim. %s', rec.wa_log_id.error_message or ''))
            if rec.state == 'sent':
                failed = rec.mail_message_id.notification_ids.filtered(
                    lambda n: n.notification_type == 'email' and n.notification_status in ('bounce', 'exception') and n.res_partner_id == rec.partner_id)
                texts += [rec.order_id._quote_mail_reason(n).replace(self.env._('Kirim Ulang'), self.env._('Kirim Ulang Konfirmasi')) for n in failed[:1]]
            rec.problem = ' '.join(t.strip() for t in texts) or False

    # ------------------------------------------------------------------ CRUD: hanya sistem
    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Konfirmasi Order dibuat dari tombol “Minta Penagihan” di penawaran.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Konfirmasi Order hanya berubah lewat tombol di pesanannya.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(self.env._('Riwayat Konfirmasi Order tidak dapat dihapus.'))

    def action_open_order(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.order_id.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    # ------------------------------------------------------------------ perubahan status
    def _set(self, **vals):
        internal(self.sudo()).write(vals)

    def _remind(self, users, summary, note='', days=0):
        """Ganti pengingat yang ada di pesanan dengan yang baru, supaya tidak pernah menumpuk."""
        self.ensure_one()
        order = self.order_id.sudo()
        order.activity_unlink([ACTIVITY])
        deadline = fields.Date.context_today(order) + timedelta(days=days)
        for user in users.filtered(lambda u: u.active and not u.share):
            order.activity_schedule(ACTIVITY, date_deadline=deadline, summary=summary, note=note, user_id=user.id)

    def _mark_sent(self, channel, body, **vals):
        self.ensure_one()
        order = self.order_id
        self._set(state='sent', channel=channel, body=body, sent_by=self.env.uid, sent_at=fields.Datetime.now(), fingerprint=order._order_confirm_fingerprint(),
                  revision=order.quote_revision, amount_total=order.amount_total, replied_at=False, **{'wa_log_id': False, 'mail_message_id': False, **vals})
        days = self.env['clickerp.sale.control']._for(self.company_id).confirm_remind_days
        self._remind(self.env.user if days else self.env['res.users'], self.env._('Pelanggan belum menjawab Konfirmasi Order'),
                     self.env._('Hubungi pelanggan, lalu catat jawabannya di pesanan ini.'), days)

    def _answer(self, state, via='message', note=False):
        self.ensure_one()
        self.order_id.sudo().activity_unlink([ACTIVITY])
        self._set(state=state, answered_via=via, note=note, answered_at=fields.Datetime.now(), answered_by=self.env.uid if via == 'message' else False)

    def _void(self, reason):
        for rec in self:
            rec.order_id.sudo().activity_unlink([ACTIVITY])
            rec._set(state='void', note=reason)

    def _note_reply(self, summary=''):
        """Pelanggan membalas. Isinya tetap dibaca manusia: “ya” di dalam kalimat belum tentu berarti setuju."""
        for rec in self.filtered(lambda r: r.state == 'sent' and not r.replied_at):
            rec._set(replied_at=fields.Datetime.now())
            rec._remind(rec.sent_by, self.env._('Pelanggan membalas Konfirmasi Order'),
                        ' '.join(filter(None, (summary, self.env._('Baca jawabannya, lalu klik “Pelanggan Setuju” atau “Perlu Direvisi” di pesanan ini.')))))
