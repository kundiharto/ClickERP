"""Tahap pembayaran di pesanan: dibuat saat dikonfirmasi, ditandai saat kejadiannya terjadi, dan ditagih satu tahap sekali klik."""
import logging

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_pi_core.models.util import internal

from .stage import percent

BATCH = 100
_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    pay_stage_ids = fields.One2many('clickerp.sale.stage', 'order_id', 'Tahap Pembayaran', readonly=True)
    pay_stage_plan = fields.Char('Jadwal Bayar', compute='_compute_pay_stage_plan')
    pay_stage_next_id = fields.Many2one('clickerp.sale.stage', compute='_compute_pay_stage_next', compute_sudo=True)
    pay_stage_next = fields.Char('Tahap Siap Ditagih', compute='_compute_pay_stage_next', compute_sudo=True)
    pay_stage_tell = fields.Boolean(compute='_compute_pay_stage_next', compute_sudo=True)      # barang siap dan belum lunas: pelanggan perlu dikabari
    pay_stage_strict = fields.Boolean(readonly=True, copy=False)      # terminnya memuat “Sebelum dikirim”; tetap berlaku walau DP-nya dinaikkan sampai 100%
    stage_told_at = fields.Datetime('Pelanggan Dikabari Barang Siap', readonly=True, copy=False)

    # ------------------------------------------------------------------ bacaan
    @api.model
    def _stage_label(self, event, share, days):
        name = dict(self.env['clickerp.sale.stage']._fields['event']._description_selection(self.env))[event].lower()
        name = {'order': self.env._('saat pesanan dikonfirmasi'), 'ready': self.env._('saat barang siap'), 'ship': self.env._('sebelum barang dikirim')}.get(event, name)
        return self.env._('%(share)s %(when)s, tempo %(days)s hari', share=percent(share), when=name, days=days) if days else f'{percent(share)} {name}'

    @api.model
    def _stage_label_english(self, event, share, days):
        """Untuk surat berbahasa Inggris; teks di layar tetap lewat `_stage_label`."""
        when = {'order': 'on order confirmation', 'ready': 'when the goods are ready', 'ship': 'before shipping', 'delivered': 'after delivery', 'handover': 'after the handover report'}[event]
        return f'{percent(share)} {when}' + (f', due in {days} day{"" if days == 1 else "s"}' if days else '')

    def _stage_plan(self):
        """Rencana tahap menurut termin dan DP yang sekarang; kosong bila terminnya tidak bertahap."""
        self.ensure_one()
        term = self.payment_term_id.sudo()
        return term._stage_plan(self.prepayment_percent) if term.is_staged else []

    @api.depends('payment_term_id', 'prepayment_percent', 'payment_term_id.is_staged')
    @api.depends_context('lang')
    def _compute_pay_stage_plan(self):
        for order in self:
            order.pay_stage_plan = '; '.join(order._stage_label(*row) for row in order._stage_plan()) or False

    @api.depends('pay_stage_ids.state', 'stage_told_at')
    def _compute_pay_stage_next(self):
        for order in self:
            stage = order.pay_stage_ids.sorted('sequence').filtered(lambda s: s.state == 'to_bill')[:1]
            order.pay_stage_next_id = stage
            order.pay_stage_next = f'{stage.name} ({formatLang(self.env, stage.amount, currency_obj=order.currency_id)})' if stage else False
            order.pay_stage_tell = not order.stage_told_at and any(s.reached_at and s.state != 'paid' for s in order.pay_stage_ids._before_shipping())

    def _stage_unpaid(self, held=None):
        """Tahap yang seharusnya sudah lunas sebelum barang berangkat. `held=True`: hanya yang menahan pengiriman."""
        self.ensure_one()
        stages = self.sudo().pay_stage_ids
        if held:
            strict = self.sudo().pay_stage_strict
            if not strict and not (stages._before_shipping() and self.env['clickerp.sale.control']._for(self.company_id).stage_hold_delivery):
                return stages.browse()
            stages = stages.filtered(lambda s: s.event == 'order' and not s.days) | stages._before_shipping()
        else:
            stages = stages._before_shipping()
        return stages.filtered(lambda s: s.state != 'paid')

    def _stage_credited(self):
        """Nilai nota kredit yang sudah terbit untuk pesanan ini. Barang yang diretur tidak ditagih lagi sebagai tahap."""
        self.ensure_one()
        lines = self.sudo().order_line.invoice_lines.filtered(lambda l: l.parent_state == 'posted' and l.move_id.move_type == 'out_refund')
        return sum(line.currency_id._convert(line.price_total, self.currency_id, line.company_id, line.move_id.invoice_date or line.date, round=False) for line in lines)

    # ------------------------------------------------------------------ terkunci saat dikonfirmasi
    def _action_confirm(self):
        out = super()._action_confirm()
        # Pesanan yang pernah batal mulai dari awal: kejadian dan kabar lamanya tidak berlaku lagi.
        self.sudo().filtered(lambda o: o.stage_told_at or o.lead_start_at or o.lead_told_date).write({'stage_told_at': False, 'lead_start_at': False, 'lead_told_date': False})
        self._stage_build(fresh=True)
        return out

    def write(self, vals):
        before = {order: order._stage_plan() for order in self if order.state == 'sale'} if {'payment_term_id', 'prepayment_percent', 'prepayment_amount'} & set(vals) else {}
        out = super().write(vals)
        changed = self.filtered(lambda o: o in before and o.state == 'sale' and o._stage_plan() != before[o])
        if changed:
            changed._stage_build()
        return out

    def _stage_build(self, fresh=False):
        """Susun ulang dari terminnya. Tahap yang kejadiannya sudah tercapai tetap tercapai."""
        Stage = internal(self.env['clickerp.sale.stage'].sudo())
        for order in self.sudo():
            old = {} if fresh else {stage.event: (stage.reached_at, stage.reached_uid.id) for stage in order.pay_stage_ids if stage.reached_at}
            order.pay_stage_strict = order.payment_term_id.is_staged and order.payment_term_id._stage_strict()
            internal(order.pay_stage_ids).unlink()
            Stage.create([{'order_id': order.id, 'sequence': number, 'event': event, 'share': share, 'days': days,
                           'reached_at': old.get(event, (False, False))[0], 'reached_uid': old.get(event, (False, False))[1]}
                          for number, (event, share, days) in enumerate(order._stage_plan(), 1)])
        self._sync_stages()

    # ------------------------------------------------------------------ kejadian
    def _stage_events(self):
        """Kejadian yang sudah terjadi pada pesanan ini."""
        self.ensure_one()
        events = {'order'} if self.state == 'sale' else set()
        if self._stage_goods_ready():
            events |= {'ready', 'ship'}
        lines = self.order_line.filtered(lambda l: l.product_id and not l.display_type and not l.is_downpayment and l.product_uom_qty > 0 and not l._is_delivery())
        lines = lines.filtered(lambda l: l.product_id.type == 'consu') or lines       # ongkos kirim, diskon, dan jasa tidak ditunggu bila ada barangnya
        if lines and all(l.product_uom_id.compare(l.qty_delivered, l.product_uom_qty) >= 0 for l in lines):
            events |= {'ready', 'ship', 'delivered'}
        if self.install_project_id.install_handover_date:
            events.add('handover')
        return events

    def _stage_goods_ready(self):
        """Semua barang yang belum terkirim sudah siap menurut arti yang dipilih perusahaan. Pesanan tanpa barang stok ditandai orang."""
        self.ensure_one()
        moves = self.order_line.move_ids
        waiting = moves._supply_waiting()
        if not waiting:
            return False
        if any(m.state != 'assigned' or m.product_id.uom_id.compare(m._supply_left(), 0) > 0 for m in waiting):
            return False
        rule = self.env['clickerp.sale.control']._for(self.company_id).stage_ready_rule or 'available'
        pickings = waiting.picking_id
        if rule == 'checked':
            return not any(check.required and check.quality_state != 'pass' and check.fail_action != 'release' for check in pickings.quality_check_ids)
        if rule == 'packed':
            # Pengiriman bertahap: tinggal menunggu berangkat. Pengiriman satu langkah: tiap barisnya sudah masuk kemasan.
            staged = all(m.picking_code == 'outgoing' and m.move_orig_ids for m in waiting)
            return staged or all(line.result_package_id for line in waiting.move_line_ids)
        return True

    def _sync_stages(self):
        for company, orders in self.sudo().filtered(lambda o: o.state == 'sale' and o.pay_stage_ids).grouped('company_id').items():
            for order in orders.with_company(company):
                order._sync_stage()

    def _sync_stage(self):
        self.ensure_one()
        open_ = self.pay_stage_ids.filtered(lambda s: not s.reached_at)
        if open_:
            events = self._stage_events()
            open_.filtered(lambda s: s.event in events)._reach()
        self._lead_start()
        self.pay_stage_ids._close_told()

    def _sync_ready_date(self):
        out = super()._sync_ready_date()
        self._sync_stages()
        return out

    @api.model
    def _cron_sync_stages(self):
        """Yang tidak punya kejadian sendiri: jasa yang selesai, pemeriksaan mutu, pembayaran yang dicocokkan, dan uang muka yang masuk."""
        Stage = self.env['clickerp.sale.stage'].sudo()
        orders = Stage.search([('order_id.state', '=', 'sale'), '|', ('state', '!=', 'paid'), ('told_paid', '=', False)]).order_id | self._lead_waiting()
        left = len(orders)
        for start in range(0, len(orders), BATCH):
            batch = orders[start:start + BATCH]
            for order in batch:
                try:
                    with self.env.cr.savepoint():       # satu pesanan yang bermasalah tidak menghentikan yang lain
                        order._sync_stages() if order.pay_stage_ids else order._lead_start()
                except Exception:
                    _logger.exception('Tahap pembayaran %s gagal diperiksa', order.name)
                    self.env.invalidate_all()
            left -= len(batch)
            if self.env.context.get('ir_cron_progress_id'):
                self.env['ir.cron']._commit_progress(len(batch), remaining=left)

    # ------------------------------------------------------------------ menagih
    def action_bill_stage(self):
        """Faktur draf untuk tahap yang siap ditagih, lewat pembuat faktur bawaan. Tahap terakhir menjadi faktur penuh yang memotong uang mukanya."""
        self.ensure_one()
        self.check_access('read')
        if not self.env.user.has_group('account.group_account_invoice'):
            raise AccessError(self.env._('Faktur tahap dibuat oleh Keuangan.'))
        self.env.cr.execute('SELECT id FROM sale_order WHERE id = %s FOR UPDATE', [self.id])
        order = self.sudo()
        order.pay_stage_ids.invalidate_recordset()
        stage = order.pay_stage_next_id
        if not stage:
            raise UserError(self.env._('Belum ada tahap yang siap ditagih.'))
        if order.invoice_ids.filtered(lambda m: m.state == 'draft' and m.move_type == 'out_invoice'):
            raise UserError(self.env._('Masih ada faktur draf untuk pesanan ini. Sahkan atau hapus dulu, supaya tidak tertagih dua kali.'))
        stages, currency = order.pay_stage_ids.sorted('sequence'), order.currency_id
        until = sum(stages.filtered(lambda s: s.sequence <= stage.sequence).mapped('amount'))
        amount = currency.round(until - order._dp_figures()[1])
        lines = order.order_line.filtered(lambda l: not l.display_type and not l.is_downpayment and l.product_id)
        whole = stage == stages[-1:] and all(l.product_uom_id.compare(l.qty_to_invoice, l.product_uom_qty - l.qty_invoiced) >= 0 for l in lines)
        Wizard = self.env['sale.advance.payment.inv'].sudo().with_context(active_model='sale.order', active_ids=order.ids, active_id=order.id)
        wizard = Wizard.create({'sale_order_ids': [(6, 0, order.ids)], 'advance_payment_method': 'delivered' if whole else 'fixed', 'fixed_amount': 0.0 if whole else amount,
                                **({'deduct_down_payments': True} if whole else {})})
        invoice = wizard._create_invoices(order)
        invoice.write({'invoice_payment_term_id': False, 'invoice_date_due': max(stage.due_date, self.company_id._clickerp_local_day())})
        order.message_post(body=self.env._('Faktur draf dibuat untuk tahap %(n)s: %(name)s.', n=stage.sequence, name=stage.name), author_id=self.env.user.partner_id.id)
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': invoice[:1].id, 'views': [(False, 'form')], 'name': self.env._('Faktur Tahap')}

    def _prepare_invoice(self):
        """Tahapnya sudah ada di pesanan, jadi fakturnya sendiri tidak dipecah lagi menurut terminnya."""
        values = super()._prepare_invoice()
        if self.payment_term_id.sudo().is_staged:
            values['invoice_payment_term_id'] = False
            due = self.sudo().pay_stage_next_id.due_date
            if due:
                values['invoice_date_due'] = max(due, self.company_id._clickerp_local_day())
        return values

    # ------------------------------------------------------------------ pelanggan
    def _stage_tell_customer(self, stage):
        """Menurut pengaturan: tidak dikabari, tugas untuk sales, atau email langsung."""
        self.ensure_one()
        mode = self.env['clickerp.sale.control']._for(self.company_id).stage_customer or 'draft'
        if mode == 'off' or self.stage_told_at:
            return
        template = self.env.ref('clickerp_payment_stage.mail_goods_ready', raise_if_not_found=False)
        if mode == 'auto' and template and self.partner_id.email:
            try:
                with self.env.cr.savepoint():
                    template.sudo().send_mail(self.id, email_layout_xmlid='mail.mail_notification_light')
                    self.stage_told_at = fields.Datetime.now()
                return
            except Exception:       # templat yang disunting bisa gagal disusun; petugas yang mengabari
                _logger.exception('Kabar barang siap untuk %s gagal dibuat', self.name)
                self.env.invalidate_all()
        if self.activity_ids.filtered(lambda a: a.summary == self.env._('Kabari pelanggan: barangnya siap')):
            return
        self.activity_schedule('mail.mail_activity_data_todo', user_id=(self.user_id or self.env.user).id, summary=self.env._('Kabari pelanggan: barangnya siap'),
                               note=Markup('<p>%s</p>') % self.env._('Klik “Kabari Barang Siap”. Pesannya sudah tersusun, termasuk sisa yang perlu dilunasi.'))

    def _stage_due_amount(self):
        """Yang perlu dibayar pelanggan sebelum barangnya berangkat."""
        self.ensure_one()
        order, stages = self.sudo(), self.sudo().pay_stage_ids.sorted('sequence')
        gate = stages._before_shipping()
        if not gate:
            return 0.0
        until = sum(stages.filtered(lambda s: s.sequence <= gate[-1].sequence).mapped('amount'))
        return max(order.currency_id.round(until - order._dp_figures()[2]), 0.0)

    def action_tell_goods_ready(self):
        """Jendela email bawaan, sudah terisi. Yang mengirim tetap orang."""
        self.ensure_one()
        self.check_access('write')
        template = self.env.ref('clickerp_payment_stage.mail_goods_ready')
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kabari Barang Siap'), 'res_model': 'mail.compose.message', 'view_mode': 'form', 'target': 'new',
                'context': {'default_model': 'sale.order', 'default_res_ids': self.ids, 'default_template_id': template.id, 'default_composition_mode': 'comment',
                            'default_email_layout_xmlid': 'mail.mail_notification_light', 'force_email': True, 'stage_goods_ready': True}}

    def _message_post_after_hook(self, message):
        out = super()._message_post_after_hook(message)
        if self.env.context.get('stage_goods_ready'):
            self._stage_told()
        return out

    def _stage_told(self):
        for order in self.sudo().filtered(lambda o: not o.stage_told_at):
            order.stage_told_at = fields.Datetime.now()
            order.activity_ids.filtered(lambda a: a.summary == order.env._('Kabari pelanggan: barangnya siap')).action_feedback()

    # ------------------------------------------------------------------ surat penawaran
    def _quotation_data(self, proforma=False):
        data, order = super()._quotation_data(proforma=proforma), self.sudo()
        english = data['lang'] == 'en'
        if order.pay_stage_plan and not data['payment_note']:
            plan = '; '.join(order._stage_label_english(*row) for row in order._stage_plan()) if english else order.pay_stage_plan
            data['payment_note'] = plan[:1].upper() + plan[1:]
        if self._lead_from_dp() and any('indent' in (line.quote_stock_status or '').lower() for line in order.order_line):
            data['remarks'] = [*data['remarks'], ('Lead Time', ['Indent days are counted from the receipt of the down payment.']) if english else
                               ('Waktu Tunggu', ['Hari indent dihitung sejak uang muka diterima.'])]
        return data
