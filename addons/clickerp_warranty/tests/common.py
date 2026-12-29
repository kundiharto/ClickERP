from datetime import datetime, timedelta

from dateutil.relativedelta import relativedelta

from odoo.tests import new_test_user

from odoo.addons.clickerp_helpdesk_stock.tests.common import AssetCommon


class WarrantyCommon(AssetCommon):
    """Kartu garansi, tiket, dan perbaikannya lewat pemakai biasa."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company, cls.today = cls.env.company, cls.env.company._clickerp_local_day()
        cls.chief = new_test_user(cls.env, 'klaim_manajer', 'clickerp_helpdesk.group_helpdesk_manager,stock.group_stock_user', name='Manajer Layanan')
        cls.keeper = new_test_user(cls.env, 'klaim_gudang', 'stock.group_stock_user', name='Gudang Klaim')
        cls.policy = cls.env['clickerp.warranty.policy']._for(cls.company)
        cls.policy.write({'track': 'all', 'remind_min': 0, 'portal': False, 'quote_terms': 'none', 'covered_text': False, 'excluded_text': False, 'repeat_count': 2, 'repeat_months': 12, 'term_ids': [(5,)]})
        cls.team.stage_ids = cls.env['clickerp.helpdesk.stage'].create([{'name': 'Baru Uji', 'sequence': 1}, {'name': 'Selesai Uji', 'sequence': 90, 'fold': True}])
        cls.Unit, cls.Ticket = cls.env['clickerp.customer.unit'], cls.env['clickerp.helpdesk.ticket']

    def card(self, serial='KL-1', months=6, product=None, partner=None, **vals):
        moment = self.today - relativedelta(months=months)
        product = product or self.device
        _order, picking = self.deliver(partner or self.customer, product, serial if product == self.device else None, date=datetime(moment.year, moment.month, moment.day, 3), **vals)
        self.Unit._sync_deliveries(self.company)
        return self.Unit.search([('picking_id', '=', picking.id)])

    def ask_repair(self, ticket):
        self.env['clickerp.repair.request'].with_user(self.agent).create({'ticket_id': ticket.id}).action_confirm()
        return ticket.sudo().repair_ids[:1]

    def finish(self, repair, parts=None):
        for product, qty in (parts or {}).items():
            self.env['stock.move'].create({'repair_id': repair.id, 'repair_line_type': 'add', 'product_id': product.id, 'product_uom_qty': qty})
        repair.action_validate()
        for move in repair.move_ids:
            move.write({'quantity': move.product_uom_qty, 'picked': True})
        repair.action_repair_done()
        self.assertEqual(repair.state, 'done')

    def aged(self, ticket, days):
        self.env.flush_all()
        self.env.cr.execute('UPDATE clickerp_helpdesk_ticket SET create_date = %s WHERE id = %s', (datetime.now() - timedelta(days=days), ticket.id))
        ticket.invalidate_recordset()
        return ticket

    def refuse(self, ticket, reason=None, note=False):
        action = ticket.with_user(self.chief).action_change_repair_warranty()
        wizard = self.env[action['res_model']].with_user(self.chief).browse(action['res_id'])
        wizard.write({'covered': False, 'reject_id': (reason or self.env.ref('clickerp_warranty.reason_seal')).id, 'reason': note})
        wizard.action_confirm()
