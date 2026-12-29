"""Tahap pembayaran satu pesanan, terkunci saat pesanannya dikonfirmasi.

Yang disimpan hanya kejadian dan bagiannya. Sudah ditagih dan sudah dibayar dibaca dari faktur dan pembayaran pesanannya secara
berurutan: uang yang masuk menutup tahap pertama dulu, lalu berikutnya."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .term import EVENTS

STATES = [('waiting', 'Menunggu'), ('to_bill', 'Siap ditagih'), ('billed', 'Menunggu pembayaran'), ('paid', 'Lunas')]
WRITE_DENIED_MODELS.add('clickerp.sale.stage')


def percent(share):
    return f'{share * 100:.2f}'.rstrip('0').rstrip('.') + '%'


class SaleStage(models.Model):
    _name = 'clickerp.sale.stage'
    _description = 'Tahap Pembayaran'
    _order = 'order_id desc, sequence, id'
    _rec_name = 'name'

    order_id = fields.Many2one('sale.order', 'Pesanan', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='order_id.company_id', store=True)
    currency_id = fields.Many2one(related='order_id.currency_id')
    partner_id = fields.Many2one(related='order_id.partner_id', store=True, string='Pelanggan')
    user_id = fields.Many2one(related='order_id.user_id', store=True, string='Salesperson')
    sequence = fields.Integer('Tahap', readonly=True)
    event = fields.Selection(EVENTS, 'Ditagih Saat', required=True, readonly=True)
    share = fields.Float('Bagian', required=True, readonly=True, digits=(16, 6))
    days = fields.Integer('Tempo (hari)', readonly=True)
    name = fields.Char('Keterangan', compute='_compute_name')
    amount = fields.Monetary('Nilai', compute='_compute_state', store=True, compute_sudo=True)
    state = fields.Selection(STATES, 'Status', compute='_compute_state', store=True, compute_sudo=True, index='btree_not_null')
    reached_at = fields.Datetime('Tercapai Pada', readonly=True)
    reached_uid = fields.Many2one('res.users', 'Ditandai Oleh', readonly=True, help='Terisi bila ditandai orang, bukan sistem.')
    due_date = fields.Date('Jatuh Tempo', compute='_compute_due_date', store=True)
    told_paid = fields.Boolean(readonly=True)       # sales dan Gudang sudah dikabari uangnya masuk

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Tahap pembayaran dibuat sendiri dari termin pesanannya.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Tahap pembayaran terkunci. Ubah terminnya lewat “Ajukan Termin”.'))
        return super().write(vals)

    def unlink(self):
        if not is_internal(self.env):
            raise AccessError(self.env._('Tahap pembayaran terkunci. Ubah terminnya lewat “Ajukan Termin”.'))
        return super().unlink()

    @api.depends('share', 'event', 'days')
    @api.depends_context('lang')
    def _compute_name(self):
        for stage in self:
            stage.name = self.env['sale.order']._stage_label(stage.event, stage.share, stage.days)

    @api.depends('reached_at', 'days')
    def _compute_due_date(self):
        for stage in self:
            stage.due_date = stage.reached_at and stage.order_id.company_id._clickerp_local_day(stage.reached_at) + timedelta(days=stage.days)

    @api.depends('share', 'reached_at', 'told_paid', 'order_id.state', 'order_id.amount_total', 'order_id.pay_stage_ids.share', 'order_id.transaction_ids.state',
                 'order_id.order_line.invoice_lines.parent_state', 'order_id.order_line.invoice_lines.move_id.amount_residual')
    def _compute_state(self):
        for order, stages in self.grouped('order_id').items():
            currency = order.currency_id
            _required, billed, paid = order._dp_figures()
            credited, before, share = order._stage_credited(), 0.0, 0.0
            for stage in order.pay_stage_ids.sorted('sequence'):
                share += stage.share
                until = order.amount_total if stage == order.pay_stage_ids.sorted('sequence')[-1:] else currency.round(order.amount_total * share)
                if stage in stages:
                    stage.amount = until - before
                    if order.state != 'sale':
                        stage.state = False
                    elif currency.compare_amounts(paid, until) >= 0 or stage.told_paid and currency.compare_amounts(paid + credited, until) >= 0:
                        stage.state = 'paid'
                    elif currency.compare_amounts(billed, until) >= 0:
                        stage.state = 'billed'
                    else:
                        stage.state = 'to_bill' if stage.reached_at else 'waiting'
                before = until

    # ------------------------------------------------------------------ kejadian
    def _before_shipping(self):
        """Tahap yang seharusnya lunas sebelum barang berangkat, selain uang muka yang sudah punya pemeriksaannya sendiri."""
        return self.filtered(lambda s: not s.days and s.event in ('ready', 'ship'))

    def _reach(self, user=None):
        for stage in self.filtered(lambda s: not s.reached_at):
            internal(stage).write({'reached_at': fields.Datetime.now(), 'reached_uid': user.id if user else False})
            stage._tell_reached()

    def action_mark_reached(self):
        """Untuk jasa, barang titipan, atau kejadian yang tidak terlihat sistem. Nama penandanya tercatat."""
        self.ensure_one()
        self.order_id.check_access('read')
        if not any(self.env.user.has_group(group) for group in ('sales_team.group_sale_manager', 'account.group_account_invoice')):
            raise AccessError(self.env._('Tahap pembayaran hanya dapat ditandai Manajer Penjualan atau Keuangan.'))
        if self.state != 'waiting':
            raise UserError(self.env._('Tahap ini sudah berjalan. Muat ulang halamannya.'))
        self.order_id.sudo().message_post(body=self.env._('Tahap “%s” ditandai tercapai.', self.name), author_id=self.env.user.partner_id.id)
        self.sudo()._reach(self.env.user)
        return True

    def _tell_reached(self):
        """Keuangan mendapat tugas menagih, sales dikabari, dan pelanggan menurut pengaturan perusahaan."""
        self.ensure_one()
        order, _ = self.order_id.sudo(), self.env._
        if self.state != 'to_bill':
            return
        why = dict(self._fields['event']._description_selection(self.env))[self.event].lower()
        Service, users = self.env['clickerp.task.service'].sudo(), order.company_id._install_billing_users()
        if not (self.event == 'handover' and Service._open_task(order, 'install_handover')):
            Service.create_task(order, _('Tagih %(share)s %(order)s: %(why)s', share=percent(self.share), order=order.name, why=why), users=users, code=self._task_code(),
                                deadline=order.company_id._clickerp_local_day(), note=_('Tahap %(n)s dari %(all)s. Buka pesanannya, lalu klik “Buat Faktur Tahap”.', n=self.sequence, all=len(order.pay_stage_ids)))
        if self.event == 'order':
            return
        partners = (order.user_id - users).partner_id
        order.message_post(body=_('Tahap pembayaran tercapai: %s. Keuangan sudah diberi tugas menagihnya.', self.name), partner_ids=partners.ids,
                           message_type='comment', subtype_xmlid='mail.mt_note')
        if self.event in ('ready', 'ship'):
            order._stage_tell_customer(self)

    def _task_code(self):
        self.ensure_one()
        return f'pay_stage_{self.event}_{self.days}'

    def _close_told(self):
        """Tugas menagih ditutup begitu fakturnya terbit; begitu lunas, sales dan Gudang tahu barangnya boleh berangkat."""
        Service = self.env['clickerp.task.service'].sudo()
        for stage in self.filtered(lambda s: s.state in ('billed', 'paid')):
            task = Service._open_task(stage.order_id, stage._task_code())
            if task:
                task.with_context(closed_by_origin=True).write({'state': '1_done'})
        for order, stages in self.filtered(lambda s: s.state == 'paid' and not s.told_paid).grouped('order_id').items():
            internal(stages).write({'told_paid': True})
            if not (stages._before_shipping() or order.pay_stage_strict) or order._stage_unpaid() | order._stage_unpaid(held=True):
                continue
            body = self.env._('Pembayaran sebelum kirim untuk %s sudah lunas. Barangnya boleh dikirim.', order.name)
            order.message_post(body=body, partner_ids=order.user_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')
            for picking in order.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state not in ('done', 'cancel')):
                picking.message_post(body=body, partner_ids=picking.user_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    def action_open_order(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.order_id.id, 'views': [(False, 'form')], 'name': self.order_id.display_name}


class TaskService(models.AbstractModel):
    _inherit = 'clickerp.task.service'

    @api.model
    def _open_task(self, record, code):
        return self.env['project.task'].sudo().search([('pi_origin_model', '=', record._name), ('pi_origin_id', '=', record.id), ('pi_task_code', '=', code),
                                                       ('state', 'not in', ('1_done', '1_canceled'))], limit=1)
