from odoo import Command

from odoo.addons.clickerp_order_supply.tests.common import SupplyCase


class StageCase(SupplyCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Control = cls.env['clickerp.sale.control'].sudo()
        cls.control = Control._for(cls.company) or Control.create({'company_id': cls.company.id})
        cls.control.write({'payment_term_id': False, 'dp_percent': 0, 'stage_ready_rule': 'available', 'stage_hold_delivery': False, 'stage_customer': 'draft',
                           'lead_from': 'confirm', 'lead_remind_days': 3, 'dp_hold_delivery': False, 'dp_hold_purchase': False})
        cls.company.install_billing_user_id = cls.accountant
        cls.half = cls.term('Uji DP 50 siap 50', (50, 'order', 0), (50, 'ready', 0))
        cls.cable.invoice_policy = 'order'
        cls.bank = cls.env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', cls.company.id)], limit=1)

    @classmethod
    def term(cls, name, *rows):
        return cls.env['account.payment.term'].create({'name': name, 'line_ids': [
            Command.create({'value': 'percent', 'value_amount': share, 'stage_event': event, 'nb_days': days}) for share, event, days in rows]})

    def staged(self, term=None, qty=2, product=None, confirm=True, **vals):
        order = self.sell({product or self.cable: qty}, confirm=False, payment_term_id=(term or self.half).id, prepayment_percent=0, **vals)
        order.order_line.tax_ids = [Command.clear()]
        if confirm:
            order.action_confirm()
        return order

    def states(self, order):
        self.env.flush_all()
        self.env.invalidate_all()
        return order.pay_stage_ids.sorted('sequence').mapped('state')

    def bill_stage(self, order):
        action = order.with_user(self.accountant).action_bill_stage()
        invoice = self.env['account.move'].browse(action['res_id'])
        self.assertEqual(invoice.state, 'draft', 'faktur tetap disahkan orang')
        invoice.action_post()
        return invoice

    def pay(self, invoice):
        line = invoice.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable')
        entry = self.env['account.move'].create({'journal_id': self.bank.id, 'line_ids': [
            Command.create({'account_id': self.bank.default_account_id.id, 'debit': invoice.amount_residual}),
            Command.create({'account_id': line.account_id[:1].id, 'credit': invoice.amount_residual, 'partner_id': line.partner_id[:1].id})]})
        entry.action_post()
        (line | entry.line_ids.filtered(lambda l: l.account_id == line.account_id[:1])).reconcile()
        self.env['sale.order']._cron_sync_stages()

    def tasks(self, order, code=None):
        return self.env['project.task'].sudo().search([('pi_origin_model', '=', 'sale.order'), ('pi_origin_id', '=', order.id), ('pi_task_code', '=like', code or 'pay_stage_%')])
