"""Hasil pesan dari rekomendasi: WhatsApp lewat OmniCRM dan email lewat server email.

ClickERP tidak menyimpan percakapan kedua. Catatan tindakan hanya memegang nomor log kirim atau pesan email yang sudah ada, lalu mengikuti statusnya."""
import json
import logging
from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.addons.clickerp_insights.lib.guard import system
from odoo.addons.clickerp_insights.lib.registry import Channel
from odoo.addons.clickerp_insights.models.run import BUSY
from odoo.addons.clickerp_wa_hub.models.adapter import ADAPTERS, day, wa_adapter

from .insight_catalog import waiting_reply

_logger = logging.getLogger(__name__)
RUN = 'clickerp.insight.action.run'
FAILED = ('exception', 'bounce', 'canceled')
UNSENT = ('ready', 'process')
_read_order = ADAPTERS['sale.order']
SILENT = 7      # hari tanpa kabar dari OmniCRM sebelum pesannya dianggap tidak pasti; selaras dengan batas pencocokan statusnya


@wa_adapter('sale.order')
def _order_with_delay(env, order, data):
    """Pesanan yang barangnya mundur membawa jadwal lama dan barunya."""
    _read_order(env, order, data)
    if order._is_delayed():
        data['variables'].update(jadwal_awal=day(env, order.ready_promise), jadwal_baru=day(env, order.ready_late_date))


