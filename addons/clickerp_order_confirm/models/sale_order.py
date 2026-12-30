"""Pesanan baru dapat dikonfirmasi setelah pelanggan menyatakan datanya benar.

Yang ditahan hanya tombol Konfirmasi oleh pengguna. Proses sistem (langganan, pembayaran, tanda tangan pelanggan di portal) tidak ditahan di sini;
pelanggan di portal disaring lebih awal, lewat tombol tanda tangan yang baru muncul setelah petugas memeriksa."""
import hashlib
import json
import re

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_repr, format_amount

from odoo.addons.clickerp_guide.navigation import guide_error, guide_toast
from odoo.addons.clickerp_pi_core.models.util import internal

from .confirmation import ACTIVE, VALID

SHIPPING = re.compile(r'\b(ongkir|ongkos kirim|biaya (?:peng)?kirim(?:an)?|jasa pengiriman|shipping|freight)\b', re.I)
WATCHED = {'state', 'partner_id', 'partner_shipping_id', 'expedition_id', 'currency_id', 'order_line'}
WATCHED_LINE = {'product_id', 'product_uom_qty', 'product_uom_id', 'price_unit', 'discount', 'tax_ids'}


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    expedition_id = fields.Many2one('clickerp.expedition', 'Ekspedisi', compute='_compute_expedition_id', store=True, readonly=False, precompute=True,
                                    ondelete='restrict', help='Terisi dari pesanan terakhir pelanggan ini. Ikut disebut di Konfirmasi Order.')
    order_confirm_ids = fields.One2many('clickerp.order.confirmation', 'order_id', 'Riwayat Konfirmasi', readonly=True)
    order_confirm_id = fields.Many2one('clickerp.order.confirmation', 'Konfirmasi Order', readonly=True, copy=False, ondelete='set null', index='btree_not_null')
    order_confirm_state = fields.Selection(string='Status Konfirmasi Order', related='order_confirm_id.state', related_sudo=True)
    order_confirm_note = fields.Text(related='order_confirm_id.note', related_sudo=True)
    order_confirm_problem = fields.Char(related='order_confirm_id.problem', related_sudo=True)
    order_confirm_replied = fields.Datetime(related='order_confirm_id.replied_at', related_sudo=True)
    order_confirm_hold = fields.Boolean('Menunggu Konfirmasi Pelanggan', compute='_compute_order_confirm', compute_sudo=False)
    order_confirm_handler = fields.Boolean(compute='_compute_order_confirm', compute_sudo=False)
    order_confirm_bypasser = fields.Boolean(compute='_compute_order_confirm', compute_sudo=False)

    # ------------------------------------------------------------------ isian yang terisi sendiri
    @api.depends('partner_id')
    def _compute_expedition_id(self):
        for order in self:
            if order.expedition_id or not order.partner_id or order.state not in ('draft', 'sent', False):
                order.expedition_id = order.expedition_id
                continue
            last = self.sudo().search([('partner_id', '=', order.partner_id._origin.id), ('expedition_id', '!=', False), ('id', '!=', order._origin.id),
                                       ('company_id', '=', (order.company_id or self.env.company).id)], order='id desc', limit=1)
            order.expedition_id = last.expedition_id.filtered('active')

    # ------------------------------------------------------------------ perlu atau tidak
    def _order_confirm_needed(self):
        """Pesanan ini wajib disetujui pelanggan menurut pengaturan perusahaan."""
        self.ensure_one()
        order = self.sudo()
        company = order.company_id or self.env.company
        control = self.env['clickerp.sale.control']._for(company)
        if not control or control.confirm_mode == 'off' or order.state not in ('draft', 'sent'):
            return False
        if order.partner_id.commercial_partner_id.with_company(company).order_confirm_exempt or order._quote_from_finished_work():
            return False
        if control.confirm_skip_with_po and (order.client_order_ref or '').strip():
            return False
        if control.confirm_mode == 'above':
            day = fields.Date.to_date(order.date_order) or fields.Date.context_today(self)
            total = order.currency_id._convert(order.amount_total, company.currency_id, company, day)
            return company.currency_id.compare_amounts(total, control.confirm_min_amount) > 0
        return True

    def _order_confirm_current(self):
        """Konfirmasi yang masih berlaku untuk isi pesanan sekarang."""
        self.ensure_one()
        current = self.sudo().order_confirm_id
        return current if current.state in ACTIVE else current.browse()

    def _order_confirm_valid(self):
        current = self._order_confirm_current()
        return current.state in VALID and current.fingerprint == self._order_confirm_fingerprint()

    def _order_confirm_fingerprint(self):
        """Sidik dari yang dibaca pelanggan: barang, jumlah, harga, tujuan, dan ekspedisi."""
        self.ensure_one()
        order = self.sudo()
        lines = [[l.product_id.id, float_repr(l.product_uom_qty, 4), l.product_uom_id.id, float_repr(l.price_unit, 4), float_repr(l.discount, 4), sorted(l.tax_ids.ids)]
                 for l in order.order_line.filtered(lambda l: not l.display_type and not l.is_downpayment)]
        content = [order.partner_id.id, order.partner_shipping_id.id, order.expedition_id.id, order.currency_id.id, float_repr(order.amount_total, 4), lines]
        return hashlib.sha256(json.dumps(content).encode()).hexdigest()

    @api.depends_context('uid')
    @api.depends('state', 'amount_total', 'client_order_ref', 'partner_id', 'partner_shipping_id', 'expedition_id', 'order_confirm_id.state', 'company_id')
    def _compute_order_confirm(self):
        Control, user = self.env['clickerp.sale.control'], self.env.user
        for order in self:
            company = order.company_id or self.env.company
            order.order_confirm_hold = order._order_confirm_needed() and not order._order_confirm_valid()
            order.order_confirm_handler = Control._confirm_is_handler(user, company)
            order.order_confirm_bypasser = user in Control._for(company).confirm_bypass_ids

    # ------------------------------------------------------------------ gerbang
    def _order_confirm_message(self):
        """Alasan pesanan belum boleh dikonfirmasi; kosong bila boleh."""
        self.ensure_one()
        if not self._order_confirm_needed() or self._order_confirm_valid():
            return False
        state = self._order_confirm_current().state
        if state == 'requested':
            return self.env._('Konfirmasi Order belum dikirim ke pelanggan. Petugas perlu klik “Kirim Konfirmasi Order” dulu.')
        if state == 'sent':
            return self.env._('Pelanggan belum menjawab Konfirmasi Order. Catat jawabannya dulu dengan “Pelanggan Setuju”.')
        return self.env._('Pesanan ini belum disetujui pelanggan. Klik “Minta Penagihan” supaya petugas mengirim Konfirmasi Order.')

    def action_confirm(self):
        if not self.env.su:
            for order in self:
                message = order._order_confirm_message()
                if message:
                    raise UserError(f'{order.name}: {message}' if len(self) > 1 else message)
        else:
            self._order_confirm_from_customer()
        return super().action_confirm()

    def _quote_confirm_as(self):
        """Petugas Keuangan boleh menyelesaikan pesanan yang sudah disetujui pelanggan tanpa diberi hak penuh Penjualan (misalnya program loyalitas).
        Dipanggil setelah semua penahan diperiksa atas nama petugas itu sendiri."""
        orders = super()._quote_confirm_as()
        if self.env.su or not all(order.order_confirm_handler and order._order_confirm_current().state in VALID for order in self):
            return orders
        self.check_access('write')
        if hasattr(self, '_duplicate_hold'):   # penahan di modul lain yang mungkin baru berjalan sesudah ini
            self._duplicate_hold()
        return orders.sudo()

    def _order_confirm_from_customer(self):
        """Pelanggan menandatangani atau membayar sendiri: itu jawabannya, jadi petugas tidak perlu mencatat lagi."""
        for order in self.filtered(lambda o: o.state in ('draft', 'sent') and o._order_confirm_needed() and not o._order_confirm_valid()):
            via = 'portal' if order.signature else 'payment' if order.transaction_ids.filtered(lambda t: t.state in ('authorized', 'done')) else False
            if via:
                current = order._order_confirm_current() or order._order_confirm_create()
                current._set(fingerprint=order._order_confirm_fingerprint(), amount_total=order.amount_total, revision=order.quote_revision)
                current._answer('confirmed', via)

    # ------------------------------------------------------------------ portal
    def _order_confirm_portal_wait(self):
        """Pelanggan sudah dapat membaca penawarannya, tetapi menyetujuinya menunggu pemeriksaan petugas."""
        self.ensure_one()
        if not self._order_confirm_needed():
            return False
        control = self.env['clickerp.sale.control']._for(self.company_id)
        return control.confirm_portal == 'checked' and self._order_confirm_current().state not in ('sent', *VALID)

    def _has_to_be_signed(self):
        return super()._has_to_be_signed() and not self._order_confirm_portal_wait()

    def _has_to_be_paid(self):
        return super()._has_to_be_paid() and not self._order_confirm_portal_wait()

    # ------------------------------------------------------------------ isi berubah
    def write(self, vals):
        result = super().write(vals)
        if WATCHED & set(vals):
            self._order_confirm_sync()
        return result

    def _order_confirm_sync(self):
        """Kembali ke draf atau batal: konfirmasinya gugur. Isinya berubah padahal pelanggan sudah menerimanya: diminta ulang ke petugas."""
        for order in self.sudo().filtered('order_confirm_id'):
            current = order._order_confirm_current()
            if not current:
                continue
            if order.state == 'sale':
                if current.state not in VALID:   # misalnya kewajibannya dimatikan di tengah jalan
                    current._void(self.env._('Pesanan sudah dikonfirmasi tanpa menunggu jawaban.'))
            elif order.state != 'sent':
                current._void(self.env._('Penawaran direvisi atau dibatalkan.'))
            elif current.state in VALID and current.fingerprint != order._order_confirm_fingerprint():
                current._void(self.env._('Isi pesanan berubah setelah disetujui.'))
                order._order_confirm_create()
                order.message_post(body=self.env._('Isi pesanan berubah setelah disetujui pelanggan, jadi Konfirmasi Order perlu dikirim ulang.'))

    def _order_confirm_create(self):
        self.ensure_one()
        order = self.sudo()
        record = internal(self.env['clickerp.order.confirmation'].sudo()).create({
            'order_id': order.id, 'company_id': order.company_id.id, 'currency_id': order.currency_id.id, 'partner_id': order.partner_id.id, 'user_id': order.user_id.id,
            'revision': order.quote_revision, 'amount_total': order.amount_total, 'requested_by': self.env.uid, 'requested_at': fields.Datetime.now()})
        order.order_confirm_id = record
        handlers = self.env['clickerp.sale.control']._confirm_handlers(order.company_id)
        record._remind(handlers - self.env.user if len(handlers) > 1 else handlers, self.env._('Periksa pesanan, lalu kirim Konfirmasi Order'))
        return record

    # ------------------------------------------------------------------ tombol
    def _order_confirm_check_handler(self):
        self.ensure_one()
        self.check_access('read')
        if not self.env['clickerp.sale.control']._confirm_is_handler(self.env.user, self.company_id):
            raise guide_error(self.env, self.env._('Hanya petugas Konfirmasi Order yang dapat melakukan ini. Petugasnya diatur di Penjualan ▸ Konfigurasi ▸ Kendali Penjualan.'),
                              'clickerp_sale_control.action_control_current', self.env._('Buka Kendali Penjualan'), record=self, kind=AccessError)

    def action_order_confirm_request(self):
        """Minta Penagihan: sales menyatakan pelanggan jadi memesan. Draf ditandai terkirim supaya isinya terkunci sejak diperiksa."""
        self.ensure_one()
        self.check_access('write')
        if self.state not in ('draft', 'sent'):
            raise UserError(self.env._('Penagihan diminta dari penawaran yang belum dikonfirmasi.'))
        if not self.order_line.filtered(lambda l: not l.display_type):
            raise UserError(self.env._('Penawaran ini belum punya produk.'))
        self.env.cr.execute('SELECT id FROM sale_order WHERE id = %s FOR UPDATE', [self.id])
        if self._order_confirm_current():
            raise UserError(self.env._('Konfirmasi Order untuk pesanan ini sudah diminta.'))
        if self.state == 'draft':
            self.action_quotation_sent()
        record = self._order_confirm_create()
        self.message_post(body=self.env._('Meminta penagihan. Petugas memeriksa pesanan lalu mengirim Konfirmasi Order ke pelanggan.'))
        if self.env['clickerp.sale.control']._confirm_is_handler(self.env.user, self.company_id):
            return self.action_order_confirm_send()
        names = ', '.join(self.env['clickerp.sale.control']._confirm_handlers(record.company_id).mapped('name')[:3])
        reload = {'type': 'ir.actions.client', 'tag': 'soft_reload'}
        if not names:
            return guide_toast(self.env, self.env._('Permintaan tercatat, tetapi belum ada petugasnya. Administrator memilihnya di Penjualan ▸ Konfigurasi ▸ Kendali Penjualan.'),
                               'clickerp_sale_control.action_control_current', self.env._('Buka Kendali Penjualan'), type='warning', next=reload)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'success', 'message': self.env._('Permintaan masuk ke %s.', names), 'next': reload}}

    def action_order_confirm_send(self):
        self._order_confirm_check_handler()
        if self.state != 'sent':
            raise UserError(self.env._('Penawaran ini masih draf atau sudah selesai. Sales perlu klik “Minta Penagihan” dulu.'))
        return self.env['clickerp.order.confirm.send']._open(self)

    def action_order_confirm_yes(self):
        """Pelanggan Setuju. Isi yang ia setujui harus sama dengan isi pesanan sekarang."""
        self._order_confirm_check_handler()
        current = self._order_confirm_current()
        if current.state != 'sent':
            raise UserError(self.env._('Tidak ada Konfirmasi Order yang sedang menunggu jawaban.'))
        if current.fingerprint != self._order_confirm_fingerprint():
            raise UserError(self.env._('Isi pesanan sudah berbeda dari yang dikirim ke pelanggan. Klik “Kirim Ulang Konfirmasi” dulu.'))
        current._answer('confirmed')
        self.sudo().message_post(body=self.env._('Pelanggan menyetujui Konfirmasi Order. Dicatat oleh %s.', self.env.user.name), author_id=self.env.user.partner_id.id)
        if self.env['clickerp.sale.control']._for(self.company_id).confirm_auto:
            return self.action_confirm()
        return True

    def action_order_confirm_no(self):
        self._order_confirm_check_handler()
        return self.env['clickerp.order.confirm.answer']._open(self, 'revision')

    def action_order_confirm_bypass(self):
        self.ensure_one()
        return self.env['clickerp.order.confirm.answer']._open(self, 'bypassed')

    def _order_confirm_revision(self, note):
        self._order_confirm_check_handler()
        current = self._order_confirm_current()
        if current.state != 'sent':
            raise UserError(self.env._('Tidak ada Konfirmasi Order yang sedang menunggu jawaban.'))
        current._answer('revision', note=note)
        if self.user_id:
            current._remind(self.user_id, self.env._('Pelanggan minta pesanan direvisi'), note)
        self.sudo().message_post(body=self.env._('Pelanggan minta direvisi: %s', note), author_id=self.env.user.partner_id.id)

    def _order_confirm_bypass(self, reason):
        self.ensure_one()
        self.check_access('write')
        if self.env.user not in self.env['clickerp.sale.control']._for(self.company_id).confirm_bypass_ids:
            raise AccessError(self.env._('Anda tidak termasuk yang boleh melewati Konfirmasi Order.'))
        current = self._order_confirm_current() or self._order_confirm_create()
        current._set(fingerprint=self._order_confirm_fingerprint(), amount_total=self.amount_total, revision=self.quote_revision)
        current._answer('bypassed', note=reason)
        self.message_post(body=self.env._('Konfirmasi Order dilewati. Alasan: %s', reason))
        return self.action_confirm()

    # ------------------------------------------------------------------ balasan email
    def _message_post_after_hook(self, message):
        result = super()._message_post_after_hook(message)
        if message.message_type == 'email' and len(self) == 1 and not message.author_id.sudo().user_ids.filtered(lambda u: not u.share):
            self.sudo().order_confirm_id._note_reply()
        return result

    # ------------------------------------------------------------------ isi pesan
    def _order_confirm_variables(self):
        """Data pesanan yang dulu diketik ulang satu per satu."""
        self.ensure_one()
        order, _ = self.sudo(), self.env._
        now = fields.Datetime.context_timestamp(self.with_context(tz=self.env.user.tz or 'Asia/Jakarta'), fields.Datetime.now())
        greeting = _('Selamat pagi') if now.hour < 11 else _('Selamat siang') if now.hour < 15 else _('Selamat sore') if now.hour < 18 else _('Selamat malam')
        lines = order.order_line.filtered(lambda l: l.product_id and not l.display_type and not l.is_downpayment)
        shipping = lines.filtered(lambda l: l.product_id.type == 'service' and SHIPPING.search(l.product_id.name or ''))
        rows = []
        for line in lines - shipping:
            quantity = f'{line.product_uom_qty:.2f}'.rstrip('0').rstrip('.')
            name = ' '.join(dict.fromkeys(filter(None, (line.product_id.default_code, line.product_id.name))))
            status = f' · {line.quote_stock_status}' if line.quote_stock_status else ''
            rows.append(f'- {name} ({quantity} {line.product_uom_id.name}){status}')
        notes = [_('sudah termasuk biaya kirim')] if shipping else []
        notes.append(_('sudah termasuk pajak') if order.currency_id.compare_amounts(order.amount_tax, 0) > 0 else _('non-PPN'))
        address = order.partner_shipping_id or order.partner_id
        city = ' '.join(filter(None, (address.city, address.state_id.name, address.zip)))
        head = [address.commercial_partner_id.name, address.name if address.name != address.commercial_partner_id.name else '']
        where = [address.street, address.street2, city, _('Telp. %s', address.phone) if address.phone else '']
        return {
            'salam': greeting, 'rincian': '\n'.join(rows), 'ekspedisi': order.expedition_id.name or '',
            'total_lengkap': f"{format_amount(self.env, order.amount_total, order.currency_id)} ({_(' dan ').join(notes)})".replace('\xa0', ' '),
            'alamat_kirim': '\n'.join(filter(None, head + where)) if any((address.street, address.city)) else '',
        }

    def _order_confirm_checks(self):
        """Yang perlu dilihat petugas sebelum mengirim. Hanya peringatan; petugas yang memutuskan."""
        self.ensure_one()
        order, _ = self.sudo(), self.env._
        address = order.partner_shipping_id or order.partner_id
        lines = order.order_line.filtered(lambda l: l.product_id and not l.display_type and not l.is_downpayment)
        out = []
        if not order.expedition_id:
            out.append(_('Ekspedisi belum dipilih di pesanan.'))
        if not address.street:
            out.append(_('Alamat pengiriman belum lengkap di kontak pelanggan.'))
        if not address.phone and not order.partner_id.phone:
            out.append(_('Nomor telepon penerima kosong.'))
        if lines.filtered(lambda l: l.product_id.type != 'service') and not lines.filtered(lambda l: SHIPPING.search(l.product_id.name or '')):
            out.append(_('Tidak ada baris biaya kirim, jadi pesan tidak menyebutkannya.'))
        if order.validity_date and order.validity_date < fields.Date.context_today(self):
            out.append(_('Masa berlaku penawaran sudah lewat.'))
        if order.quote_stock_notice:
            out.append(_('Stok berubah sejak penawaran ini terkirim. %s', order.quote_stock_notice))
        empty = lines.filtered(lambda l: order.currency_id.is_zero(l.price_unit))
        if empty:
            out.append(_('Harga nol: %s.', ', '.join(empty.product_id.mapped('name')[:3])))
        return out


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.order_id._order_confirm_sync()
        return lines

    def write(self, vals):
        result = super().write(vals)
        if WATCHED_LINE & set(vals):
            self.order_id._order_confirm_sync()
        return result

    def unlink(self):
        orders = self.order_id
        result = super().unlink()
        orders.exists()._order_confirm_sync()
        return result
