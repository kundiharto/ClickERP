import re

from odoo import api, fields, models
from odoo.tools import format_date, html2plaintext

from .warranty import warranty_end

WARRANTY = [('valid', 'Masih Garansi'), ('expired', 'Garansi Habis'), ('unknown', 'Belum Diketahui')]


class HelpdeskTicket(models.Model):
    _inherit = 'clickerp.helpdesk.ticket'

    product_id = fields.Many2one('product.product', 'Produk', compute='_compute_asset', store=True, readonly=False, tracking=True, index='btree_not_null')
    serial = fields.Char('Nomor Seri', tracking=True, copy=False, index='btree_not_null',
                         help='Ketik atau pindai. Pelanggan, produk, pesanan, dan tanggal kirimnya terisi dari riwayat pengiriman.')
    customer_serial = fields.Char('Nomor Seri dari Pelanggan', readonly=True, copy=False, help='Persis seperti yang diketik pelanggan di formulir web. Hanya nomor ini yang ditampilkan kembali kepadanya bila alatnya belum dikenali.')
    delivery_line_id = fields.Many2one('stock.move.line', 'Pengiriman Asal', readonly=True, copy=False, ondelete='set null', index='btree_not_null',
                                       groups='clickerp_helpdesk.group_helpdesk_user')
    order_name = fields.Char('Pesanan', compute='_compute_asset', store=True, copy=False)
    delivery_name = fields.Char('Pengiriman', compute='_compute_asset', store=True, copy=False)
    delivered_on = fields.Date('Tanggal Kirim', compute='_compute_asset', store=True, readonly=False, tracking=True, copy=False)
    warranty_months = fields.Integer('Garansi (bulan)', compute='_compute_asset', store=True, readonly=False, tracking=True, copy=False)
    warranty_start = fields.Date('Garansi Mulai', compute='_compute_warranty_start', store=True, readonly=False, tracking=True, copy=False,
                                 help='Dari penjualannya ke pelanggan ini. Alat yang dikirim kembali setelah diservis tidak mendapat garansi baru.')
    warranty_end = fields.Date('Garansi Sampai', compute='_compute_warranty', store=True)
    warranty_state = fields.Selection(WARRANTY, 'Garansi', compute='_compute_warranty', store=True,
                                      help='Dibandingkan dengan tanggal tiket dibuat, supaya jawabannya tidak berubah selama tiket dikerjakan.')
    warranty_note = fields.Char('Dasar Hitungan', compute='_compute_warranty_note', compute_sudo=True)
    asset_warning = fields.Char(compute='_compute_asset_warning', compute_sudo=True)

    # ------------------------------------------------------------------ hitung
    @api.depends('delivery_line_id')
    def _compute_asset(self):
        for rec in self:
            line = rec.sudo().delivery_line_id
            if not line:   # dilepas atau diisi tangan: isian orang dipertahankan, hanya rujukannya yang hilang
                rec.product_id, rec.delivered_on, rec.warranty_months = rec.product_id, rec.delivered_on, rec.warranty_months
                rec.order_name = rec.delivery_name = False
                continue
            rec.product_id = line.product_id
            rec.delivered_on = line._delivery_date()
            rec.warranty_months = line._delivery_warranty()[0]
            rec.order_name = (line.move_id.sale_line_id or line._warranty_origin().move_id.sale_line_id).order_id.name
            rec.delivery_name = line.picking_id.name

    @api.depends('delivery_line_id', 'delivered_on')
    def _compute_warranty_start(self):
        """Tanggal kirim yang diisi atau dikoreksi orang tetap menjadi dasarnya."""
        for rec in self:
            line = rec.sudo().delivery_line_id
            rec.warranty_start = line._warranty_start()[0] if line and rec.delivered_on == line._delivery_date() else rec.delivered_on

    @api.depends('warranty_start', 'warranty_months', 'create_date')
    def _compute_warranty(self):
        for rec in self:
            rec.warranty_end = warranty_end(rec.warranty_start, rec.warranty_months)
            day = fields.Datetime.context_timestamp(rec, rec.create_date).date() if rec.create_date else fields.Date.context_today(rec)
            rec.warranty_state = 'unknown' if not rec.warranty_end else 'valid' if day <= rec.warranty_end else 'expired'

    @api.depends('delivery_line_id', 'delivered_on', 'warranty_start', 'warranty_months')
    def _compute_warranty_note(self):
        for rec in self:
            line, note = rec.delivery_line_id, False
            if rec.delivered_on:
                months, source = line._delivery_warranty() if line else (0, '')
                sent = self.env._('dikirim %s', format_date(self.env, rec.delivered_on))
                if not line or rec.delivered_on != line._delivery_date():
                    sent += self.env._(' (diisi manual)')
                if rec.warranty_start and rec.warranty_start != rec.delivered_on:
                    day, basis = line._warranty_start() if line else (False, '')
                    sent += self.env._(', garansi mulai %(d)s menurut %(b)s', d=format_date(self.env, rec.warranty_start), b=basis if rec.warranty_start == day else self.env._('isian manual'))
                if not rec.warranty_months:
                    kept = self.env._('masa garansinya tidak tercatat di pesanan maupun data produk')
                elif rec.warranty_months == months:
                    kept = self.env._('%(m)s bulan dari %(s)s', m=months, s=source)
                else:
                    kept = self.env._('%s bulan (diisi manual)', rec.warranty_months)
                note = f'{sent[:1].upper()}{sent[1:]}, {kept}.'
            rec.warranty_note = note

    @api.depends('serial', 'delivery_line_id', 'partner_id', 'product_id')
    def _compute_asset_warning(self):
        for rec in self:
            line, text = rec.delivery_line_id, False
            if line:
                owner = line._delivery_customer()
                if rec.partner_id and owner and rec.partner_id.commercial_partner_id != owner:
                    text = self.env._('Nomor seri ini dikirim ke %(o)s, bukan ke pelanggan tiket ini.', o=owner.name) if rec.serial else \
                        self.env._('Barang ini dikirim ke %(o)s, bukan ke pelanggan tiket ini.', o=owner.name)
                elif line._delivery_returned():
                    text = self.env._('Nomor seri ini sudah pernah diretur setelah pengiriman %s.', line.picking_id.name or '-')
            elif rec.serial:
                text = self.env._('Nomor seri %s tidak ditemukan di pengiriman, atau dipakai beberapa produk. Periksa ketikannya, atau pilih produknya dulu.', rec.serial)
            rec.asset_warning = text

    # ------------------------------------------------------------------ isi otomatis
    def _find_serial(self, serial):
        self.ensure_one()
        return self.env['stock.move.line'].sudo()._delivered_serial(
            serial, self.company_id or self.env.company, partner=self.partner_id.sudo(), product=self.product_id.sudo())

    def _apply_serial(self):
        for rec in self:
            rec.sudo().delivery_line_id = rec._find_serial(rec.serial)
            if rec.sudo().delivery_line_id and not rec.partner_id:
                rec.partner_id = rec.sudo().delivery_line_id._delivery_customer().with_env(rec.env)

    @api.onchange('serial')
    def _onchange_serial(self):
        self._apply_serial()

    @api.onchange('product_id')
    def _onchange_asset_product(self):
        for rec in self:
            if rec.sudo().delivery_line_id and rec.sudo().delivery_line_id.product_id != rec.product_id:
                rec.delivery_line_id = rec.delivered_on = rec.warranty_months = rec.serial = False

    def _serial_in_text(self):
        """Nomor seri milik pelanggan ini yang disebut di tiket, mis. dari email. Hanya dipakai bila tepat satu yang cocok."""
        self.ensure_one()
        Line = self.env['stock.move.line'].sudo()
        words = {w.lower() for w in re.findall(r'[\w./-]{4,}', f"{self.name or ''} {html2plaintext(self.description or '')}") if any(c.isdigit() for c in w)}
        words |= {w.strip('./-') for w in words}
        if not (words and self.partner_id):
            return False
        lines = Line.search(Line._delivered_domain(self.company_id or self.env.company, self.partner_id.sudo()) + [('lot_id', '!=', False)],
                            order='date desc, id desc', limit=500)
        lots = lines.lot_id.filtered(lambda lot: (lot.name or '').strip().lower() in words)
        return lots.name if len(lots) == 1 else False

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [{**vals, 'serial': vals.get('serial') or vals['customer_serial']} if vals.get('customer_serial') else vals for vals in vals_list]
        tickets = super().create(vals_list)
        for ticket, vals in zip(tickets, vals_list):
            if ticket.sudo().delivery_line_id:
                continue
            if not ticket.serial and not ticket.product_id:
                ticket.serial = ticket._serial_in_text()
            elif ticket.serial:
                typed = {k: vals[k] for k in ('delivered_on', 'warranty_months') if vals.get(k)}
                ticket._apply_serial()
                if typed:
                    ticket.write(typed)
        return tickets

    def write(self, vals):
        res = super().write(vals)
        if 'serial' in vals and 'delivery_line_id' not in vals:
            self._apply_serial()
            typed = {k: vals[k] for k in ('delivered_on', 'warranty_months') if k in vals}
            if typed:   # koreksi tangan pada simpanan yang sama tetap menang atas hasil pencarian
                super().write(typed)
        elif 'product_id' in vals and 'delivery_line_id' not in vals:
            stale = self.filtered(lambda t: t.sudo().delivery_line_id and t.sudo().delivery_line_id.product_id != t.product_id)
            for rec in stale:
                keep = {k: vals.get(k, False) for k in ('delivered_on', 'warranty_months')}
                product = rec.product_id
                super(HelpdeskTicket, rec).write({'delivery_line_id': False, 'serial': False})
                super(HelpdeskTicket, rec).write(dict(keep, product_id=product.id))
        return res

    # ------------------------------------------------------------------ tindakan
    def action_pick_delivered(self):
        self.ensure_one()
        return self.env['clickerp.helpdesk.delivered']._open(self)

    def action_open_asset_order(self):
        self.ensure_one()
        order = self.sudo().delivery_line_id.move_id.sale_line_id.order_id.with_env(self.env)
        order.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': order.id, 'view_mode': 'form'}
