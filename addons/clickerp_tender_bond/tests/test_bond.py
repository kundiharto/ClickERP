from ast import literal_eval
from datetime import timedelta
from unittest.mock import patch

from psycopg2 import IntegrityError

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install', 'clickerp_tender_bond')
class TestBond(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'skip_dedupe_check': True, 'skip_duplicate_check': True, 'no_reset_password': True})
        cls.company, cls.today = cls.env.company, cls.env.company._clickerp_local_day()
        sales = 'sales_team.group_sale_salesman_all_leads,base.group_partner_manager'
        cls.ani, cls.budi = [new_test_user(cls.env, f'jaminan_{n.lower()}', sales, name=n) for n in ('Ani', 'Budi')]
        cls.maya = new_test_user(cls.env, 'jaminan_maya', f'{sales},sales_team.group_sale_manager', name='Maya')
        cls.finance = new_test_user(cls.env, 'jaminan_keuangan', 'account.group_account_user,account.group_account_invoice', name='Keuangan')
        cls.keeper = new_test_user(cls.env, 'jaminan_gudang', 'stock.group_stock_user', name='Gudang')
        cls.owner, cls.bank = cls.env['res.partner'].create([{'name': 'Dinas Contoh', 'is_company': True}, {'name': 'Bank Contoh', 'is_company': True}])
        cls.rule = cls.env['clickerp.tender.bond.rule']._for(cls.company)
        cls.rule.write({'finance_user_id': cls.finance.id, 'remind_first': 30, 'remind_last': 7, 'remind_again': 14, 'auto_release': True, 'base_tax': 'total', 'journal_id': False, 'deposit_account_id': False, 'fee_account_id': False,
                        'payment_account_id': False, 'loss_account_id': False})
        cls.bid, cls.performance = cls.env.ref('clickerp_tender_bond.type_bid'), cls.env.ref('clickerp_tender_bond.type_performance')
        cls.Bond = cls.env['clickerp.tender.bond']

    @classmethod
    def books(cls):
        account = lambda code, name, kind: cls.env['account.account'].create({'code': code, 'name': name, 'account_type': kind})      # noqa: E731
        cls.rule.write({'journal_id': cls.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', cls.company.id)], limit=1).id, 'deposit_account_id': account('119901', 'Uang Jaminan', 'asset_current').id,
                        'fee_account_id': account('619901', 'Biaya Provisi', 'expense').id, 'payment_account_id': account('119902', 'Pembayaran Berjalan', 'asset_current').id, 'loss_account_id': account('619902', 'Jaminan Cair', 'expense').id})

    def bond(self, user=None, active=True, **vals):
        bond = self.Bond.with_user(user or self.ani).create({'kind_id': self.bid.id, 'partner_id': self.owner.id, 'issuer_id': self.bank.id, 'number': 'BG-1', 'amount': 1000000, 'date_end': self.today + timedelta(days=90), **vals})
        if active:
            bond.action_activate()
        return bond

    def later(self, days):
        """Hari berjalan, tanpa mengubah tanggal jaminannya."""
        day = self.today + timedelta(days=days)
        return patch.object(self.env.registry['res.company'], '_clickerp_local_day', lambda company, moment=None: day)

    def extend(self, bond, day, **vals):
        return bond._extend({'date_new': day, 'claim_until': False, 'number': False, 'fee': 0, 'deposit': 0, 'note': False, 'files': [], **vals})

    def entry(self, bond, step, post=True):
        """Jurnal yang disiapkan tombolnya, langsung diposting bila diminta."""
        move = self.env['account.move'].browse(getattr(bond.with_user(self.finance), f'action_book_{step}')()['res_id'])
        if post:
            move.action_post()
        return move

    def tasks(self, bond):
        self.env.invalidate_all()
        return bond.sudo().activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref('clickerp_tender_bond.activity_bond'))

    def project(self, stage='procurement', **vals):
        project = self.env['clickerp.market.project'].create({'name': 'Alat Ukur Dinas Contoh', 'end_user_id': self.owner.id, 'need': 'alat ukur', 'value': 200000000, 'user_id': self.ani.id, **vals})
        self.stage(project, stage)
        return project

    def stage(self, project, stage):
        self.env.flush_all()
        self.env.cr.execute('UPDATE clickerp_market_project SET stage = %s WHERE id = %s', [stage, project.id])
        self.env.invalidate_all()

    def order(self, **vals):
        product = self.env['product.product'].create({'name': 'Alat Uji Jaminan', 'type': 'consu', 'is_storable': True, 'list_price': 1000000, 'taxes_id': [Command.clear()]})
        return self.env['sale.order'].create({'partner_id': self.owner.id, 'user_id': self.ani.id, 'order_line': [Command.create({'product_id': product.id, 'product_uom_qty': 10, 'price_unit': 1000000})], **vals})

    # ------------------------------------------------------------------ mencatat
    def test_only_two_things_to_fill(self):
        with Form(self.Bond.with_user(self.ani)) as form:
            form.partner_id = self.owner
        bond = form.record
        self.assertEqual((bond.state, bond.user_id, bond.kind_id, bond.company_id), ('draft', self.ani, self.bid, self.company))
        with self.assertRaisesRegex(UserError, 'Nilai Jaminan'):
            bond.action_activate()

    def test_value_from_the_order_and_the_project(self):
        order = self.order()
        bond = self.Bond.with_user(self.ani).with_context(order.with_user(self.ani)._bond_defaults()).create({'kind_id': self.performance.id})
        self.assertEqual((bond.partner_id, bond.percent, bond.base_amount, bond.amount), (self.owner, 5, order.amount_total, order.amount_total * 0.05))
        project = self.project()
        bond = self.Bond.with_user(self.ani).create({'kind_id': self.performance.id, 'project_id': project.id, 'percent': 2})
        self.assertEqual((bond.partner_id, bond.amount), (self.owner, 4000000))
        bond.write({'amount': 4100000, 'date_end': self.today + timedelta(days=30), 'number': 'X', 'issuer_id': self.bank.id})
        bond.action_activate()
        project.value = 900000000
        self.assertEqual(bond.amount, 4100000, 'yang sudah terbit tidak ikut berubah')
        self.assertEqual(project.with_user(self.ani).bond_count, 1)
        self.assertEqual(project.with_user(self.budi).sudo(False).bond_count, 0)

    def test_order_base_can_exclude_tax(self):
        order = self.order()
        order.order_line.tax_ids = self.env['account.tax'].create({'name': 'PPN uji', 'amount': 10, 'type_tax_use': 'sale'})
        self.assertEqual(self.Bond.create({'kind_id': self.performance.id, 'order_id': order.id}).amount, 550000)
        self.rule.base_tax = 'untaxed'
        self.assertEqual(self.Bond.create({'kind_id': self.performance.id, 'order_id': order.id}).amount, 500000)

    def test_dates_must_make_sense(self):
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            self.bond(date_end=self.today - timedelta(days=5))
        with self.assertRaises(ValidationError):
            self.bond(amount=-1)

    # ------------------------------------------------------------------ hak
    def test_rights(self):
        bond = self.bond()
        self.assertFalse(self.Bond.with_user(self.budi).search([('id', '=', bond.id)]))
        for user in (self.finance, self.maya):
            self.assertTrue(self.Bond.with_user(user).search([('id', '=', bond.id)]))
        for user in (self.budi, self.keeper):
            with self.assertRaises(AccessError):
                bond.with_user(user).read(['amount'])
        with self.assertRaises(AccessError):
            bond.write({'state': 'returned'})
        with self.assertRaises(UserError):
            bond.write({'amount': 5})
        bond.with_user(self.finance).write({'amount': 1500000})
        with self.assertRaises(AccessError):
            bond.action_book_out()
        with self.assertRaises(UserError):
            bond.unlink()
        with self.assertRaises(AccessError):
            self.bond(user=self.ani, active=False, user_id=self.budi.id)
        sneaky = self.Bond.with_user(self.ani).with_context(default_state='returned', default_money_back_on='2026-01-01').create({'partner_id': self.owner.id})
        self.assertEqual((sneaky.state, sneaky.money_back_on), ('draft', False))

    def test_other_company(self):
        other = self.env['res.company'].create({'name': 'Perusahaan Lain Jaminan'})
        bond = self.Bond.with_company(other).create({'partner_id': self.owner.id, 'company_id': other.id, 'user_id': self.maya.id})
        self.assertFalse(self.Bond.with_user(self.maya).search([('id', '=', bond.id)]))
        self.assertNotEqual(self.env['clickerp.tender.bond.rule']._for(other), self.rule)

    def test_scan_follows_the_bond(self):
        bond = self.bond(active=False)
        scan = self.env['ir.attachment'].with_user(self.ani).create({'name': 'jaminan.pdf', 'raw': b'uji'})
        bond.file_ids = [Command.link(scan.id)]
        self.assertEqual((scan.res_model, scan.res_id), (bond._name, bond.id))
        self.assertTrue(scan.with_user(self.finance).read(['raw']))
        with self.assertRaises(AccessError):
            scan.with_user(self.budi).read(['raw'])

    # ------------------------------------------------------------------ perpanjangan
    def test_extension_keeps_the_history(self):
        bond = self.bond(claim_until=self.today + timedelta(days=104))
        old = bond.date_end
        wizard = Form(self.env['clickerp.tender.bond.extend'].with_user(self.ani).with_context(**bond.action_extend()['context']))
        wizard.date_new = old + timedelta(days=60)
        self.assertEqual(wizard.claim_until, old + timedelta(days=74), 'jarak batas klaimnya sama')
        wizard.fee = 50000
        wizard.number = 'BG-1A'
        wizard.save().action_confirm()
        row = bond.extension_ids
        self.assertEqual((bond.state, bond.date_end, bond.number, row.date_old, row.number_old, bond.fee_total), ('extended', old + timedelta(days=60), 'BG-1A', old, 'BG-1', 50000))
        with self.assertRaises(UserError):
            self.extend(bond, old)

    # ------------------------------------------------------------------ pengingat
    def test_reminders_never_double(self):
        bond = self.bond()
        self.assertFalse(self.tasks(bond))
        with self.later(61):
            self.Bond._cron_watch()
            self.Bond._cron_watch()
            first = self.tasks(bond)
            self.assertEqual((len(first), first.user_id), (2, self.ani | self.finance))
            first.action_done()
            self.Bond._cron_watch()
            self.assertFalse(self.tasks(bond), 'yang sudah ditutup tidak muncul lagi')
        with self.later(84):
            self.Bond._cron_watch()
            self.assertEqual(len(self.tasks(bond)), 2)
        with self.later(91):
            self.Bond._cron_watch()
            self.assertEqual((bond.state, len(self.tasks(bond))), ('expired', 2))
            self.assertIn('habis', self.tasks(bond)[0].summary)

    def test_extension_starts_the_reminders_again(self):
        bond = self.bond(date_end=self.today + timedelta(days=5))
        self.assertEqual(len(self.tasks(bond)), 2, 'langsung diingatkan saat dinyatakan berlaku')
        self.extend(bond, self.today + timedelta(days=100))
        self.assertFalse(self.tasks(bond))
        with self.later(95):
            self.Bond._cron_watch()
            self.assertEqual(len(self.tasks(bond)), 2)

    def test_new_owner_takes_over_the_reminder(self):
        bond = self.bond(date_end=self.today + timedelta(days=5))
        bond.with_user(self.maya).user_id = self.budi
        self.assertEqual(self.tasks(bond).user_id, self.budi | self.finance)

    def test_one_bad_bond_does_not_stop_the_rest(self):
        bad, good = self.bond(date_end=self.today + timedelta(days=5)), self.bond(date_end=self.today + timedelta(days=60))
        bad.sudo().date_end = self.today + timedelta(days=4)
        real = self.env.registry['clickerp.tender.bond']._watch

        def fail(bond):
            if bond.id == bad.id:
                raise ValueError('uji')
            return real(bond)
        with self.later(55), patch.object(self.env.registry['clickerp.tender.bond'], '_watch', fail), self.assertLogs('odoo.addons.clickerp_tender_bond.models.bond', 'ERROR'):
            self.Bond._cron_watch()
        self.assertTrue(self.tasks(good))

    # ------------------------------------------------------------------ boleh ditarik
    def test_bid_bond_after_the_tender_is_decided(self):
        project = self.project()
        bond, work = self.bond(project_id=project.id), self.bond(project_id=project.id, kind_id=self.performance.id, amount=1)
        self.Bond._cron_watch()
        self.assertEqual(bond.state, 'active')
        self.stage(project, 'awarded')
        self.Bond._cron_watch()
        self.Bond._cron_watch()
        self.assertEqual((bond.state, bond.release_on, work.state), ('release', self.today, 'active'))
        self.assertEqual((len(self.tasks(bond)), self.tasks(bond).user_id), (2, self.ani | self.finance))
        self.stage(project, 'fulfilled')
        self.Bond._cron_watch()
        self.assertEqual(work.state, 'release')

    def test_lost_lead_and_cancelled_order(self):
        lead = self.env['crm.lead'].create({'name': 'Peluang tender', 'type': 'opportunity', 'partner_id': self.owner.id, 'user_id': self.ani.id})
        order = self.order()
        lost, cancelled = self.bond(lead_id=lead.id, kind_id=self.performance.id), self.bond(order_id=order.id, kind_id=self.performance.id)
        lead.action_set_lost()
        order._action_cancel()
        self.Bond._cron_watch()
        self.assertEqual((lost.state, cancelled.state), ('release', 'release'))
        self.assertIn(order.name, cancelled.release_reason)

    def test_work_done_when_everything_is_delivered(self):
        order = self.order()
        bond = self.bond(order_id=order.id, kind_id=self.performance.id)
        order.action_confirm()
        self.Bond._cron_watch()
        self.assertEqual(bond.state, 'active')
        order.picking_ids.move_ids.write({'quantity': 10, 'picked': True})
        order.picking_ids.with_context(skip_backorder=True)._action_done()
        self.assertEqual(order.delivery_status, 'full')
        self.Bond._cron_watch()
        self.assertEqual(bond.state, 'release')

    def test_wrong_release_can_be_undone_for_good(self):
        project = self.project('awarded')
        bond = self.bond(project_id=project.id)
        self.assertEqual(bond.state, 'release', 'langsung diperiksa saat dinyatakan berlaku')
        with self.assertRaises(AccessError):
            bond.action_undo()
        bond.with_user(self.maya).action_undo()
        self.Bond._cron_watch()
        self.assertEqual(bond.state, 'active')
        self.stage(project, 'cancelled')
        self.Bond._cron_watch()
        self.assertEqual(bond.state, 'release', 'sebab yang lain tetap berlaku')

    def test_automatic_release_can_be_switched_off(self):
        self.rule.auto_release = False
        self.assertEqual(self.bond(project_id=self.project('awarded').id).state, 'active')

    # ------------------------------------------------------------------ uang
    def test_missing_accounts_are_named(self):
        bond = self.bond(fee=100000, deposit=200000).with_user(self.finance)
        with self.assertRaisesRegex(UserError, 'Jurnal, Akun Pembayarannya, Akun Biaya Provisi, Akun Uang Jaminan'):
            bond.action_book_out()
        self.assertEqual((bond.held, bond.money_state), (200000, 'plan'), 'tetap terlihat walau belum dibukukan')

    def test_deposit_and_fee_through_the_books(self):
        self.books()
        bond = self.bond(fee=100000, deposit=200000)
        books = bond.with_user(self.finance)
        move = self.env['account.move'].browse(books.action_book_out()['res_id'])
        self.assertEqual(move.state, 'draft')
        self.assertEqual({line.account_id: line.balance for line in move.line_ids}, {self.rule.deposit_account_id: 200000, self.rule.fee_account_id: 100000, self.rule.payment_account_id: -300000})
        self.assertEqual(move.line_ids.partner_id, self.bank)
        self.assertEqual(books.action_book_out()['res_id'], move.id, 'draf yang sama dibuka lagi')
        move.action_post()
        self.assertEqual((bond.held, bond.money_state, bond.to_book), (200000, 'held', False))
        with self.assertRaises(UserError):
            books.action_book_out()
        self.extend(bond, self.today + timedelta(days=200), fee=25000)
        self.assertTrue(bond.to_book)
        more = self.env['account.move'].browse(books.action_book_out()['res_id'])
        self.assertEqual(sum(l.debit for l in more.line_ids), 25000, 'hanya yang belum dibukukan')
        more.action_post()
        with self.assertRaises(UserError):
            books.action_book_back()
        bond.action_release()
        bond.action_returned()
        self.assertEqual((bond.state, bond.held, len(self.tasks(bond))), ('returned', 200000, 2), 'uangnya masih diingatkan')
        back = self.env['account.move'].browse(books.action_book_back()['res_id'])
        self.assertEqual(bond.held, 200000, 'draf belum mengubah saldonya')
        back.action_post()
        self.assertEqual((bond.held, bond.money_state), (0, 'back'))
        self.assertFalse(self.tasks(bond))
        self.assertEqual(sum(self.env['account.move.line'].search([('account_id', '=', self.rule.deposit_account_id.id)]).mapped('balance')), 0)
        with self.assertRaises(UserError):
            books.action_book_back()

    def test_cash_bond_is_all_deposit(self):
        self.books()
        bond = self.Bond.with_user(self.ani).create({'partner_id': self.owner.id, 'form': 'cash', 'amount': 3000000, 'date_end': self.today + timedelta(days=30)})
        self.assertEqual(bond.deposit, 3000000)
        bond.action_activate()
        books = bond.with_user(self.finance)
        move = self.env['account.move'].browse(books.action_book_out()['res_id'])
        self.assertEqual(move.line_ids.partner_id, self.owner)
        move.action_post()
        bond.action_release()
        self.env['account.move'].browse(books.action_book_back()['res_id']).action_post()
        self.assertEqual((bond.state, bond.held), ('returned', 0))

    def test_cancelled_entry_opens_the_money_again(self):
        self.books()
        bond = self.bond(deposit=200000)
        move = self.env['account.move'].browse(bond.with_user(self.finance).action_book_out()['res_id'])
        move.button_cancel()
        self.assertTrue(bond.to_book)
        self.assertNotEqual(bond.with_user(self.finance).action_book_out()['res_id'], move.id)

    def test_claimed_by_the_owner(self):
        self.books()
        bond = self.bond(deposit=200000)
        books = bond.with_user(self.finance)
        self.env['account.move'].browse(books.action_book_out()['res_id']).action_post()
        bond.action_claimed()
        self.assertEqual((bond.state, bond.held), ('claimed', 200000))
        loss = self.env['account.move'].browse(books.action_book_claim()['res_id'])
        loss.action_post()
        self.assertEqual((bond.held, bond.money_state), (0, 'lost'))
        self.assertEqual(loss.line_ids.filtered(lambda l: l.debit).account_id, self.rule.loss_account_id)

    def test_money_without_the_books_and_repeated_reminder(self):
        bond = self.bond(deposit=200000)
        bond.action_returned()
        self.tasks(bond).action_done()
        with self.later(5):
            self.Bond._cron_watch()
            self.assertFalse(self.tasks(bond))
        with self.later(15):
            self.Bond._cron_watch()
            self.assertEqual(len(self.tasks(bond)), 2)
        self.assertIn(bond, self.Bond.with_user(self.finance).search(literal_eval(self.env.ref('clickerp_tender_bond.action_bond_money').domain)))
        with self.assertRaises(AccessError):
            bond.action_money_back()
        bond.with_user(self.finance).action_money_back()
        self.assertEqual((bond.held, bond.money_state), (0, 'back'))
        self.assertFalse(self.tasks(bond))

    def test_foreign_currency(self):
        self.books()
        usd = self.env['res.currency'].with_context(active_test=False).search([('name', '=', 'SGD')], limit=1)
        usd.active = True
        usd.rate_ids.unlink()
        self.env['res.currency.rate'].create({'currency_id': usd.id, 'company_id': self.company.id, 'name': self.today - timedelta(days=1), 'company_rate': 1 / 12000})
        bond = self.bond(currency_id=usd.id, amount=100, deposit=10, fee=1)
        self.assertAlmostEqual(bond.held, 120000, 0)
        move = self.env['account.move'].browse(bond.with_user(self.finance).action_book_out()['res_id'])
        move.action_post()
        self.assertEqual(sum(move.line_ids.filtered(lambda l: l.amount_currency > 0).mapped('amount_currency')), 11)
        self.assertAlmostEqual(bond.held, 120000, 0)

    def test_cash_forecast_names_what_is_waiting(self):
        self.books()
        bond = self.bond(deposit=200000)
        plan = self.env['clickerp.cash.plan']._get(self.company)
        mine = lambda: [i for i in self.env['clickerp.cash.sources'].sudo()._from_bonds(plan.sudo(), self.today) if i['res_id'] == bond.id]      # noqa: E731
        self.assertFalse(mine())
        move = self.env['account.move'].browse(bond.with_user(self.finance).action_book_out()['res_id'])
        self.assertEqual([(i['amount'], i['counted']) for i in mine()], [(-200000, True)])
        move.action_post()
        bond.action_release()
        self.assertEqual([(i['amount'], i['counted']) for i in mine()], [(200000, False)])
        plan.with_user(self.finance).get_page()

    # ------------------------------------------------------------------ uang yang bertambah, batal, atau dibalik
    def test_added_deposit_stays_visible(self):
        self.books()
        bond = self.bond(deposit=200000)
        self.entry(bond, 'out')
        self.extend(bond, self.today + timedelta(days=200), deposit=50000)
        self.assertEqual((bond.held, bond.money_state), (250000, 'part'), 'tambahannya sudah di luar walau belum dibukukan')
        bond.action_release()
        with self.assertRaisesRegex(UserError, 'tambahan setoran'):
            self.entry(bond, 'back')
        self.entry(bond, 'out')
        self.assertEqual((bond.held, bond.money_state), (250000, 'held'))
        back = self.entry(bond, 'back')
        self.assertEqual((sum(back.line_ids.mapped('debit')), bond.held, bond.money_state), (250000, 0, 'back'))

    def test_fee_can_be_booked_after_the_end(self):
        self.books()
        bond = self.bond(fee=100000, deposit=200000)
        bond.action_returned()
        self.assertEqual(len(self.tasks(bond)), 2)
        self.entry(bond, 'out')
        self.assertEqual((bond.held, bond.money_state), (200000, 'held'))
        claimed = self.bond(fee=100000, deposit=200000)
        claimed.action_claimed()
        self.assertEqual((claimed.held, claimed.to_book), (0, True))
        self.assertIn('belum dibukukan', self.tasks(claimed)[0].summary)
        self.tasks(claimed).action_done()
        with self.later(15):
            self.Bond._cron_watch()
            self.assertEqual(len(self.tasks(claimed)), 2, 'diulang sampai dibukukan')
        self.entry(claimed, 'out')
        self.entry(claimed, 'claim')
        self.assertEqual((claimed.held, claimed.money_state, claimed.to_book), (0, 'lost', False))

    def test_reversed_entries_are_recognised(self):
        self.books()
        bond = self.bond(fee=100000, deposit=200000)
        out = self.entry(bond, 'out')
        out._reverse_moves(cancel=True)
        self.assertEqual((bond.held, bond.money_state, bond.to_book), (200000, 'plan', True), 'dibalik berarti belum dibukukan lagi')
        self.entry(bond, 'out')
        bond.action_returned()
        back = self.entry(bond, 'back')
        self.assertEqual(bond.held, 0)
        with self.assertRaises(UserError):
            bond.with_user(self.maya).action_undo()
        back._reverse_moves(cancel=True)
        self.assertEqual((bond.held, bond.money_state), (200000, 'held'), 'uangnya ternyata belum kembali')
        bond.with_user(self.maya).action_undo()
        self.assertEqual(bond.state, 'active')

    def test_draft_left_behind_when_money_is_back(self):
        self.books()
        bond = self.bond(fee=100000, deposit=200000)
        draft = self.entry(bond, 'out', post=False)
        bond.action_release()
        bond.with_user(self.finance).action_money_back()
        self.assertEqual((draft.state, bond.held, bond.money_state), ('cancel', 0, 'back'))
        rest = self.entry(bond, 'out')
        self.assertEqual(sum(rest.line_ids.mapped('debit')), 100000, 'tinggal biayanya')
        self.assertEqual((bond.held, bond.money_state, bond.to_book), (0, 'back', False))

    def test_only_one_draft_per_step(self):
        self.books()
        bond = self.bond(deposit=200000)
        turn = bond.turn
        draft = self.entry(bond, 'out', post=False)
        self.assertGreater(bond.turn, turn, 'barisnya ditulis, supaya proses yang bersamaan diulang')
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            draft.copy({'bond_id': bond.id, 'bond_step': 'out'}).flush_recordset()

    # ------------------------------------------------------------------ membatalkan status
    def test_undo_goes_back_one_step(self):
        project = self.project('awarded')
        bond = self.bond(project_id=project.id)
        cause = bond.release_reason
        bond.action_returned()
        bond.with_user(self.maya).action_undo()
        self.assertEqual((bond.state, bond.release_reason, bond.release_skip), ('release', cause, False), 'kembali ke Boleh Ditarik, sebabnya tetap ada')
        self.assertEqual(len(self.tasks(bond)), 2, 'pengingatnya juga kembali')
        bond.with_user(self.maya).action_undo()
        self.assertEqual((bond.state, bond.release_skip), ('active', cause))
        self.stage(project, 'cancelled')
        self.Bond._cron_watch()
        bond.with_user(self.maya).action_undo()
        self.stage(project, 'awarded')
        self.Bond._cron_watch()
        self.assertEqual(bond.state, 'active', 'sebab pertama yang sudah dibantah tidak terlupakan')

    def test_undo_starts_the_reminders_again(self):
        bond = self.bond(date_end=self.today + timedelta(days=5))
        self.tasks(bond).action_done()
        bond.action_returned()
        bond.with_user(self.maya).action_undo()
        self.assertEqual((bond.state, len(self.tasks(bond))), ('active', 2))

    # ------------------------------------------------------------------ penjaga
    def test_running_bond_needs_an_end(self):
        bond = self.bond()
        with self.assertRaisesRegex(UserError, 'masa berlakunya'):
            bond.with_user(self.finance).date_end = False

    def test_extension_cannot_take_other_files(self):
        other = self.env['ir.attachment'].create({'name': 'rahasia.pdf', 'raw': b'x', 'res_model': 'res.partner', 'res_id': self.owner.id})
        mine = self.env['ir.attachment'].with_user(self.ani).create({'name': 'perpanjangan.pdf', 'raw': b'x'})
        bond = self.bond()
        self.extend(bond, self.today + timedelta(days=200), files=[other.id, mine.id])
        self.assertEqual((other.res_model, bond.extension_ids.file_ids, mine.res_id), ('res.partner', mine, bond.id))

    def test_days_left_while_preparing(self):
        bond = self.bond(active=False)
        self.assertEqual(bond.days_left, 90)
        self.assertIn('not date_end', self.Bond.get_view(self.env.ref('clickerp_tender_bond.view_bond_list').id)['arch'])

    # ------------------------------------------------------------------ layar
    def test_screens(self):
        self.books()
        project, order = self.project(), self.order()
        bond = self.bond(project_id=project.id, order_id=order.id, deposit=10)
        for user in (self.ani, self.maya, self.finance):
            Form(bond.with_user(user))
            model = self.Bond.with_user(user)
            for xmlid in ('view_bond_list', 'view_bond_money_list', 'view_bond_search'):
                view = self.env.ref(f'clickerp_tender_bond.{xmlid}')
                model.get_view(view.id, view.type)
        Form(self.rule.with_user(self.finance.sudo().copy({'login': 'jaminan_kepala', 'group_ids': [Command.link(self.env.ref('account.group_account_manager').id)]})))
        self.assertNotIn('journal_id', self.env['clickerp.tender.bond.rule'].with_user(self.maya).get_view(view_type='form')['arch'])
        Form(order.with_user(self.ani))
        Form(project.with_user(self.ani))
        self.assertEqual(project.with_user(self.ani).action_open_bonds()['context']['default_project_id'], project.id)

    def test_from_a_deal_without_a_market_project(self):
        """Tender tidak selalu dicatat sebagai Proyek Pasar. Jaminannya tetap dicatat dari peluang atau pesanannya, tanpa mencari ulang."""
        lead = self.env['crm.lead'].create({'name': 'Tender biasa', 'type': 'opportunity', 'partner_id': self.owner.id, 'user_id': self.ani.id, 'expected_revenue': 200_000_000})
        order = self.env['sale.order'].create({'partner_id': self.owner.id, 'user_id': self.ani.id})
        for record, name in ((lead, 'action_lead_bond'), (order, 'action_order_bond')):
            shortcut = self.env.ref(f'clickerp_tender_bond.{name}')
            offered = lambda user: [a['id'] for a in self.env['ir.actions.actions'].with_user(user).get_bindings(record._name).get('action', [])]      # noqa: B023, E731
            self.assertIn(shortcut.id, offered(self.ani))
            self.assertNotIn(shortcut.id, offered(self.keeper))
            action = shortcut.with_user(self.ani).with_context(active_model=record._name, active_id=record.id, active_ids=record.ids).run()
            self.assertEqual((action['res_model'], action['views'][0][1]), ('clickerp.tender.bond', 'form'))
            with Form(self.Bond.with_user(self.ani).with_context(**action['context'])) as form:
                self.assertEqual(form.partner_id, self.owner)
                form.kind_id, form.issuer_id, form.number = self.performance, self.bank, 'BG-7'
            bond = record.with_user(self.ani).env['clickerp.tender.bond'].search([(record._bond_link, '=', record.id)])
            self.assertEqual(len(bond), 1)
            self.assertEqual(record.with_user(self.ani).bond_count, 1)
            again = shortcut.with_user(self.ani).with_context(active_model=record._name, active_id=record.id, active_ids=record.ids).run()
            self.assertFalse(again.get('res_id'), 'jaminan kedua tetap formulir baru')
        self.assertEqual(self.Bond.search([('lead_id', '=', lead.id)], limit=1).amount, 10_000_000, 'lima persen dari nilai peluangnya')
