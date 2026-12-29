"""Janji kirim barang indent: dihitung sejak uang muka masuk bila perusahaan memilihnya, dan diingatkan ke Pembelian sebelum tenggatnya."""
from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models
from odoo.tools import format_date


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    lead_start_at = fields.Datetime('Hari Indent Dihitung Sejak', readonly=True, copy=False, help='Terisi saat uang mukanya diterima, bila Kendali Penjualan memilih cara itu.')
    lead_told_date = fields.Date(readonly=True, copy=False)     # tanggal janji yang sudah diingatkan ke Pembelian

    def _lead_from_dp(self):
        self.ensure_one()
        return self.env['clickerp.sale.control']._for(self.company_id or self.env.company).lead_from == 'dp' and self._dp_required_percent() > 0

    def _lead_pending(self):
        """Hari indentnya belum mulai dihitung karena uang mukanya belum masuk."""
        self.ensure_one()
        return self.state == 'sale' and not self.lead_start_at and not self.commitment_date and self._lead_from_dp()

    @api.model
    def _lead_waiting(self):
        """Pesanan yang hari indentnya menunggu uang muka."""
        companies = self.env['clickerp.sale.control'].sudo().search([('lead_from', '=', 'dp')]).company_id
        # Status uang mukanya dihitung dari faktur, jadi hanya untuk pesanan yang masih berjalan.
        return self.sudo().search([('state', '=', 'sale'), ('lead_start_at', '=', False), ('company_id', 'in', companies.ids),
                                   ('delivery_status', 'in', ('pending', 'started', 'partial'))]).filtered(lambda o: o.dp_state == 'received') if companies else self.browse()

    def _lead_start(self):
        """Uang muka masuk: jadwal kirim yang belum selesai bergeser sebanyak hari menunggunya. Tanggal kirim yang diisi sales tidak diubah."""
        for order in self.sudo().filtered(lambda o: o.state == 'sale' and not o.lead_start_at and o.dp_state == 'received' and o._lead_from_dp()):
            now = fields.Datetime.now()
            delay = timedelta(days=max((order.company_id._clickerp_local_day(now) - order.company_id._clickerp_local_day(order.date_order)).days, 0))
            order.lead_start_at = order.date_order + delay
            if order.commitment_date or not delay:
                continue
            for move in order.order_line.move_ids.filtered(lambda m: m.state not in ('done', 'cancel')):
                move.write({'date': move.date + delay, **({'date_deadline': move.date_deadline + delay} if move.date_deadline else {})})
            order.message_post(body=self.env._('Uang muka diterima, jadi hari indent mulai dihitung. Jadwal kirimnya mundur %s hari.', delay.days),
                               partner_ids=order.user_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    # ------------------------------------------------------------------ pengingat Pembelian
    @api.model
    def _cron_lead_reminder(self):
        for control in self.env['clickerp.sale.control'].sudo().search([('lead_remind_days', '>', 0)]):
            company = control.company_id
            today = company._clickerp_local_day()
            limit = today + timedelta(days=control.lead_remind_days)
            lines = self.env['sale.order.line'].sudo().with_company(company).search([
                ('company_id', '=', company.id), ('state', '=', 'sale'), ('supply_state', 'in', ('open', 'preparing', 'incoming', 'ordered', 'shipped'))])
            late = defaultdict(lambda: self.env['sale.order.line'].sudo())
            for line in lines:
                # Janji yang sudah lewat bukan urusan pengingat ini; Insights sudah mengabarkan barang yang mundur.
                if today <= company._clickerp_local_day(line._lead_promise()) <= limit and not line.order_id._lead_pending():
                    late[line.order_id] |= line
            for order, group in late.items():
                order._lead_remind(group)

    def _lead_remind(self, lines):
        """Satu tugas per pesanan dan per tanggal janji. Pembelinya diambil dari PO yang memenuhinya; bila belum ada PO, semua pembeli."""
        self.ensure_one()
        promise = min(self.company_id._clickerp_local_day(line._lead_promise()) for line in lines)
        if self.lead_told_date == promise:
            return
        able = lambda users: users.filtered(lambda u: u.active and not u.share and self.company_id in u.company_ids)
        buyers = able(lines.move_ids._supply_waiting()._supply_purchase_lines().order_id.user_id)
        if not buyers:
            staff = able(self.env.ref('purchase.group_purchase_user').sudo().all_user_ids)
            buyers = staff.filtered(lambda u: not u.has_group('base.group_system')) or staff
        items = '\n'.join(f'{line.product_id.display_name}: {line.supply_text or "-"}' for line in lines)
        self.env['clickerp.task.service'].sudo().create_task(
            self, self.env._('Kejar barang %(order)s, dijanjikan %(day)s', order=self.name, day=format_date(self.env, promise, lang_code='id_ID', date_format='d MMM y')),
            users=buyers, code='lead_due', deadline=promise, note=self.env._('Barang yang belum siap:\n%s\n\nBila jadwalnya mundur, perbarui tanggal tiba di PO-nya supaya sales tahu.', items))
        self.lead_told_date = promise


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def _expected_date(self):
        """Lama waktu dihitung sejak uang mukanya masuk, bila itu yang dipilih perusahaan."""
        date, order = super()._expected_date(), self.order_id
        return date + (order.lead_start_at - order.date_order) if self.state == 'sale' and order.lead_start_at and order.date_order else date

    def _lead_promise(self):
        self.ensure_one()
        return self.order_id.commitment_date or self._expected_date()
