import logging
from datetime import timedelta

from dateutil.relativedelta import relativedelta
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.sql_db import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY
from odoo.tools import format_date

_logger = logging.getLogger(__name__)

TODO = 'clickerp_subscriptions.activity_exception'
RETRY_MINUTES = 10

STATES = [('draft', 'Penawaran'), ('progress', 'Dalam Proses'), ('paused', 'Dijeda'), ('churn', 'Berhenti (Churn)'),
          ('closed', 'Ditutup'), ('merged', 'Digabung (Upsell)')]
KINDS = [('new', 'Baru'), ('renewal', 'Perpanjangan'), ('upsell', 'Upsell')]
LOG_EVENTS = [('new', 'Baru'), ('expansion', 'Ekspansi (upsell)'), ('contraction', 'Kontraksi'), ('churn', 'Churn'), ('reopen', 'Dibuka Kembali')]


class CloseReason(models.Model):
    _name = 'clickerp.subscription.close.reason'
    _description = 'Alasan Penutupan Langganan'
    _order = 'sequence, id'

    name = fields.Char('Alasan', required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    is_system = fields.Boolean(help='Dipakai otomatis oleh sistem (perpanjangan, pembayaran gagal).')
    churn_count = fields.Integer(compute='_compute_churn_count')

    def _compute_churn_count(self):
        data = self.env['sale.order']._read_group([('sub_close_reason_id', 'in', self.ids)], ['sub_close_reason_id'], ['__count'])
        counts = {r.id: c for r, c in data}
        for rec in self:
            rec.churn_count = counts.get(rec.id, 0)


class SubscriptionLog(models.Model):
    _name = 'clickerp.subscription.log'
    _description = 'Riwayat MRR Langganan'
    _order = 'date desc, id desc'

    order_id = fields.Many2one('sale.order', required=True, ondelete='cascade', index=True)
    date = fields.Date(default=fields.Date.context_today, required=True, index=True)
    event = fields.Selection(LOG_EVENTS, required=True, index=True)
    mrr_change = fields.Monetary('Perubahan MRR', currency_field='currency_id')
    mrr_after = fields.Monetary('MRR Setelahnya', currency_field='currency_id')
    arr_change = fields.Monetary('Perubahan ARR', compute='_compute_arr', store=True, currency_field='currency_id')
    plan_id = fields.Many2one('clickerp.subscription.plan', index=True)
    partner_id = fields.Many2one('res.partner', index=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, index=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', store=True)

    @api.depends('mrr_change')
    def _compute_arr(self):
        for rec in self:
            rec.arr_change = rec.mrr_change * 12


class AccountMove(models.Model):
    _inherit = 'account.move'

    clickerp_subscription_id = fields.Many2one('sale.order', 'Langganan', copy=False, index=True, ondelete='set null')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    plan_id = fields.Many2one('clickerp.subscription.plan', 'Plan Berulang', tracking=True, copy=True)
    is_subscription = fields.Boolean(compute='_compute_is_subscription', store=True)
    sub_state = fields.Selection(STATES, 'Status Langganan', default='draft', copy=False, tracking=True, index=True)
    sub_kind = fields.Selection(KINDS, 'Jenis', default='new', copy=False)
    sub_origin_id = fields.Many2one('sale.order', 'Langganan Asal', copy=False, index=True)
    sub_start_date = fields.Date('Mulai', copy=False, tracking=True)
    sub_next_invoice_date = fields.Date('Faktur Berikutnya', copy=False, tracking=True)
    sub_close_date = fields.Date('Tanggal Penutupan', copy=False)
    sub_close_reason_id = fields.Many2one('clickerp.subscription.close.reason', 'Alasan Penutupan', copy=False)
    sub_pause_date = fields.Date('Dijeda Sejak', copy=False, readonly=True)
    sub_prorate_next = fields.Boolean(copy=False, readonly=True, help='Periode berikutnya dihitung sebagian sampai awal periode kalender, karena penagihannya mulai lagi di tengah periode.')
    sub_exception = fields.Boolean('Kontrak dalam Pengecualian', copy=False, tracking=True,
                                   help='Menghentikan penagihan dan penutupan otomatis sampai dihapus centangnya.')
    sub_payment_failed = fields.Boolean('Pembayaran Gagal', copy=False, tracking=True)
    sub_mrr = fields.Monetary('MRR', compute='_compute_mrr', store=True, currency_field='currency_id')
    sub_arr = fields.Monetary('ARR', compute='_compute_mrr', store=True, currency_field='currency_id')
    sub_invoice_ids = fields.One2many('account.move', 'clickerp_subscription_id', 'Faktur Langganan')
    sub_invoice_count = fields.Integer(compute='_compute_sub_invoice_count')
    sub_child_count = fields.Integer(compute='_compute_sub_child_count')
    sub_log_ids = fields.One2many('clickerp.subscription.log', 'order_id')

    # ------------------------------------------------------------------ compute
    @api.depends('plan_id')
    def _compute_is_subscription(self):
        for rec in self:
            rec.is_subscription = bool(rec.plan_id)

    @api.depends('plan_id', 'order_line.price_subtotal', 'order_line.product_id.product_tmpl_id.clickerp_recurring', 'sub_state', 'currency_id')
    def _compute_mrr(self):
        for rec in self:
            mrr = 0.0
            if rec.plan_id and rec.sub_state in ('progress', 'paused'):
                recurring = rec.order_line.filtered(lambda l: l.product_id.product_tmpl_id.clickerp_recurring and not l.display_type)
                total = sum(recurring.mapped('price_subtotal'))
                mrr = total / rec.plan_id._months_per_period()
            rec.sub_mrr = mrr
            rec.sub_arr = mrr * 12

    @api.depends('sub_invoice_ids')
    def _compute_sub_invoice_count(self):
        for rec in self:
            rec.sub_invoice_count = len(rec.sub_invoice_ids)

    @api.depends('sub_origin_id')
    def _compute_sub_child_count(self):
        data = self.env['sale.order']._read_group([('sub_origin_id', 'in', self.ids)], ['sub_origin_id'], ['__count'])
        counts = {o.id: c for o, c in data}
        for rec in self:
            rec.sub_child_count = counts.get(rec.id, 0)

    # ------------------------------------------------------------------ harga berulang dari plan
    @api.onchange('plan_id')
    def _onchange_plan_apply_prices(self):
        self._apply_plan_prices()

    def _apply_plan_prices(self):
        for order in self.filtered('plan_id'):
            prices = {p.product_id.id: p.price for p in order.plan_id.price_ids}
            for line in order.order_line.filtered(lambda l: l.product_id.id in prices):
                if order._is_price_untouched(line):
                    line.price_unit = prices[line.product_id.id]

    def _is_price_untouched(self, line):
        """Harga boleh diganti harga plan hanya bila masih harga otomatis (daftar harga/produk/plan), bukan ketikan pengguna."""
        self.ensure_one()
        automatic = [0.0, line.product_id.lst_price, line._get_display_price()]
        automatic += self.env['clickerp.subscription.plan.price'].sudo().search([('product_id', '=', line.product_id.id)]).mapped('price')
        return any(self.currency_id.compare_amounts(line.price_unit, p) == 0 for p in automatic)

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        orders._apply_plan_prices()
        return orders

    # ------------------------------------------------------------------ konfirmasi
    def _action_confirm(self):
        res = super()._action_confirm()
        for order in self.filtered(lambda o: o.plan_id and o.sub_state == 'draft'):
            order._sub_start()
        return res

    def _sub_start(self):
        self.ensure_one()
        today = fields.Date.context_today(self)
        if self.sub_kind == 'upsell':
            self._sub_confirm_upsell()
            return
        start = self.sub_start_date or today
        if self.sub_kind == 'renewal' and self.sub_origin_id.sub_next_invoice_date:
            start = max(start, self.sub_origin_id.sub_next_invoice_date)
        vals = {'sub_state': 'progress', 'sub_start_date': start, 'sub_next_invoice_date': start, 'invoicing_closed': True}
        self.write(vals)
        self._log('new' if self.sub_kind != 'renewal' else 'new', self.sub_mrr)
        if self.sub_kind == 'renewal':
            origin = self.sub_origin_id
            if origin.sub_state in ('progress', 'paused'):
                reason = self.env.ref('clickerp_subscriptions.reason_renewed')
                origin._sub_close(reason, None, log=False)
                self._log_adjust_renewal(origin)

    def _log_adjust_renewal(self, origin):
        """Perpanjangan bukan pelanggan baru: ganti catatan 'baru' dengan selisih MRR terhadap langganan lama."""
        log = self.sub_log_ids.filtered(lambda l: l.event == 'new')[:1]
        diff = self.sub_mrr - origin.sub_mrr_at_close if hasattr(origin, 'sub_mrr_at_close') else 0.0
        if log:
            log.write({'event': 'expansion' if diff > 0 else 'contraction' if diff < 0 else 'new', 'mrr_change': diff if diff else 0.0})

    # ------------------------------------------------------------------ riwayat MRR
    def _log(self, event, mrr_change):
        self.ensure_one()
        return self.env['clickerp.subscription.log'].sudo().create({
            'order_id': self.id, 'event': event, 'mrr_change': mrr_change, 'mrr_after': self.sub_mrr,
            'plan_id': self.plan_id.id, 'partner_id': self.partner_id.id, 'company_id': self.company_id.id})

    # ------------------------------------------------------------------ penagihan
    def _sub_invoice_lines(self, first, factor=1.0, only_services=False):
        self.ensure_one()
        lines = []
        for line in self.order_line.filtered(lambda l: not l.display_type and l.product_id):
            recurring = line.product_id.product_tmpl_id.clickerp_recurring
            if not recurring and not first:
                continue
            qty = line.product_uom_qty
            if recurring and factor != 1.0 and (line.product_id.type == 'service' or not only_services):
                qty = qty * factor
            if qty <= 0:
                continue
            lines.append((0, 0, {'product_id': line.product_id.id, 'name': line.name, 'quantity': qty, 'price_unit': line.price_unit,
                                 'discount': line.discount, 'tax_ids': [(6, 0, line.tax_ids.ids)], 'product_uom_id': line.product_uom_id.id}))
        return lines

    def _sub_period(self, date=None, opening=True):
        """(mulai, mulai periode sesudahnya, bagian yang ditagih, faktur pertama?) untuk satu siklus; bawaannya siklus berikutnya."""
        self.ensure_one()
        plan = self.plan_id
        date = date or self.sub_next_invoice_date
        first = opening and not self.sudo().sub_invoice_ids
        factor, next_date = 1.0, date + plan._delta()
        if plan.align_period_start and (first or opening and self.sub_prorate_next):
            boundary = plan._period_end_aligned(date)
            if boundary != date:
                full = (next_date - date).days or 1
                factor = max(min((boundary - date).days / full, 1.0), 0.0)
                next_date = boundary
        return date, next_date, factor, first

    def _sub_period_amount(self, factor=1.0, first=False):
        """Nilai faktur satu siklus termasuk pajak, dihitung dari baris yang sama dengan fakturnya."""
        self.ensure_one()
        Product, Tax = self.env['product.product'].sudo(), self.env['account.tax'].sudo()
        return sum(Tax.browse(l['tax_ids'][0][2]).compute_all(
            l['price_unit'] * (1 - l['discount'] / 100), self.currency_id, l['quantity'], Product.browse(l['product_id']), self.partner_id)['total_included']
            for _c, _i, l in self._sub_invoice_lines(first, factor))

    def _sub_serves(self, date):
        """Kontrak masih berjalan pada tanggal itu; yang dijadwalkan berhenti tidak ditagih untuk masa sesudahnya."""
        self.ensure_one()
        return not self.sub_close_date or date < self.sub_close_date

    def _sub_unbilled_periods(self, until):
        """Periode yang sudah dimulai tetapi belum ditagih: daftar (mulai, mulai periode sesudahnya, jumlah)."""
        self.ensure_one()
        periods, date, opening = [], self.sub_next_invoice_date, True
        while date and date <= until and self._sub_serves(date):
            start, date, factor, first = self._sub_period(date, opening)
            periods.append((start, date, self._sub_period_amount(factor, first)))
            opening = False
        return periods

    def _sub_create_invoice(self):
        """Buat dan posting satu faktur siklus; majukan tanggal faktur berikutnya."""
        self.ensure_one()
        plan = self.plan_id
        date, next_date, factor, first = self._sub_period()
        lines = self._sub_invoice_lines(first, factor)
        if not lines:
            raise UserError(self.env._('Langganan %s tidak punya baris untuk ditagih.', self.name))
        move = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': self.partner_invoice_id.id or self.partner_id.id, 'invoice_date': date,
            'invoice_origin': self.name, 'clickerp_subscription_id': self.id, 'currency_id': self.currency_id.id,
            'invoice_payment_term_id': self.payment_term_id.id, 'company_id': self.company_id.id, 'invoice_line_ids': lines})
        move.action_post()
        self.write({'sub_next_invoice_date': next_date, 'sub_prorate_next': False})
        self.message_post(body=self.env._('Faktur %(f)s dibuat untuk periode mulai %(d)s.', f=move.name, d=date))
        if plan.send_invoice_email and move.partner_id.email:
            template = self.env.ref('account.email_template_edi_invoice', raise_if_not_found=False)
            if template:
                template.sudo().send_mail(move.id, force_send=False)
        return move

    def _sub_check_manual_billing(self):
        if not self.env.su and not self.env.user.has_group('clickerp_subscriptions.group_subscription_user'):
            raise AccessError(self.env._('Hanya petugas Langganan yang dapat menagih. Minta hak "Langganan" kepada Administrator.'))
        self.check_access('write')
        for rec in self:
            if rec.sub_state != 'progress':
                raise UserError(self.env._('Hanya langganan Dalam Proses yang dapat ditagih.'))
            if not rec._sub_serves(rec.sub_next_invoice_date):
                raise UserError(self.env._('%(n)s dijadwalkan berhenti pada %(d)s, jadi periode sesudahnya tidak ditagih.', n=rec.name, d=format_date(self.env, rec.sub_close_date)))

    def action_invoice_now(self):
        """Tagih periode yang sudah dimulai. Periode yang belum dimulai ditanyakan dulu, sehingga klik beruntun tidak menagih masa depan."""
        self._sub_check_manual_billing()
        early = self.filtered(lambda o: o.sub_next_invoice_date > fields.Date.context_today(o))
        if early and len(self) > 1:
            raise UserError(self.env._('Periode berikutnya belum dimulai: %s. Tagih kontrak ini satu per satu.', ', '.join(early.mapped('name'))))
        if early:
            return self.env['clickerp.subscription.invoice.wizard']._ask(self)
        for rec in self:
            # sudo: penjual tidak punya hak Akuntansi. Isi faktur selalu dari kontrak, sama dengan yang dibuat penagihan otomatis.
            rec.sudo()._sub_create_invoice()
        return True

    @api.model
    def _cron_invoice_subscriptions(self):
        today = fields.Date.context_today(self)
        due = self.search([('sub_state', '=', 'progress'), ('sub_exception', '=', False), ('sub_next_invoice_date', '<=', today)])
        count = 0
        retry = self.browse()
        for order in due:
            try:
                with self.env.cr.savepoint():
                    while order.sub_next_invoice_date and order.sub_next_invoice_date <= today and order.sub_state == 'progress' and order._sub_serves(order.sub_next_invoice_date):
                        order._sub_create_invoice()
                        count += 1
                        if count > 5000:
                            break
            except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY as exc:
                # gangguan sesaat, bukan masalah kontrak: savepoint sudah membatalkan fakturnya, ulangi di transaksi baru
                _logger.info('Penagihan langganan %s ditunda karena bentrok transaksi: %s', order.name, exc)
                retry |= order
            except Exception as exc:  # noqa: BLE001
                order.sub_exception = True
                order.message_post(body=self.env._('Penagihan otomatis gagal; kontrak ditandai pengecualian: %s', exc))
                order._sub_tell_exception(self.env._('Penagihan otomatis gagal: %s', exc))
        if retry:
            self.env.ref('clickerp_subscriptions.cron_invoice')._trigger(at=fields.Datetime.now() + timedelta(minutes=RETRY_MINUTES))
        return count

    @api.model
    def _cron_auto_close_and_scheduled(self):
        today = fields.Date.context_today(self)
        closed = 0
        # penutupan terjadwal
        for order in self.search([('sub_state', '=', 'progress'), ('sub_close_date', '!=', False), ('sub_close_date', '<=', today)]):
            order._sub_churn(order.sub_close_reason_id or self.env.ref('clickerp_subscriptions.reason_other'))
            closed += 1
        # tutup otomatis karena faktur belum dibayar
        for order in self.search([('sub_state', '=', 'progress'), ('sub_exception', '=', False), ('plan_id.auto_close_days', '>', 0)]):
            limit = today - timedelta(days=order.plan_id.auto_close_days)
            unpaid = order.sub_invoice_ids.filtered(lambda m: m.state == 'posted' and m.payment_state in ('not_paid', 'partial')
                                                    and m.invoice_date_due and m.invoice_date_due < limit)
            if unpaid:
                order._sub_churn(self.env.ref('clickerp_subscriptions.reason_unpaid'))
                closed += 1
        return closed

    # ------------------------------------------------------------------ penutupan, jeda, buka kembali
    def _sub_churn(self, reason):
        self.ensure_one()
        self._sub_close(reason, None)

    def _sub_close(self, reason, close_date, log=True):
        self.ensure_one()
        mrr = self.sub_mrr
        is_renewal = reason == self.env.ref('clickerp_subscriptions.reason_renewed', raise_if_not_found=False)
        self.write({'sub_state': 'closed' if is_renewal else 'churn', 'sub_close_reason_id': reason.id,
                    'sub_close_date': close_date or fields.Date.context_today(self), 'sub_next_invoice_date': False})
        self.sub_mrr_at_close = mrr
        self.message_post(body=self.env._('Langganan ditutup. Alasan: %s', reason.name))
        if log and not is_renewal:
            self.env['clickerp.subscription.log'].sudo().create({
                'order_id': self.id, 'event': 'churn', 'mrr_change': -mrr, 'mrr_after': 0.0, 'plan_id': self.plan_id.id,
                'partner_id': self.partner_id.id, 'company_id': self.company_id.id})

    sub_mrr_at_close = fields.Monetary('MRR Saat Ditutup', copy=False, currency_field='currency_id')

    def action_sub_close(self, reason=None, close_date=None):
        """Tutup langganan. Wajib sudah pernah ditagih (bila belum, gunakan Batalkan)."""
        for rec in self:
            if rec.sub_state not in ('progress', 'paused'):
                raise UserError(self.env._('Hanya langganan Dalam Proses atau Dijeda yang dapat ditutup.'))
            if not rec.sudo().sub_invoice_ids:      # fakturnya sering atas nama petugas penagihan, jadi tidak terbaca oleh salesnya
                raise UserError(self.env._('Langganan harus sudah ditagih sebelum ditutup; langganan yang belum ditagih dapat dibatalkan.'))
            if not reason:
                raise UserError(self.env._('Pilih alasan penutupan.'))
            reason_rec = reason if hasattr(reason, '_name') else self.env['clickerp.subscription.close.reason'].browse(reason)
            if close_date and fields.Date.to_date(close_date) > fields.Date.context_today(rec):
                rec.write({'sub_close_date': close_date, 'sub_close_reason_id': reason_rec.id})
                rec.message_post(body=self.env._('Penutupan dijadwalkan pada %s.', close_date))
            else:
                rec._sub_close(reason_rec, None)
        return True

    def action_sub_pause(self):
        for rec in self:
            if rec.sub_state != 'progress':
                raise UserError(self.env._('Hanya langganan Dalam Proses yang dapat dijeda.'))
            rec.write({'sub_state': 'paused', 'sub_pause_date': fields.Date.context_today(rec)})
        return True

    def action_sub_resume(self):
        for rec in self:
            if rec.sub_state != 'paused':
                raise UserError(self.env._('Langganan tidak sedang dijeda.'))
        missed = self.filtered(lambda o: o.sub_next_invoice_date and o.sub_next_invoice_date < fields.Date.context_today(o))
        if missed and len(self) > 1:
            raise UserError(self.env._('Ada periode yang belum ditagih selama jeda: %s. Lanjutkan kontrak ini satu per satu.', ', '.join(missed.mapped('name'))))
        if missed:
            return self.env['clickerp.subscription.resume.wizard']._ask(self)
        self._sub_resume()
        return True

    def _sub_resume(self, start=None):
        """Lanjutkan. `start` memulai penagihan dari tanggal itu, sehingga masa jeda sebelumnya tidak ditagih."""
        for rec in self:
            vals = {'sub_state': 'progress', 'sub_pause_date': False}
            if start:
                vals.update(sub_next_invoice_date=start, sub_prorate_next=rec.plan_id.align_period_start)
            rec.write(vals)

    def action_sub_reopen(self):
        for rec in self:
            if rec.sub_state not in ('churn', 'closed'):
                raise UserError(self.env._('Hanya langganan Berhenti atau Ditutup yang dapat dibuka kembali.'))
            if rec.sub_state == 'closed' and rec.sub_close_reason_id == self.env.ref('clickerp_subscriptions.reason_renewed', raise_if_not_found=False):
                raise UserError(self.env._('Langganan yang sudah diperpanjang tidak dapat dibuka kembali; gunakan langganan perpanjangannya.'))
            rec.write({'sub_state': 'progress', 'sub_close_date': False, 'sub_close_reason_id': False,
                       'sub_next_invoice_date': fields.Date.context_today(rec), 'sub_payment_failed': False, 'sub_exception': False})
            rec._log('reopen', rec.sub_mrr)
        return True

    def action_sub_cancel_unbilled(self):
        for rec in self:
            if rec.sudo().sub_invoice_ids:
                raise UserError(self.env._('Langganan yang sudah ditagih tidak dapat dibatalkan; gunakan Tutup.'))
            rec.write({'sub_state': 'closed', 'sub_next_invoice_date': False})
            rec._action_cancel()
        return True

    # ------------------------------------------------------------------ penagihan terhenti
    def write(self, vals):
        res = super().write(vals)
        if vals.get('sub_exception') is False or vals.get('sub_state') in ('churn', 'closed'):
            kind = self.env.ref(TODO)
            self.sudo().activity_ids.filtered(lambda a: a.activity_type_id == kind).unlink()
        return res

    def _sub_exception_users(self):
        """Penjualnya, ditambah satu orang yang berhak melanjutkan penagihan bila penjualnya tidak berhak."""
        self.ensure_one()
        usable = lambda u: u.active and not u.share and not u._is_superuser() and self.company_id in u.company_ids
        managers = self.env.ref('clickerp_subscriptions.group_subscription_manager').sudo().all_user_ids.filtered(usable)
        seller = self.sudo().user_id.filtered(usable)
        return seller | (seller & managers or self.sudo().team_id.user_id & managers or managers[:1])

    def _sub_tell_exception(self, reason):
        for order in self:
            told = order.sudo().activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref(TODO)).user_id
            for user in order._sub_exception_users() - told:
                order.sudo().activity_schedule(TODO, user_id=user.id, date_deadline=order.company_id._clickerp_local_day(), summary=self.env._('Penagihan langganan terhenti: %s', order.partner_id.display_name),
                                               note=Markup('<p>%s</p>') % reason)

    def action_mark_payment_failed(self):
        for rec in self:
            rec.write({'sub_payment_failed': True, 'sub_exception': True})
            text = self.env._('Pembayaran gagal: penagihan otomatis dihentikan sampai kontrak dikeluarkan dari pengecualian.')
            rec.message_post(body=text)
            rec._sub_tell_exception(text)
        return True

    def action_clear_exception(self):
        self.write({'sub_exception': False, 'sub_payment_failed': False})
        return True

    # ------------------------------------------------------------------ perpanjangan dan upsell
    def action_sub_renew(self):
        self.ensure_one()
        if self.sub_state not in ('progress', 'paused') or not self.sudo().sub_invoice_ids:
            raise UserError(self.env._('Perpanjangan memerlukan langganan Dalam Proses yang sudah ditagih.'))
        new = self.with_context(sub_renewal=True).copy({'sub_kind': 'renewal', 'sub_origin_id': self.id, 'sub_state': 'draft', 'plan_id': self.plan_id.id}).with_context(sub_renewal=False)
        body = self.env._('Penawaran perpanjangan dari %s.', self.name)
        left = (self.order_line - self._sub_renewable_lines()).filtered(lambda l: not l.display_type and l.product_id and not l.is_downpayment)
        if left:
            body += ' ' + self.env._('Biaya sekali bayar tidak ikut: %s.', ', '.join(left.product_id.mapped('name')))
        new.message_post(body=body)
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': new.id, 'view_mode': 'form'}

    def _sub_renewable_lines(self):
        """Baris yang ikut diperpanjang: yang berulang, beserta judul dan catatannya. Bagian yang isinya hanya biaya sekali bayar ditinggalkan."""
        self.ensure_one()
        recurring = lambda l: l.product_id.product_tmpl_id.clickerp_recurring or l.linked_line_id.product_id.product_tmpl_id.clickerp_recurring
        if not self.order_line.filtered(recurring):
            return self.order_line
        blocks = [self.env['sale.order.line']]
        for line in self.order_line:
            if line.display_type in ('line_section', 'line_subsection'):
                blocks.append(self.env['sale.order.line'])
            blocks[-1] |= line
        keep = self.env['sale.order.line']
        for block in blocks:
            products = block.filtered('product_id')
            if not products or products.filtered(recurring):
                keep |= block.filtered(lambda l: l.display_type or recurring(l))
        return keep

    def _get_copiable_order_lines(self):
        lines = super()._get_copiable_order_lines()
        return lines & self._sub_renewable_lines() if self.env.context.get('sub_renewal') else lines

    def action_sub_upsell(self):
        self.ensure_one()
        if self.sub_state != 'progress' or not self.sudo().sub_invoice_ids:
            raise UserError(self.env._('Pesanan langganan harus sudah ditagih sebelum dapat di-upsell.'))
        new = self.env['sale.order'].create({
            'partner_id': self.partner_id.id, 'plan_id': self.plan_id.id, 'sub_kind': 'upsell', 'sub_origin_id': self.id,
            'pricelist_id': self.pricelist_id.id, 'payment_term_id': self.payment_term_id.id, 'company_id': self.company_id.id,
            'partner_invoice_id': self.partner_invoice_id.id, 'partner_shipping_id': self.partner_shipping_id.id,
            'fiscal_position_id': self.fiscal_position_id.id, 'team_id': self.team_id.id, 'user_id': self.user_id.id})
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': new.id, 'view_mode': 'form'}

    def _sub_confirm_upsell(self):
        """Upsell dikonfirmasi: tagih prorata sisa periode lalu gabungkan baris ke langganan asal."""
        self.ensure_one()
        origin = self.sub_origin_id
        if not origin or origin.sub_state != 'progress':
            raise UserError(self.env._('Langganan asal tidak lagi Dalam Proses.'))
        today = fields.Date.context_today(self)
        next_date = origin.sub_next_invoice_date or today
        period_days = ((next_date - origin.plan_id._delta()) and (next_date - (next_date - origin.plan_id._delta())).days) or 1
        remaining = max((next_date - today).days, 0)
        factor = min(remaining / period_days, 1.0)
        before = origin.sub_mrr
        lines = self._sub_invoice_lines(first=True, factor=factor, only_services=True)
        if lines and factor > 0:
            move = self.env['account.move'].create({
                'move_type': 'out_invoice', 'partner_id': origin.partner_id.id, 'invoice_date': today, 'invoice_origin': self.name,
                'clickerp_subscription_id': origin.id, 'currency_id': origin.currency_id.id, 'company_id': origin.company_id.id, 'invoice_line_ids': lines})
            move.action_post()
            origin.message_post(body=self.env._('Faktur upsell %(f)s (prorata %(p).0f%%).', f=move.name, p=factor * 100))
        for line in self.order_line.filtered(lambda l: not l.display_type and l.product_id):
            line.copy({'order_id': origin.id})
        origin.invalidate_recordset(['sub_mrr', 'sub_arr'])
        origin._compute_mrr()
        diff = origin.sub_mrr - before
        origin._log('expansion' if diff >= 0 else 'contraction', diff)
        self.write({'sub_state': 'merged', 'invoicing_closed': True})
        self.message_post(body=self.env._('Digabung ke langganan %s.', origin.name))

    def action_open_sub_invoices(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Faktur Langganan'), 'res_model': 'account.move',
                'view_mode': 'list,form', 'domain': [('clickerp_subscription_id', '=', self.id)]}

    def action_open_sub_children(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Riwayat Perpanjangan/Upsell'), 'res_model': 'sale.order',
                'view_mode': 'list,form', 'domain': [('sub_origin_id', '=', self.id)]}


class SubscriptionCloseWizard(models.TransientModel):
    _name = 'clickerp.subscription.close.wizard'
    _description = 'Wizard Tutup Langganan'

    order_id = fields.Many2one('sale.order', required=True, default=lambda s: s.env.context.get('active_id'))
    reason_id = fields.Many2one('clickerp.subscription.close.reason', 'Alasan', required=True, domain=[('is_system', '=', False)])
    at_end_of_period = fields.Boolean('Tutup di Akhir Periode Berjalan', default=True)

    def action_close(self):
        self.ensure_one()
        when = self.order_id.sub_next_invoice_date if self.at_end_of_period else None
        self.order_id.action_sub_close(self.reason_id, when)
        return {'type': 'ir.actions.act_window_close'}
