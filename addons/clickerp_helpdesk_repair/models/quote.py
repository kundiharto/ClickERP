"""Penawaran untuk order perbaikan.

Gudang mengerjakan alatnya, tetapi tidak berhak membuat penawaran atau faktur. Mereka meminta penawaran: drafnya dibuat atas nama sales
pelanggan, berisi suku cadang dan jasa dari order perbaikan. Harganya diperiksa Penjualan."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error

OPEN = ('draft', 'sent')


class RepairOrder(models.Model):
    _inherit = 'repair.order'

    can_quote_myself = fields.Boolean(compute='_compute_quote_rights')
    can_invoice_myself = fields.Boolean(compute='_compute_quote_rights')
    quote_label = fields.Char('Penawaran', compute='_compute_quote_label', compute_sudo=True, help='Nomor, status, dan pemegang penawaran untuk perbaikan ini.')

    @api.depends_context('uid')
    def _compute_quote_rights(self):
        self.can_quote_myself = self.env['sale.order'].has_access('create')
        self.can_invoice_myself = self.env['account.move'].has_access('create')

    @api.depends('sale_order_id.name', 'sale_order_id.state', 'sale_order_id.user_id')
    def _compute_quote_label(self):
        for repair in self:
            order = repair.sale_order_id
            state = order and dict(order._fields['state']._description_selection(order.env))[order.state]
            repair.quote_label = ' · '.join(filter(None, (order.name, state, order.user_id.name))) if order else False

    def _quote_receiver(self):
        """Sales pelanggannya. Bila belum ada, Admin Penjualan, lalu ketua tim penjualan."""
        self.ensure_one()
        repair = self.sudo()
        customer = repair.partner_id
        group = self.env.ref('clickerp_roles.role_sales_admin', raise_if_not_found=False)
        candidates = [customer.user_id, customer.commercial_partner_id.user_id, group.sudo().user_ids.sorted('id') if group else self.env['res.users'],
                      self.env['crm.team'].sudo().search([('company_id', 'in', (False, repair.company_id.id))]).user_id]
        for users in candidates:
            found = users.filtered(lambda u: u.active and not u.share and u._is_internal() and repair.company_id in u.company_ids
                                   and self.env['sale.order'].with_user(u).has_access('create'))
            if found:
                return found[0]
        raise guide_error(self.env, self.env._('Belum ada yang bisa menerima permintaan ini. Isi Salesperson di kontak %s, lalu coba lagi.', customer.display_name),
                          'base.action_partner_form', self.env._('Buka Kontaknya'), res_id=customer.id, record=repair)

    def action_request_quote(self):
        self.ensure_one()
        self.check_access('write')
        _ = self.env._
        repair = self.sudo()
        if not repair.partner_id:
            raise UserError(_('Isi pelanggannya dulu.'))
        self.env.cr.execute('SELECT id FROM repair_order WHERE id = %s FOR UPDATE', [self.id])   # dua klik bersamaan tetap satu penawaran
        repair.invalidate_recordset(['sale_order_id'])
        if repair.sale_order_id:
            return self._quote_notice(_('Penawarannya sudah ada: %s.', repair.quote_label))
        receiver = self._quote_receiver()
        order = repair.with_context(quote_receiver_id=receiver.id)._create_sale_order()
        order.activity_schedule(
            'clickerp_helpdesk_repair.activity_repair_quote', user_id=receiver.id,
            note=_('Diminta %(u)s untuk perbaikan %(r)s. Suku cadang dan jasanya sudah terisi. Periksa harganya, lalu kirim ke pelanggan.', u=self.env.user.name, r=repair.name))
        repair.message_post(body=_('Penawaran %(o)s diminta oleh %(u)s dan diteruskan ke %(s)s.', o=order.name, u=self.env.user.name, s=receiver.name))
        return self._quote_notice(_('%(o)s diteruskan ke %(s)s. Harganya diisi Penjualan.', o=order.name, s=receiver.name))

    def _quote_notice(self, message):
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.env._('Permintaan penawaran'), 'message': message, 'type': 'success', 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def _get_sale_order_values(self):
        values = super()._get_sale_order_values()
        if receiver := self.env.context.get('quote_receiver_id'):
            values['user_id'] = receiver
        return values

    # --- Isi perbaikan berubah setelah penawarannya ada ------------------------------------------------

    def _cannot_sell(self):
        """Pemakai yang tidak berhak menulis penjualan, misalnya Gudang. Penjualan tetap memakai perilaku bawaan."""
        return not self.env.su and not self.env['sale.order'].has_access('create')

    def _agreed(self):
        """Perbaikan yang penawarannya sudah disetujui atau batal: pesanannya tidak lagi mengikuti isi perbaikan."""
        return self.filtered(lambda repair: repair.sudo().sale_order_id and repair.sudo().sale_order_id.state not in OPEN)

    def _quote_differences(self):
        """Yang dipakai Gudang dibanding yang disetujui pelanggan, per produk."""
        self.ensure_one()
        _ = self.env._
        order, used = self.sale_order_id, {}
        for move in self.move_ids.filtered(lambda m: m.repair_line_type == 'add'):
            qty = 0 if 'cancel' in (move.state, self.state) else move.quantity if self.state == 'done' else move.product_uom_qty
            used[move.product_id] = used.get(move.product_id, 0) + move.uom_id._compute_quantity(qty, move.product_id.uom_id)
        for line in self.repair_service_line_ids:
            qty = 0 if self.state == 'cancel' else line.quantity
            used[line.product_id] = used.get(line.product_id, 0) + line.uom_id._compute_quantity(qty, line.product_id.uom_id)
        for line in order.order_line.filtered(lambda l: self in l.move_ids.repair_id | l.repair_service_line_id.repair_id | l.repair_removed_id):
            used.setdefault(line.product_id, 0)
        notes = []
        for product, qty in used.items():
            agreed = sum(line.product_uom_id._compute_quantity(line.product_uom_qty, product.uom_id) for line in order.order_line if line.product_id == product)
            if product.uom_id.compare(qty, agreed):
                notes.append(_('%(p)s: disetujui %(a)g, dipakai %(q)g', p=product.display_name, a=agreed, q=qty))
        return notes

    def _tell_sales_what_changed(self):
        """Pesanan yang sudah disetujui tidak diubah diam-diam. Penjualan mendapat satu aktivitas yang isinya selalu selisih terakhir."""
        _ = self.env._
        kind = 'clickerp_helpdesk_repair.activity_repair_changed'
        for repair in self.sudo():
            order = repair.sale_order_id
            if order.state != 'sale':
                continue
            notes = repair._quote_differences()
            open_activity = order.activity_search([kind], additional_domain=[('summary', 'ilike', repair.name)])
            if not notes:
                open_activity.unlink()
                continue
            note = _('Isi perbaikan %(r)s berbeda dari pesanannya. %(d)s. Pesanannya belum diubah: sepakati dengan pelanggan, lalu sesuaikan sebelum ditagih.',
                     r=repair.name, d='; '.join(notes))
            if open_activity:
                open_activity.note = note
                continue
            order.activity_schedule(kind, user_id=(order.user_id or repair._quote_receiver()).id, summary=_('%s berbeda dari pesanannya', repair.name), note=note)

    def _update_sale_order_line_price(self):
        if not self._cannot_sell():
            return super()._update_sale_order_line_price()
        return super(RepairOrder, (self - self._agreed()).sudo())._update_sale_order_line_price()

    def _update_invoice_line_price(self):
        if not self._cannot_sell():
            return super()._update_invoice_line_price()
        for repair in self - self._agreed():
            super(RepairOrder, repair.sudo())._update_invoice_line_price()

    def action_repair_done(self):
        # Perbaikan yang lahir dari pesanan menulis jumlah terkirim di baris pesanannya; Gudang yang mengerjakannya tidak berhak ke sana.
        if self.sudo().sale_order_line_id and self._cannot_sell():
            self.check_access('write')
            return super(RepairOrder, self.sudo()).action_repair_done()
        return super().action_repair_done()

    def action_repair_cancel(self):
        if self.sudo().sale_order_line_id and self._cannot_sell():
            self.check_access('write')
            result = super(RepairOrder, self.sudo()).action_repair_cancel()
        else:
            result = super().action_repair_cancel()
        self._agreed()._tell_sales_what_changed()
        return result


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _repair_quote_moves(self):
        """Gerakan yang boleh mengubah penawaran. Gudang memakai sudo selama belum disetujui; sesudahnya Penjualan yang dikabari."""
        if not self.repair_id or not self.repair_id._cannot_sell():
            return self
        agreed = self.repair_id._agreed()
        agreed._tell_sales_what_changed()
        return self.filtered(lambda move: move.repair_id not in agreed).sudo()

    def unlink(self):
        agreed = self.repair_id._agreed() if self.repair_id and self.repair_id._cannot_sell() else self.repair_id.browse()
        self.filtered(lambda move: move.repair_id in agreed).sudo().sale_line_id._removed_from_repair()
        result = super().unlink()
        agreed._tell_sales_what_changed()
        return result

    def _create_repair_linked_line(self):
        return super(StockMove, self._repair_quote_moves())._create_repair_linked_line()

    def _update_repair_linked_line(self):
        return super(StockMove, self._repair_quote_moves())._update_repair_linked_line()

    def _clean_repair_linked_lines(self):
        return super(StockMove, self._repair_quote_moves())._clean_repair_linked_lines()


class RepairServiceLine(models.Model):
    _inherit = 'repair.service.line'

    def _repair_quote_lines(self):
        if not self.repair_id._cannot_sell():
            return self
        agreed = self.repair_id._agreed()
        agreed._tell_sales_what_changed()
        return self.filtered(lambda line: line.repair_id not in agreed).sudo()

    def _create_repair_linked_line(self):
        return super(RepairServiceLine, self._repair_quote_lines())._create_repair_linked_line()

    def _update_repair_linked_line(self):
        return super(RepairServiceLine, self._repair_quote_lines())._update_repair_linked_line()

    def _set_service_qty_delivered(self):
        return super(RepairServiceLine, self.sudo())._set_service_qty_delivered()   # jumlah terkirim adalah fakta pekerjaan, bukan harga

    def unlink(self):
        if not self.repair_id._cannot_sell():
            return super().unlink()
        self.check_access('unlink')
        agreed = self.repair_id._agreed()
        self.filtered(lambda line: line.repair_id in agreed).sudo().sale_line_id._removed_from_repair()   # pesanan yang disetujui dibiarkan utuh
        result = super(RepairServiceLine, self.sudo()).unlink()
        agreed._tell_sales_what_changed()
        return result


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    repair_removed_id = fields.Many2one('repair.order', 'Dilepas dari Perbaikan', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    def _removed_from_repair(self):
        """Barisnya tetap ada di pesanan yang disetujui, tetapi pekerjaannya sudah dihapus Gudang. Tautannya diingat supaya selisihnya tetap terlihat."""
        for line in self:
            line.write({'repair_removed_id': (line.repair_service_line_id.repair_id or line.move_ids.repair_id)[:1].id, 'repair_service_line_id': False})
