"""Jendela “Kirim Konfirmasi Order”: petugas melihat datanya sekali, memilih jalurnya, lalu mengirim.

Penentuan nomor WhatsApp, aturan STOP, dan jam kerja tetap milik modul WhatsApp; di sini hanya dipakai, tidak disalin."""
from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import email_normalize

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_wa_hub.lib import text

from ..models.confirmation import SELF, SENT_VIA

INTENT = 'order_confirm'


class OrderConfirmSend(models.TransientModel):
    _name = 'clickerp.order.confirm.send'
    _description = 'Kirim Konfirmasi Order'

    order_id = fields.Many2one('sale.order', 'Pesanan', required=True, readonly=True, ondelete='cascade')
    partner_id = fields.Many2one(related='order_id.partner_id')
    channel = fields.Selection(SENT_VIA, 'Kirim Lewat', required=True, default='whatsapp')
    phone = fields.Char('Nomor WhatsApp')
    inbox_id = fields.Many2one('clickerp.wa.inbox', 'Dari Nomor', domain="[('id', 'in', inbox_ids)]")
    inbox_ids = fields.Many2many('clickerp.wa.inbox', readonly=True)
    email = fields.Char('Alamat Email', readonly=True)
    subject = fields.Char('Judul Email')
    include_link = fields.Boolean('Sertakan Tautan Portal', help='Pelanggan dapat membaca pesanannya dan menandatangani sendiri. Bila ia tanda tangan, pesanan langsung terkonfirmasi.')
    link_available = fields.Boolean(readonly=True)
    body = fields.Text('Isi Pesan')
    rendered_body = fields.Text(readonly=True)
    checks = fields.Text('Periksa Dulu', readonly=True)
    wa_problem = fields.Text(readonly=True)
    wa_dry_run = fields.Boolean(readonly=True)
    email_problem = fields.Text(readonly=True)

    # ------------------------------------------------------------------ buka
    @api.model
    def _template(self):
        return self.env.ref('clickerp_order_confirm.template_order_confirm').sudo()

    @api.model
    def _open(self, order):
        control = self.env['clickerp.sale.control']._for(order.company_id)
        link = bool(self.env['clickerp.wa.config']._public_url()) and bool(order.require_signature)
        wizard = self.create({'order_id': order.id, 'channel': control.confirm_channel or 'whatsapp', 'include_link': link, 'link_available': link,
                              'email': order.partner_id.email or False, 'subject': self.env._('Konfirmasi Pesanan %s', order.name),
                              'checks': '\n'.join(order._order_confirm_checks()) or False})
        wizard._fill_body()
        wizard._fill_whatsapp()
        wizard.email_problem = False if email_normalize(order.partner_id.email or '') else self.env._('Alamat email pelanggan belum diisi atau tidak sah di kontaknya.')
        wizard.channel = wizard._first_usable(wizard.channel)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kirim Konfirmasi Order'), 'res_model': self._name, 'res_id': wizard.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def _first_usable(self, wanted):
        """Jalur dari pengaturan bila bisa dipakai, selain itu jalur lain yang bisa."""
        whatsapp, email = not self.wa_problem, not self.email_problem
        usable = {'whatsapp': whatsapp, 'email': email, 'both': whatsapp and email}
        return wanted if usable.get(wanted, True) else next((key for key in ('whatsapp', 'email') if usable[key]), SELF)

    def _fill_body(self):
        template, data = self._template(), self.env['clickerp.wa.adapter']._read(self.order_id.with_context(wa_intent=INTENT))
        body = text.render(template.body, data['variables'], text.pairs(template.optional_fallbacks), self.include_link)[0]
        self.update({'body': body, 'rendered_body': body})

    @api.onchange('include_link')
    def _onchange_include_link(self):
        """Teks yang sudah diubah petugas tidak ditimpa."""
        if (self.body or '') == (self.rendered_body or ''):
            self._fill_body()

    def _composer(self):
        """Pesan WhatsApp yang sama, disiapkan oleh modul WhatsApp."""
        composer = self.env['clickerp.wa.composer']._prepare(self.order_id, self._template(), self.inbox_id or None)
        composer.write({'intent': INTENT, 'include_link': self.include_link, 'include_pdf': False, **({'phone': self.phone} if self.phone else {})})
        composer._rerender()
        if (self.body or '') != (composer.body or ''):
            composer.body = self.body
        return composer

    def _fill_whatsapp(self):
        composer = self._composer()
        state = composer._analyse()
        self.write({'inbox_id': composer.inbox_id.id, 'inbox_ids': [(6, 0, state['candidate_inbox_ids'].ids)], 'phone': composer.phone,
                    'wa_problem': state['lint'], 'wa_dry_run': state['is_dry_run']})

    # ------------------------------------------------------------------ kirim
    def action_send(self):
        self.ensure_one()
        order = self.order_id
        order._order_confirm_check_handler()
        if order.state != 'sent':
            raise UserError(self.env._('Penawaran ini sudah tidak menunggu konfirmasi. Muat ulang halamannya.'))
        if not (self.body or '').strip():
            raise UserError(self.env._('Isi pesan masih kosong.'))
        leftovers = text.raw_placeholders(self.body)
        if leftovers:
            raise UserError(self.env._('Isian ini belum terisi: %s. Lengkapi datanya di pesanan atau ganti teksnya.', ', '.join(dict.fromkeys(leftovers))))
        self.env.cr.execute('SELECT id FROM sale_order WHERE id = %s FOR UPDATE', [order.id])
        values, dry_run = {}, False
        if self.channel in ('whatsapp', 'both'):
            composer = self._composer()
            state = composer._analyse()
            if not state['can_send']:
                raise UserError(self.env._('WhatsApp belum dapat dikirim. %s', state['lint']))
            log = composer._deliver(state)
            dry_run = log.state == 'dry_run'
            values['wa_log_id'] = False if dry_run else log.id
        if self.channel in ('email', 'both'):
            values['mail_message_id'] = self._send_email().id
        if dry_run and self.channel == 'whatsapp':
            return self._notify('warning', self.env._('WhatsApp masih mode Uji Coba: pesan hanya dicatat dan TIDAK dikirim ke pelanggan. Pilih jalur lain, atau minta Pengelola WhatsApp menyalakannya.'))
        current = order._order_confirm_current()
        if not current or current.state != 'requested':   # kirim ulang: yang lama tetap tersimpan sebagai riwayat
            current._void(self.env._('Diganti kiriman baru.'))
            current = order._order_confirm_create()
        channel = 'email' if dry_run else self.channel
        current._mark_sent(channel, self.body.replace(text.LINK_TOKEN, self.env._('[tautan portal]')), **values)
        order.sudo().message_post(body=self.env._('Konfirmasi Order dikirim ke pelanggan (%s).', dict(SENT_VIA)[channel]), author_id=self.env.user.partner_id.id)
        if dry_run:
            return self._notify('warning', self.env._('Email dikirim. WhatsApp masih mode Uji Coba, jadi tidak ikut terkirim.'))
        return self._notify('success', self.env._('Tercatat. Setelah pelanggan menjawab, catat jawabannya di pesanan ini.') if self.channel == SELF
                            else self.env._('Konfirmasi Order dikirim. Anda diingatkan bila pelanggan membalas atau belum menjawab.'))

    def _send_email(self):
        order = self.order_id
        partner = order.partner_id
        if not email_normalize(partner.email or ''):
            raise guide_error(self.env, self.env._('Alamat email pelanggan belum diisi atau tidak sah. Lengkapi di kontaknya, atau pilih jalur lain.'),
                              'base.action_partner_form', self.env._('Buka Kontaknya'), res_id=partner.id, record=order)
        body = str(escape(self.body))
        if text.LINK_TOKEN in body:
            if not self.include_link:
                raise UserError(self.env._('Teks memuat {{tautan}}. Nyalakan “Sertakan Tautan Portal” atau hapus {{tautan}}.'))
            url = self.env['clickerp.wa.config']._public_url() + order.sudo().get_portal_url()
            body = body.replace(text.LINK_TOKEN, '<a href="%s">%s</a>' % (escape(url), escape(self.env._('Buka dan setujui pesanan'))))
        # Tanda bintang adalah penebal di WhatsApp; di email menjadi huruf tebal sungguhan.
        body = '<br/>'.join(self._bold(line) for line in body.splitlines())
        # sudo: petugas Keuangan tidak selalu punya hak menulis di penawaran; haknya sudah diperiksa di action_send.
        return order.sudo().with_context(mail_post_autofollow=False).message_post(
            body=Markup('<p>%s</p>') % Markup(body), subject=self.subject or order.name, partner_ids=partner.ids, message_type='comment', subtype_xmlid='mail.mt_comment',
            author_id=self.env.user.partner_id.id, email_from=self.env.user.email_formatted, email_layout_xmlid='mail.mail_notification_light')

    @staticmethod
    def _bold(line):
        parts = line.split('*')
        return line if len(parts) % 2 == 0 else ''.join(f'<strong>{part}</strong>' if index % 2 else part for index, part in enumerate(parts))

    def _notify(self, kind, message):
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': kind, 'message': message, 'sticky': kind == 'warning', 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}
