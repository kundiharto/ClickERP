"""Panel Klaim di Peringatan Mutu: satu kasus dari barang kembali sampai jawaban pemasok.

Dokumen asal dicari sebagai sistem supaya semua peran melihat langkah yang sama, tanpa harga. Tiap tombol tetap berjalan dengan hak
pemakainya dan hanya membuat draf; validasi transfer dan posting nota kredit dilakukan orang yang berwenang di dokumennya."""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

CLAIM = [('none', 'Belum Diajukan'), ('sent', 'Menunggu Jawaban'), ('accepted', 'Disetujui Pemasok'), ('rejected', 'Ditolak Pemasok'),
         ('skip', 'Tidak Diklaim')]
STOCK, INVOICE, PURCHASE = 'stock.group_stock_user', 'account.group_account_invoice', 'purchase.group_purchase_user'
LINKS = ('customer_return_id', 'customer_refund_id', 'vendor_return_id', 'vendor_refund_id')
SYSTEM = (*LINKS, 'claim_state', 'claim_sent_on', 'claim_answered_on')


class QualityAlert(models.Model):
    _inherit = 'clickerp.quality.alert'

    ticket_id = fields.Many2one('clickerp.helpdesk.ticket', 'Tiket Asal', index='btree_not_null', ondelete='set null', copy=False)
    claim_qty = fields.Float('Jumlah Bermasalah', default=1.0, digits='Product Unit')
    customer_delivery_id = fields.Many2one(
        'stock.picking', 'Pengiriman ke Pelanggan', compute='_compute_customer_delivery_id', store=True, readonly=False, copy=False, index='btree_not_null',
        domain="[('state', '=', 'done'), ('picking_type_code', '=', 'outgoing'), ('move_ids.product_id', '=', product_id)]",
        help='Terisi dari tiket, nomor seri, atau transfer. Pilih sendiri bila barangnya tanpa nomor seri.')
    vendor_receipt_id = fields.Many2one(
        'stock.picking', 'Penerimaan dari Pemasok', compute='_compute_vendor_receipt_id', store=True, readonly=False, copy=False, index='btree_not_null',
        domain="[('state', '=', 'done'), ('picking_type_code', '=', 'incoming'), ('return_id', '=', False), ('move_ids.product_id', '=', product_id)]",
        help='Terisi dari nomor seri, atau bila barang ini hanya pernah diterima sekali. Selain itu pilih penerimaan asalnya.')
    customer_id = fields.Many2one('res.partner', 'Pelanggan', compute='_compute_parties', store=True, compute_sudo=True)
    vendor_id = fields.Many2one('res.partner', 'Pemasok', compute='_compute_parties', store=True, compute_sudo=True)
    customer_return_id = fields.Many2one('stock.picking', 'Retur dari Pelanggan', readonly=True, copy=False, index='btree_not_null')
    customer_refund_id = fields.Many2one('account.move', 'Nota Kredit Pelanggan', readonly=True, copy=False, index='btree_not_null')
    vendor_return_id = fields.Many2one('stock.picking', 'Retur ke Pemasok', readonly=True, copy=False, index='btree_not_null')
    vendor_refund_id = fields.Many2one('account.move', 'Nota Kredit Pemasok', readonly=True, copy=False, index='btree_not_null')
    claim_state = fields.Selection(CLAIM, 'Klaim ke Pemasok', default='none', required=True, readonly=True, copy=False, tracking=True, index=True)
    claim_sent_on = fields.Date('Klaim Diajukan', readonly=True, copy=False, tracking=True)
    claim_answered_on = fields.Date('Klaim Dijawab', readonly=True, copy=False)
    claim_note = fields.Char('Catatan Klaim', copy=False, tracking=True, help='Nomor klaim dari pemasok, atau alasan klaimnya ditolak atau tidak diajukan.')
    claim_steps = fields.Html('Langkah', compute='_compute_claim_steps', compute_sudo=True, sanitize=False)

    # ------------------------------------------------------------------ dokumen asal
    @api.depends('product_id', 'lot_id', 'picking_id', 'ticket_id')
    def _compute_customer_delivery_id(self):
        Line = self.env['stock.move.line'].sudo()
        for rec in self:
            alert = rec.sudo()
            company = alert.company_id or self.env.company
            picking, line = alert.picking_id, alert.ticket_id.delivery_line_id
            if line.product_id != alert.product_id:
                line = line.browse()
            if not line and alert.lot_id:
                line = Line._delivered_serial(alert.lot_id.name, company, product=alert.lot_id.product_id)
            delivery = line.picking_id
            if not delivery and picking.state == 'done' and picking.picking_type_code == 'outgoing' and not picking.return_id:
                delivery = picking
            elif not delivery and picking.return_id.picking_type_code == 'outgoing':
                delivery = picking.return_id
            rec.customer_delivery_id = delivery or rec.customer_delivery_id

    @api.depends('product_id', 'lot_id', 'picking_id', 'ticket_id')
    def _compute_vendor_receipt_id(self):
        for rec in self:
            rec.vendor_receipt_id = rec.sudo()._find_receipt(rec.sudo().company_id or self.env.company) or rec.vendor_receipt_id

    def _find_receipt(self, company):
        """Penerimaan asal: menurut nomor seri, transfernya sendiri, atau satu-satunya penerimaan barang ini. Selain itu tidak ditebak."""
        self.ensure_one()
        picking, lot = self.picking_id, self.lot_id or self.ticket_id.delivery_line_id.lot_id
        if picking.picking_type_code == 'incoming' and picking.state == 'done' and not picking.return_id:
            return picking
        if not self.product_id:
            return picking.browse()
        domain = [('product_id', '=', self.product_id.id), ('state', '=', 'done'), ('company_id', '=', company.id),
                  ('location_id.usage', '=', 'supplier'), ('location_dest_id.usage', '!=', 'supplier')]
        found = self.env['stock.move.line'].search(domain + ([('lot_id', '=', lot.id)] if lot else []), order='date desc, id desc', limit=20).picking_id
        return found if len(found) == 1 else picking.browse()

    @api.depends('customer_delivery_id', 'vendor_receipt_id', 'ticket_id.partner_id')
    def _compute_parties(self):
        for rec in self:
            delivery, receipt = rec.customer_delivery_id, rec.vendor_receipt_id
            rec.customer_id = (delivery.sale_id.partner_id or delivery.partner_id or rec.ticket_id.partner_id).commercial_partner_id
            rec.vendor_id = (receipt.purchase_id.partner_id or receipt.partner_id).commercial_partner_id

    def _case_lot(self):
        alert = self.sudo()   # Pembelian dan Akuntan tidak punya hak nomor seri, tetapi nomornya tertulis di kasusnya
        return alert.lot_id or alert.ticket_id.delivery_line_id.lot_id

    def _claim_invoices(self, side):
        """(faktur atau tagihan terposting yang memuat barangnya, baris asalnya), yang terbaru lebih dulu."""
        self.ensure_one()
        alert = self.sudo()
        if side == 'customer':
            lines = alert.customer_delivery_id._claim_moves(alert.product_id).sale_line_id.invoice_lines if alert.customer_delivery_id else self.env['account.move.line'].sudo()
            kind = 'out_invoice'
        else:
            lines = alert.vendor_receipt_id._claim_moves(alert.product_id).purchase_line_id.invoice_lines if alert.vendor_receipt_id else self.env['account.move.line'].sudo()
            kind = 'in_invoice'
        lines = lines.filtered(lambda l: l.move_id.state == 'posted' and l.move_id.move_type == kind)
        return lines.move_id.sorted(lambda m: (m.date, m.id), reverse=True), lines

    # ------------------------------------------------------------------ langkah
    @api.depends('customer_delivery_id', 'vendor_receipt_id', 'customer_return_id.state', 'customer_refund_id.state', 'vendor_return_id.state',
                 'vendor_refund_id.state', 'claim_state', 'claim_sent_on', 'claim_answered_on', 'claim_note', 'product_id')
    def _compute_claim_steps(self):
        labels = dict(CLAIM)
        for rec in self:
            rows = []
            if rec.customer_delivery_id:
                rows.append(self._step(self.env._('Barang kembali dari pelanggan'), rec.customer_return_id, 'done', self.env._('Gudang')))
                if rec.customer_refund_id or rec._claim_invoices('customer')[0]:
                    rows.append(self._step(self.env._('Nota kredit untuk pelanggan'), rec.customer_refund_id, 'posted', self.env._('Akuntan')))
                else:
                    rows.append(('done', self.env._('Nota kredit untuk pelanggan'), self.env._('tidak perlu, barangnya belum difakturkan')))
            if rec.vendor_receipt_id:
                state, detail = rec.claim_state, labels[rec.claim_state]
                if state == 'none':
                    detail = self.env._('belum diajukan (Pembelian)')
                elif state == 'sent':
                    detail = self.env._('menunggu jawaban sejak %s', format_date(self.env, rec.claim_sent_on))
                elif rec.claim_note:
                    detail += f': {rec.claim_note}'
                rows.append(('todo' if state == 'none' else 'busy' if state == 'sent' else 'done', self.env._('Klaim ke pemasok'), detail))
                if state not in ('rejected', 'skip'):
                    rows.append(self._step(self.env._('Barang dikembalikan ke pemasok'), rec.vendor_return_id, 'done', self.env._('Gudang')))
                    rows.append(self._step(self.env._('Nota kredit dari pemasok'), rec.vendor_refund_id, 'posted', self.env._('Akuntan')))
            elif rec.product_id:
                rows.append(('todo', self.env._('Klaim ke pemasok'), self.env._('pilih dulu "Penerimaan dari Pemasok"')))
            icon = {'done': ('✓', 'text-success'), 'busy': ('…', 'text-warning'), 'todo': ('○', 'text-muted')}
            rec.claim_steps = Markup('<ul class="list-unstyled mb-0">%s</ul>') % Markup('').join(
                Markup('<li><span class="%s fw-bold me-2">%s</span><b>%s</b> — %s</li>') % (icon[k][1], icon[k][0], title, detail)
                for k, title, detail in rows) if rows else False

    def _step(self, title, document, final, who):
        if not document or document.state == 'cancel':
            return 'todo', title, self.env._('belum dibuat (%s)', who)
        name = document.name if document.name and document.name != '/' else self.env._('draf')
        return ('done', title, name) if document.state == final else ('busy', title, self.env._('%(n)s menunggu diselesaikan (%(w)s)', n=name, w=who))

    # ------------------------------------------------------------------ penjagaan
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            vals_list = [{k: v for k, v in vals.items() if k not in SYSTEM} for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and set(vals) & set(SYSTEM):
            raise UserError(self.env._('Dokumen dan status klaim diisi lewat tombol di panel Klaim.'))
        return super().write(vals)

    def _need(self, group, who):
        self.ensure_one()
        self.check_access('read')
        if not self.env.user.has_group(group):
            raise AccessError(self.env._('Langkah ini dikerjakan %s.', who))

    def _ready(self, document, label):
        if not self.product_id or not document:
            raise UserError(self.env._('Isi Produk dan "%s" dulu.', label))
        if self.product_id.uom_id.compare(self.claim_qty, 0) <= 0:
            raise UserError(self.env._('"Jumlah Bermasalah" harus lebih dari nol.'))

    def _open_document(self, document):
        return {'type': 'ir.actions.act_window', 'res_model': document._name, 'res_id': document.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    def _linked(self, name, candidates):
        """Dokumen kasus ini. Yang sudah dibuat di luar panel ditautkan bila hanya satu dan belum dipakai kasus lain, supaya tidak dibuat dua kali."""
        document = self.sudo()[name]
        if document and document.state != 'cancel':
            return document
        used = self.sudo().search([(name, 'in', candidates.ids), ('id', '!=', self.id)])[name] if candidates else candidates
        free = candidates - used
        if len(free) == 1:
            self.sudo()[name] = free
            return free
        return document.browse()

    def _lock_case(self):
        """Dua klik bersamaan tidak menghasilkan dua dokumen."""
        self.env.cr.execute('SELECT id FROM clickerp_quality_alert WHERE id = %s FOR UPDATE', [self.id])
        self.invalidate_recordset(list(LINKS))

    def _document_button(self, name, candidates, make):
        self._lock_case()
        document = self._linked(name, candidates)
        if not document:
            document = make()
            self.sudo()[name] = document.id
        return self._open_document(document.with_env(self.env))

    # ------------------------------------------------------------------ tombol
    def _return_button(self, name, source, label, apart=()):
        self._need(STOCK, self.env._('Gudang'))
        self._ready(source, label)
        return self._document_button(name, source.sudo()._claim_returns(self.product_id),
                                     lambda: source.with_env(self.env)._claim_create_return(self.product_id, self.claim_qty, self._case_lot().with_env(self.env), self.name, apart))

    def _quarantined_from_customer(self):
        """Peringatan mutu yang barangnya masuk karantina saat kembali dari pelanggan: kasus ini sendiri, atau yang dibuat pemeriksaan di returnya."""
        self.ensure_one()
        alert = self.sudo()
        alerts = alert | alert.customer_return_id.quality_check_ids.alert_ids
        return alerts.filtered(lambda a: a.product_id == alert.product_id and a.check_id.fail_action == 'quarantine'
                               and a.check_id.picking_id.return_id.picking_type_code == 'outgoing')

    def _claim_quarantine(self):
        """[(lokasi, lot, jumlah)] barang kasus ini yang masih di karantina. Dengan nomor seri, hanya unit itu."""
        lot = self._case_lot()
        return [(location, serial, qty) for alert in self._quarantined_from_customer() for location, serial, qty in alert._quarantine_stock()
                if not lot or serial == lot]

    def _refund_button(self, name, side, label):
        self._need(INVOICE, self.env._('Akuntan'))
        self._ready(self.customer_delivery_id if side == 'customer' else self.vendor_receipt_id, label)
        invoices, lines = self._claim_invoices(side)
        if not invoices:
            raise UserError(self.env._('Barang ini belum difakturkan ke pelanggan, jadi tidak perlu nota kredit.') if side == 'customer' else
                            self.env._('Tagihan pemasoknya belum ada atau belum diposting. Buat nota kredit setelah tagihannya diposting.'))

        def make():
            problem = None
            for invoice in invoices:   # faktur terbaru yang jumlahnya masih cukup
                try:
                    with self.env.cr.savepoint():
                        return invoice.with_env(self.env)._claim_create_refund(lines.with_env(self.env), self.product_id, self.claim_qty, self.name)
                except UserError as error:
                    problem = problem or error
            raise problem
        return self._document_button(name, invoices._claim_refunds(self.product_id), make)

    def action_customer_return(self):
        return self._return_button('customer_return_id', self.customer_delivery_id, self.env._('Pengiriman ke Pelanggan'))

    def action_vendor_return(self):
        return self._return_button('vendor_return_id', self.vendor_receipt_id, self.env._('Penerimaan dari Pemasok'), self._claim_quarantine())

    def action_customer_refund(self):
        return self._refund_button('customer_refund_id', 'customer', self.env._('Pengiriman ke Pelanggan'))

    def action_vendor_refund(self):
        return self._refund_button('vendor_refund_id', 'vendor', self.env._('Penerimaan dari Pemasok'))

    def _claim_text(self):
        self.ensure_one()
        receipt = self.sudo().vendor_receipt_id
        rows = [(self.env._('Barang'), self.product_id.display_name), (self.env._('Jumlah'), f'{self.claim_qty:g} {self.product_id.uom_id.name}'),
                (self.env._('Nomor seri'), self._case_lot().name),
                (self.env._('Order pembelian'), receipt.purchase_id.name), (self.env._('Diterima'), format_date(self.env, receipt.date_done)),
                (self.env._('Kerusakan'), self.reason_id.name or self.title)]
        return Markup('<p>%s</p><ul>%s</ul><p>%s</p>') % (
            self.env._('Kami mengajukan klaim atas barang berikut:'),
            Markup('').join(Markup('<li>%s: %s</li>') % row for row in rows if row[1]),
            self.env._('Mohon konfirmasi penggantian atau nota kreditnya.'))

    def action_claim_email(self):
        """Membuka draf email ke pemasok. Statusnya baru berubah setelah pengguna mengirimnya."""
        self._need(PURCHASE, self.env._('Pembelian'))
        self._ready(self.vendor_receipt_id, self.env._('Penerimaan dari Pemasok'))
        vendor = self.vendor_receipt_id.purchase_id.partner_id or self.vendor_id
        return {'type': 'ir.actions.act_window', 'name': self.env._('Email Klaim'), 'res_model': 'mail.compose.message', 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'context': {
                    'default_model': self._name, 'default_res_ids': self.ids, 'default_composition_mode': 'comment', 'default_partner_ids': vendor.ids,
                    'default_subject': self.env._('Klaim %(n)s: %(p)s', n=self.name, p=self.product_id.display_name), 'default_body': self._claim_text(),
                    'mark_claim_sent': True}}

    def message_post(self, **kwargs):
        message = super().message_post(**kwargs)
        if self.env.context.get('mark_claim_sent') and kwargs.get('partner_ids') and self.claim_state == 'none':
            self.with_context(mark_claim_sent=False)._set_claim('sent')
        return message

    def _set_claim(self, state):
        self._need(PURCHASE, self.env._('Pembelian'))
        self._ready(self.vendor_receipt_id, self.env._('Penerimaan dari Pemasok'))
        if state in ('rejected', 'skip') and not (self.claim_note or '').strip():
            raise UserError(self.env._('Tulis alasannya di "Catatan Klaim" dulu.'))
        today = fields.Date.context_today(self)
        vals = {'claim_state': state}
        if state == 'sent':
            vals.update(claim_sent_on=today, claim_answered_on=False)
        elif state in ('accepted', 'rejected'):
            vals.update(claim_answered_on=today)
        self.sudo().write(vals)
        return True

    def action_claim_sent(self):
        return self._set_claim('sent')

    def action_claim_accepted(self):
        return self._set_claim('accepted')

    def action_claim_rejected(self):
        return self._set_claim('rejected')

    def action_claim_skip(self):
        return self._set_claim('skip')