def refuse(env, reason):
    """Tutup layar kirim dengan alasannya. Bukan galat, supaya statusnya tetap tercatat."""
    return {'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'type': 'danger', 'sticky': True, 'title': env._('Pesan tidak dikirim'), 'message': reason, 'next': {'type': 'ir.actions.act_window_close'}}}


def local(env, moment):
    return fields.Datetime.context_timestamp(env['res.users'].with_context(tz=env.user.tz or 'Asia/Jakarta'), moment).strftime('%d/%m/%Y %H.%M')


class InsightActionRun(models.Model):
    _inherit = 'clickerp.insight.action.run'

    mail_message_id = fields.Many2one('mail.message', 'Pesan Email', readonly=True, index='btree_not_null', ondelete='set null')
    wa_log_ids = fields.One2many('clickerp.wa.dispatch.log', 'insight_run_id', 'Log WhatsApp', readonly=True)

    # ------------------------------------------------------------------ jalur
    @api.model
    def _message_channels(self, record):
        """WhatsApp lebih dulu, lalu email. Keduanya hanya membuka layar tulis; pengguna sendiri yang mengirim."""
        return [*super()._message_channels(record), *filter(None, (self._wa_channel(record), self._mail_channel(record)))]

    @api.model
    def _wa_channel(self, record):
        env = record.env
        _ = env._
        binding = env['clickerp.wa.model.binding']._for_model(record._name)
        if not binding or binding.dispatch_mode == 'disabled':
            return None
        data = env['clickerp.wa.adapter']._read(record)
        if not data['partner'] and not data['phone_raw']:
            return None         # dokumen internal, tidak ada yang bisa dikirimi
        trial = binding.dispatch_mode == 'dry_run'
        problems = [] if trial else env['clickerp.wa.config']._problems()
        if problems:
            blocked = _('OmniCRM belum siap: %s', problems[0])
        elif data['blockers']:
            blocked = data['blockers'][0]
        elif not data['phone']:
            blocked = _('Nomor WhatsApp pelanggan belum diisi atau tidak valid.')
        else:
            choice = env['clickerp.wa.access']._resolve(env.user, record)
            blocked = '' if choice['allowed'] else env['clickerp.wa.access']._explain(choice['reasons'][:1]) or _('Anda belum boleh mengirim WhatsApp untuk dokumen ini.')

        def compose(rec):
            follow = not waiting_reply(rec) and (rec._name != 'sale.order' or rec.state == 'sent')
            intent = 'delay' if rec._name == 'sale.order' and rec._is_delayed() else 'followup' if follow else False
            return rec.env['clickerp.wa.composer'].with_context(wa_intent=intent).action_open(rec._name, rec.id)
        return Channel('whatsapp', 'WhatsApp', compose, icon='message-circle', note=_('Mode uji coba: pesan dicatat, tidak dikirim ke pelanggan.') if trial else '', blocked=blocked)

    @api.model
    def _mail_channel(self, record):
        env = record.env
        partner = record if record._name == 'res.partner' else record.partner_id if 'partner_id' in record._fields and record._fields['partner_id'].comodel_name == 'res.partner' else None
        if partner is None or not hasattr(record, 'message_post'):
            return None
        overdue = record._name == 'account.move' and record.move_type == 'out_invoice' and record.invoice_date_due and record.invoice_date_due < fields.Date.context_today(record)
        if not partner:
            return Channel('email', env._('email'), self._open_mail, icon='mail', blocked=env._('Belum terhubung ke kontak. Isi kontaknya di dokumen ini dulu.')) if record._name == 'crm.lead' else None
        vendor = record._name == 'purchase.order'
        blocked = '' if (self._reminded(record) if overdue else partner).email else env._('Email pemasok belum diisi.') if vendor else env._('Email pelanggan belum diisi.')
        if record._name == 'sale.order':
            if not record.has_access('write') or record.state not in ('draft', 'sent') and not record._is_delayed():
                return None
            opened = self._open_delay if record._is_delayed() else type(record).action_quotation_send
        elif overdue:
            if not env['clickerp.followup.send'].has_access('create'):
                return None
            opened = self._open_reminder
        elif vendor and record.state in ('draft', 'sent') and record.has_access('write'):
            opened = self._open_rfq
        elif record.has_access(getattr(record, '_mail_post_access', 'write')):
            opened = self._open_mail
        else:
            return None
        return Channel('email', env._('email'), opened, icon='mail', blocked=blocked)

    @staticmethod
    def _reminded(move):
        """Pengingat memuat semua faktur perusahaannya, jadi ditujukan ke sana bila punya email."""
        partner = move.partner_id.commercial_partner_id
        return partner if partner.email else move.partner_id

    def _open_reminder(self, move):
        return self._reminded(move).with_company(move.company_id).action_clickerp_followup_send()

    @staticmethod
    def _open_rfq(order):
        """Email permintaan harga yang sama dengan tombol di pesanannya."""
        return order.with_context(send_rfq=True).action_rfq_send()

    @staticmethod
    def _open_mail(record):
        partner = record if record._name == 'res.partner' else record.partner_id
        return {'type': 'ir.actions.act_window', 'name': record.env._('Kirim Email'), 'res_model': 'mail.compose.message', 'view_mode': 'form', 'views': [[False, 'form']], 'target': 'new',
                'context': {'default_model': record._name, 'default_res_ids': record.ids, 'default_composition_mode': 'comment', 'default_partner_ids': partner.ids,
                            'default_subject': record.env._('Pesan dari %s', record.env.company.name) if partner == record else record.display_name, 'force_email': True}}

    def _open_delay(self, order):
        """Email berisi kabar jadwal baru. Penerima dan isinya masih bisa diubah sebelum dikirim."""
        _, data = order.env._, order.env['clickerp.wa.adapter']._read(order)['variables']
        body = Markup('<p>%s</p><p>%s</p><p>%s</p><p>%s<br/>%s</p>') % (
            _('Yth. %s,', data['nama']), _('Ada perubahan jadwal untuk pesanan %(n)s. Semula kami jadwalkan %(a)s, sekarang barangnya diperkirakan lengkap %(b)s.', n=order.name, a=data['jadwal_awal'], b=data['jadwal_baru']),
            _('Mohon maaf atas perubahan ini. Kami kabari lagi begitu barangnya siap dikirim.'), data['pengirim'], data['perusahaan'])
        action = self._open_mail(order)
        action['context'].update(default_subject=_('Perubahan jadwal pesanan %s', order.name), default_body=body)
        return action

    def _attach(self, opened):
        """Layar WhatsApp sudah berupa baris; nomornya ditulis di sana. Layar email membawanya di konteks."""
        if isinstance(opened, dict) and opened.get('res_model') == 'clickerp.wa.composer' and opened.get('res_id'):
            self.env['clickerp.wa.composer'].browse(opened['res_id']).insight_run_id = self.id
        return super()._attach(opened)

    @api.model
    def _claim_partner(self, run_id, partner):
        """Pengingat faktur dikirim ke pelanggannya, bukan ke satu faktur: dokumennya harus faktur pelanggan itu."""
        run = self.sudo().browse(run_id).exists() if isinstance(run_id, int) and not isinstance(run_id, bool) else self.sudo().browse()
        move = self.env['account.move'].sudo().browse(run.res_id).exists() if run.res_model == 'account.move' else None
        if not move or move.commercial_partner_id != partner.sudo().commercial_partner_id:
            return run.browse()
        return self._claim(run_id, 'account.move', move.id)

    # ------------------------------------------------------------------ status dari pengirimnya
    def _revive(self):
        """Pesan yang gagal dicoba lagi oleh antreannya sendiri, jadi catatannya berjalan lagi. Kecuali pengguna sudah membuat yang baru."""
        for run in system(self.sudo()).filtered(lambda r: r.state == 'failed'):
            twins = run.search_count([('id', '!=', run.id), ('insight_id', '=', run.insight_id.id), ('action_id', '=', run.action_id.id), ('channel', '=', run.channel),
                                      ('state', 'in', ('prepared', 'confirm', 'waiting', 'queued', 'running', 'done'))], limit=1)
            if not twins:
                run._restart()

    def _link_mail(self, message):
        """Kaitkan pesan email yang baru dibuat, lalu baca statusnya."""
        self.ensure_one()
        system(self.sudo()).mail_message_id = message.id
        self._sync_mail()

    def _customers(self):
        """Pelanggan dokumennya. Email yang hanya sampai ke rekan sendiri bukan keberhasilan."""
        record = self.env[self.res_model].sudo().browse(self.res_id).exists()
        partner = record if self.res_model == 'res.partner' else record.partner_id if 'partner_id' in record._fields else self.env['res.partner']
        return partner | partner.commercial_partner_id

    def _sync_mail(self):
        """Baca keadaan email sesudah pengirimannya selesai. Jangan dipanggil dari dalam transaksi pengirimannya."""
        for run in self.sudo().filtered('mail_message_id'):
            _, message, customers = run.env._, run.mail_message_id, run._customers()
            notes = message.notification_ids.filtered(lambda n: n.notification_type == 'email' and (not n.res_partner_id or n.res_partner_id in message.partner_ids))
            notes = notes.filtered(lambda n: not n.res_partner_id or n.res_partner_id.partner_share or n.res_partner_id in customers)

            def names(some):
                return ', '.join(some.mapped(lambda n: n.res_partner_id.email or n.mail_email_address or n.res_partner_id.name or '')[:3])
            # Email yang dibatalkan atau dihapus dari antrean tidak mengubah notifikasinya.
            dropped = notes.filtered(lambda n: n.notification_status in UNSENT and (not n.mail_mail_id or n.mail_mail_id.state == 'cancel'))
            bad = notes.filtered(lambda n: n.notification_status in FAILED) | dropped
            waiting = notes.filtered(lambda n: n.notification_status in UNSENT) - dropped
            if not notes:
                if run.state != 'done':     # catatan pengiriman lama memang dibersihkan sistem
                    run._progress('failed', _('Email ini tidak ditujukan ke kontak dokumennya.'))
            elif bad == notes:
                run._progress('failed', _('Email ke %(n)s gagal: %(w)s', n=names(notes), w=bad[0].format_failure_reason() if bad[0].failure_type else _('dibatalkan')))
            elif waiting:
                run._revive()
                run._progress('queued', _('Email ke %s menunggu dikirim', names(waiting)))
            else:
                run._revive()
                run._progress('done', _('Email dikirim ke %s', names(notes - bad)) + (_('; gagal ke %s', names(bad)) if bad else ''))

    # ------------------------------------------------------------------ membaca hasil di luar transaksi pengirimnya
    def _pull(self):
        """Tiap catatan dijaga sendiri: gangguan di Insights tidak boleh menggagalkan layar, antrean, atau catatan lain. Yang terlewat dibaca lagi berikutnya."""
        super()._pull()
        for run in self.sudo():
            try:
                with self.env.cr.savepoint():
                    if run.mail_message_id:
                        run._sync_mail()
                    elif run.state in BUSY:
                        run.wa_log_ids.sorted('id')[-1:]._insight_sync()
            except Exception:  # noqa: BLE001
                _logger.warning('Hasil kirim untuk tindakan Insights %s belum terbaca', run.id, exc_info=True)

    @api.model
    def _cron_pull(self):
        self.sudo().search([('write_date', '>', fields.Datetime.now() - timedelta(days=14)), '|', ('mail_message_id', '!=', False), '&', ('state', 'in', BUSY), ('wa_log_ids', '!=', False)], limit=1000)._pull()

    @api.model
    def _pull_soon(self, messages):
        """Dipanggil dari dalam pengiriman email: hanya menitipkan panggilan, tidak menulis catatan apa pun, supaya email yang sudah keluar tidak pernah dikirim ulang."""
        if messages and self.sudo().search_count([('mail_message_id', 'in', messages)], limit=1):
            cron = self.env.ref('clickerp_roles.ir_cron_insight_results', raise_if_not_found=False)
            if cron:
                cron.sudo()._trigger()


# ---------------------------------------------------------------------- WhatsApp
class WaComposer(models.TransientModel):
    _inherit = 'clickerp.wa.composer'

    insight_run_id = fields.Many2one(RUN, readonly=True, ondelete='set null')

    def _insight_run(self):
        """Nomor catatannya bisa ditulis dari luar, jadi pemilik dan dokumennya selalu dicocokkan."""
        self.ensure_one()
        return self.env[RUN]._claim(self.sudo().insight_run_id.id, self.res_model, self.res_id)

    def action_send(self):
        run = self._insight_run()
        repeated = self.env['clickerp.wa.dispatch.log'].sudo().with_context(active_test=False).search_count([('idempotency_key', '=', self.request_key)], limit=1)
        reason = run.with_env(self.env)._stale() if run and not repeated else False
        if reason:
            return refuse(self.env, reason)
        res = super().action_send()
        if run and isinstance(res, dict) and (res.get('params') or {}).get('next', {}).get('tag') == 'soft_reload':
            # Tutup layarnya saja. Memuat ulang seluruh halaman menutup panel rekomendasi yang sedang dibaca; panel itu membaca hasilnya sendiri.
            res['params']['next'] = {'type': 'ir.actions.act_window_close'}
        return res

    def _deliver(self, state, extra=None):
        extra = dict(extra or {})
        run = self._insight_run() if not extra.get('parent') else None
        if run:
            extra['extra'] = {**(extra.get('extra') or {}), 'insight_run_id': run.id}
        log = super()._deliver(state, extra)
        log._insight_follow()
        return log


class WaDispatchLog(models.Model):
    _inherit = 'clickerp.wa.dispatch.log'

    insight_run_id = fields.Many2one(RUN, 'Dari Rekomendasi', readonly=True, index='btree_not_null', ondelete='set null')

    def _follow(self, vals):
        res = super()._follow(vals)
        if {'state', 'awaiting_approval'} & set(vals):
            self._insight_follow()
        return res

    def _insight_follow(self):
        """Gangguan di Insights tidak boleh menghentikan antrean WhatsApp. Yang terlewat dibaca lagi oleh penjadwal."""
        for log in self.sudo().filtered('insight_run_id'):
            try:
                with self.env.cr.savepoint():
                    log._insight_sync()
            except Exception:  # noqa: BLE001
                _logger.warning('Status WhatsApp %s belum tercatat di Insights', log.id, exc_info=True)

    def _insight_sync(self):
        """Terkirim baru dikatakan setelah OmniCRM mengabarkannya."""
        for log in self.sudo().filtered('insight_run_id'):
            _, phone, run = log.env._, log.recipient_phone_e164, log.insight_run_id
            queued = _('Dijadwalkan %s', local(log.env, log.scheduled_at)) if log.scheduled_at else _('Menunggu dikirim ke OmniCRM')
            state, text = {
                'dry_run': ('prepared', _('Uji coba dicatat, tidak dikirim ke pelanggan')), 'queued': ('queued', queued),
                'needs_contact': ('queued', _('Perlu pilih kontak di riwayat WhatsApp')),
                'accepted': ('running', _('Menunggu persetujuan supervisor OmniCRM') if log.awaiting_approval else _('Diterima OmniCRM, belum terkirim')),
                'sent': ('done', _('Terkirim ke %s', phone)), 'delivered': ('done', _('Sampai di %s', phone)), 'read': ('done', _('Dibaca di %s', phone)),
                'failed': ('failed', log.error_message or log.error_code), 'cancelled': ('cancelled', log.error_message)}[log.state]
            if log.state == 'accepted' and not log.awaiting_approval and log.create_date < fields.Datetime.now() - timedelta(days=SILENT):
                state, text = 'failed', _('Tidak ada kepastian dari OmniCRM selama %s hari. Periksa percakapannya sebelum mengirim lagi.', SILENT)
            if state in ('queued', 'running', 'done'):
                run._revive()
            run._progress(state, text)


# ---------------------------------------------------------------------- email
class MailComposer(models.TransientModel):
    _inherit = 'mail.compose.message'

    def _insight_run(self):
        """Hanya untuk satu dokumen. Mengirim massal tidak pernah berasal dari satu rekomendasi."""
        run_id = self.env.context.get('insight_run_id')
        if not run_id or len(self) != 1 or self.composition_mode != 'comment' or not self.model:
            return self.env[RUN].sudo().browse()
        res_ids = self._evaluate_res_ids()
        return self.env[RUN]._claim(run_id, self.model, res_ids[0]) if len(res_ids) == 1 else self.env[RUN].sudo().browse()

    def action_send_mail(self):
        run = self._insight_run()
        reason = run.with_env(self.env)._stale() if run else False
        return refuse(self.env, reason) if reason else super().action_send_mail()

    def _action_send_mail(self, auto_commit=False):
        run = self._insight_run()
        mails, messages = super()._action_send_mail(auto_commit=auto_commit)
        if run and messages:
            run._link_mail(messages[:1])
        return mails, messages

    def action_schedule_message(self):
        run = self._insight_run()
        reason = run.with_env(self.env)._stale() if run else False
        if reason:
            return refuse(self.env, reason)
        res = super().action_schedule_message()
        if run:
            run._progress('queued', self.env._('Email dijadwalkan'))
        return res


class ScheduledMessage(models.Model):
    _inherit = 'mail.scheduled.message'

    def _insight_run(self):
        self.ensure_one()
        return self.with_user(self.sudo().create_uid).env[RUN]._claim((self.sudo().send_context or {}).get('insight_run_id'), self.model, self.res_id)

    def _message_created_hook(self, message):
        res = super()._message_created_hook(message)
        run = self._insight_run()
        if run:
            run._link_mail(message)
        return res

    def unlink(self):
        """Sesudah terkirim barisnya memang dihapus. Yang dihapus tanpa pesan berarti batal atau gagal dibuat."""
        runs = self.env[RUN].sudo().browse()
        for item in self:
            runs |= item._insight_run().filtered(lambda r: r.state == 'queued' and not r.mail_message_id)
        res = super().unlink()
        runs._progress('cancelled', self.env._('Email terjadwal tidak jadi dikirim'))
        return res


class ResPartner(models.Model):
    _inherit = 'res.partner'

    followup_reminded_at = fields.Datetime('Pengingat Otomatis Terakhir', readonly=True, copy=False, company_dependent=True, help='Email pengingat terakhir dari Tindak Lanjut Faktur, per perusahaan.')
    followup_mail_ref = fields.Integer('Email Pengingat Terakhir', readonly=True, copy=False, company_dependent=True)

    def _clickerp_execute_level(self, level, invoices):
        Mail = self.env['mail.mail'].sudo()
        domain = [('model', '=', 'res.partner'), ('res_id', '=', self.id), ('recipient_ids', 'in', self.ids)]
        before = Mail.search(domain, limit=1, order='id desc').id
        res = super()._clickerp_execute_level(level, invoices)
        mail = Mail.search([*domain, ('id', '>', before or 0)], limit=1, order='id') if level.send_email and self.email else None
        if mail:
            self.sudo().write({'followup_reminded_at': fields.Datetime.now(), 'followup_mail_ref': mail.id})
        return res

    def _followup_reminder(self):
        """Waktu pengingat otomatis terakhir, kecuali emailnya gagal atau dibatalkan. Email yang terkirim dihapus dari antrean, jadi yang tidak ada lagi dianggap terkirim."""
        self.ensure_one()
        mail = self.env['mail.mail'].sudo().browse(self.followup_mail_ref or 0).exists()
        return False if mail.state in ('exception', 'cancel') else self.followup_reminded_at


class FollowupSend(models.TransientModel):
    _inherit = 'clickerp.followup.send'

    def action_send(self):
        self.ensure_one()
        Message, run = self.env['mail.message'].sudo(), self.env[RUN]._claim_partner(self.env.context.get('insight_run_id'), self.partner_id)
        reason = run.with_env(self.env)._stale() if run else False
        if reason:
            return refuse(self.env, reason)
        domain = [('model', '=', 'res.partner'), ('res_id', '=', self.partner_id.id)]
        before = Message.search(domain, limit=1, order='id desc').id
        res = super().action_send()
        message = Message.search([*domain, ('id', '>', before or 0), ('subject', '=', self.subject), ('author_id', '=', self.env.user.partner_id.id)], limit=1, order='id') if run else None
        if message:
            run._link_mail(message)
        return res


class MailMail(models.Model):
    _inherit = 'mail.mail'

    def _postprocess_sent_message(self, *args, **kwargs):
        messages = self.mail_message_id.ids
        res = super()._postprocess_sent_message(*args, **kwargs)
        self.env[RUN]._pull_soon(messages)
        return res


class MailNotification(models.Model):
    _inherit = 'mail.notification'

    def write(self, vals):
        """Kabar di luar pengiriman biasa: email yang memantul, dibatalkan, atau dicoba lagi."""
        res = super().write(vals)
        if vals.get('notification_status') in ('bounce', 'canceled', 'ready'):
            self.env[RUN]._pull_soon(self.sudo().mail_message_id.ids)
        return res
