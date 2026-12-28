"""Kode verifikasi sekali pakai. Yang tersimpan hanya sidiknya, dan sidik itu mengikat isi pengajuannya: nominal atau rekening berubah, kodenya tidak berlaku."""
import hmac
import logging
import secrets
import smtplib
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import html2plaintext

from odoo.addons.base.models.ir_mail_server import MailDeliveryException

from .crypt import box

_logger = logging.getLogger(__name__)
GAP = 60                # detik antar kiriman
LOCK = 3600             # detik terkunci setelah terlalu sering salah
PER_ADDRESS = 30        # kiriman per jam dari satu alamat jaringan


class RefundChallenge(models.Model):
    _name = 'clickerp.refund.challenge'
    _description = 'Kode Verifikasi'
    _order = 'id desc'

    request_id = fields.Many2one('clickerp.refund.request', required=True, ondelete='cascade', index=True)
    contact_id = fields.Many2one('clickerp.refund.contact', required=True, ondelete='cascade', index=True)
    spent = fields.Boolean(default=False, required=True, help='Sudah dipakai, digantikan kode baru, atau gugur karena isinya berubah.')
    code_print = fields.Char()
    expires_at = fields.Datetime(required=True)

    _one_active = models.UniqueIndex("(request_id) WHERE NOT spent", 'Hanya satu kode yang berlaku.')

    def _print(self, code):
        self.ensure_one()
        return box.fingerprint(f'{self.id}:{self.contact_id.email}:{self.request_id._digest()}:{code}', 'otp')

    @api.model
    def _issue(self, request, address):
        """Kirim kode baru. → '' bila terkirim, atau penjelasan untuk pelanggan."""
        _, Throttle, contact, company = self.env._, self.env['clickerp.refund.throttle'].sudo(), request.contact_id, request.company_id
        now, last = fields.Datetime.now(), self.search([('contact_id', '=', contact.id)], limit=1)
        if last and last.create_date > now - timedelta(seconds=GAP):
            return _('Kodenya baru saja dikirim. Tunggu satu menit sebelum meminta lagi.')
        if (Throttle._touch(f'send-ip:{box.fingerprint(address or "-", "ip")}', 3600) > PER_ADDRESS or Throttle._touch(f'send-hour:{contact.id}', 3600) > company.money_otp_hour
                or Throttle._touch(f'send-day:{contact.id}', 86400) > company.money_otp_day):
            return _('Permintaan kode sudah terlalu banyak. Coba lagi nanti.')
        self.search([('request_id', '=', request.id), ('spent', '=', False)]).spent = True
        self.env.flush_all()
        challenge, code = self.create({'request_id': request.id, 'contact_id': contact.id, 'expires_at': now + timedelta(minutes=company.money_otp_minutes)}), f'{secrets.randbelow(10 ** 6):06d}'
        challenge.code_print = challenge._print(code)
        try:
            challenge._deliver(code)
        except (MailDeliveryException, UserError, smtplib.SMTPException, OSError) as error:
            _logger.warning('Kode verifikasi %s tidak terkirim: %s', request.name, type(error).__name__)
            challenge.spent = True
            request._event('otp_unsent', _('Email tidak terkirim'))
            return _('Kodenya belum bisa dikirim. Coba lagi beberapa menit lagi, atau hubungi kami.')
        request._event('otp_sent', contact._masked())
        return ''

    def _deliver(self, code):
        """Langsung lewat server email, tanpa antrean dan tanpa catatan pesan, supaya kodenya tidak pernah tersimpan di database."""
        self.ensure_one()
        template, Server = self.env.ref('clickerp_money_control.mail_template_code').with_context(code=code), self.env['ir.mail_server']
        subject, body = (template._render_field(name, self.ids)[self.id] for name in ('subject', 'body_html'))
        sender = self.request_id.company_id.email_formatted or Server._get_default_from_address()
        if not sender:
            raise UserError(self.env._('Email perusahaan belum diisi.'))
        Server.send_email(Server._build_email__(sender, [self.contact_id.email], subject, str(body), subtype='html', body_alternative=html2plaintext(body)))

    @api.model
    def _check(self, request, code):
        """→ '' bila kodenya benar. Percobaannya dihitung sebelum dibandingkan dan tidak kembali ke nol saat kodenya dikirim ulang."""
        _, Throttle, company = self.env._, self.env['clickerp.refund.throttle'].sudo(), request.company_id
        key, code = f'otp-fail:{request.contact_id.id}', ''.join((code or '').split())
        tries = Throttle._touch(key, LOCK)
        if tries > company.money_otp_tries:
            if tries == company.money_otp_tries + 1:
                request._event('otp_locked', _('%s kali salah', company.money_otp_tries))
            return _('Kodenya terlalu sering salah. Demi keamanan, coba lagi %s menit lagi.', LOCK // 60)
        challenge = self.search([('request_id', '=', request.id), ('spent', '=', False)], limit=1)
        good = (challenge and challenge.expires_at > fields.Datetime.now() and challenge.contact_id.state == 'active' and
                hmac.compare_digest(challenge.code_print or '', challenge._print(code)))
        if not good:
            request._event('otp_failed', _('Percobaan ke-%s', tries))
            return _('Kodenya salah atau sudah tidak berlaku. Periksa email terakhir, atau minta kode baru.')
        Throttle._clear(key)
        challenge.spent = True
        return ''
