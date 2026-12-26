from datetime import timedelta
from unittest.mock import patch

from psycopg2.errors import SerializationFailure, UniqueViolation

from odoo import fields
from odoo.exceptions import AccessError, ConcurrencyError
from odoo.http.retrying import retrying
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_insights.models import insight_rules


@tagged('post_install', '-at_install', 'clickerp_insights')
class TestInsights(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.Insight = cls.env['clickerp.insight']
        cls.plain = cls.env['res.users'].create({
            'name': 'Pengguna Polos', 'login': 'plain_ins',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])]})
        cls.partner = cls.env['res.partner'].create({'name': 'Pelanggan Uji'})
        cls.product = cls.env['product.product'].create({'name': 'Barang Uji', 'list_price': 100000})

    def setUp(self):
        super().setUp()
        # Netralkan data yang sudah ada di database (mis. data contoh) agar tes deterministik.
        # Perubahan ini ikut dibatalkan (rollback) di akhir tiap tes.
        today = self.env.company._clickerp_local_day()
        self.env.cr.execute("UPDATE account_move SET invoice_date_due = %s WHERE invoice_date_due IS NOT NULL",
                            [today + timedelta(days=365)])
        self.env.cr.execute("UPDATE sale_order SET date_order = now() at time zone 'utc' WHERE state IN ('draft', 'sent')")
        self.env.cr.execute("UPDATE purchase_order SET state = 'draft' WHERE state = 'to approve'")
        self.env.cr.execute("UPDATE crm_lead SET date_last_stage_update = now() at time zone 'utc'")
        # rekomendasi nyata milik admin (mis. yang sudah ditunda di UI) tak boleh memengaruhi tes
        self.env['clickerp.insight'].sudo().search([('user_id', 'in', (self.admin | self.plain).ids)]).unlink()
        self.env.invalidate_all()

    def _codes(self, user=None):
        user = user or self.admin
        return {i.code: i for i in self.Insight.sudo().search([('user_id', '=', user.id)])}

    def _stale_so(self, days=20):
        return self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'date_order': fields.Datetime.now() - timedelta(days=days),
            'order_line': [(0, 0, {'product_id': self.product.id, 'product_uom_qty': 2})],
        })

    def _overdue_invoice(self, days_late=40, move_type='out_invoice'):
        today = self.env.company._clickerp_local_day()
        move = self.env['account.move'].create({
            'move_type': move_type, 'partner_id': self.partner.id,
            'invoice_date': today - timedelta(days=days_late + 30),
            'invoice_date_due': today - timedelta(days=days_late),
            'invoice_line_ids': [(0, 0, {'name': 'Jasa uji', 'quantity': 1, 'price_unit': 1000000})],
        })
        move.action_post()
        return move

    # ---- aturan
    def test_stale_quotation_appears_then_resolves(self):
        so = self._stale_so()
        self.Insight._refresh_for(self.admin)
        ins = self._codes()['stale_quotations']
        self.assertGreaterEqual(ins.count, 1)
        self.assertEqual(ins.res_model, 'sale.order')
        self.assertIn('hari', ins.title)
        so._action_cancel()
        self.Insight._refresh_for(self.admin)
        self.assertNotIn('stale_quotations', self._codes())

    def test_overdue_invoice_is_critical_when_old(self):
        self._overdue_invoice(days_late=40)
        self.Insight._refresh_for(self.admin)
        ins = self._codes()['invoices_overdue']
        self.assertEqual(ins.severity, 'critical')
        self.assertGreaterEqual(ins.amount, 1000000)
        self.assertIn('terlambat 40 hari', ins.body)

    def test_recent_overdue_is_warning(self):
        self._overdue_invoice(days_late=5)
        self.Insight._refresh_for(self.admin)
        self.assertEqual(self._codes()['invoices_overdue'].severity, 'warning')

    def test_bills_due_soon(self):
        self._overdue_invoice(days_late=-3, move_type='in_invoice')  # jatuh tempo 3 hari lagi
        self.Insight._refresh_for(self.admin)
        self.assertEqual(self._codes()['bills_due_soon'].severity, 'info')

    def test_purchase_approval(self):
        po = self.env['purchase.order'].create({
            'partner_id': self.partner.id,
            'order_line': [(0, 0, {'product_id': self.product.id, 'product_qty': 1, 'price_unit': 50000})]})
        po.sudo().write({'state': 'to approve'})
        self.Insight._refresh_for(self.admin)
        self.assertGreaterEqual(self._codes()['purchase_approval'].count, 1)

    def test_slow_stock(self):
        prod = self.env['product.product'].create({'name': 'Stok Lambat', 'is_storable': True})
        wh = self.env['stock.warehouse'].search([], limit=1)
        self.env['stock.quant'].with_context(inventory_mode=True).create({
            'product_id': prod.id, 'location_id': wh.lot_stock_id.id, 'inventory_quantity': 5}).action_apply_inventory()
        self.Insight._refresh_for(self.admin)
        ins = self._codes()['slow_stock']
        self.assertIn(prod.id, ins.domain[0][2])

    # ---- hak akses
    def test_acl_hides_rules_user_cannot_read(self):
        self._stale_so()
        self._overdue_invoice()
        self.Insight._refresh_for(self.plain)
        self.assertFalse(self._codes(self.plain), 'Pengguna tanpa hak tak boleh melihat rekomendasi data yang tak boleh dibacanya')

    def test_users_only_read_own_feed(self):
        self._stale_so()
        self.Insight._refresh_for(self.admin)
        self.assertTrue(self.Insight.with_user(self.admin).search([('user_id', '=', self.admin.id)]))
        self.assertFalse(self.Insight.with_user(self.plain).search([('user_id', '=', self.admin.id)]))

    # ---- tunda
    def test_dismiss_stays_until_count_grows(self):
        self._stale_so()
        self.Insight._refresh_for(self.admin)
        ins = self._codes()['stale_quotations']
        ins.with_user(self.admin).dismiss()
        self.Insight._refresh_for(self.admin)
        self.assertEqual(self._codes()['stale_quotations'].state, 'snoozed')
        self._stale_so()  # jumlah bertambah -> dibuka lagi
        self.Insight._refresh_for(self.admin)
        self.assertEqual(self._codes()['stale_quotations'].state, 'new')

    def test_cannot_dismiss_others(self):
        self._stale_so()
        self.Insight._refresh_for(self.admin)
        ins = self._codes()['stale_quotations']
        with self.assertRaises(AccessError):
            ins.with_user(self.plain).dismiss()

    # ---- ketahanan
    def test_failing_rule_does_not_break_others(self):
        self._stale_so()

        def boom(env):
            raise RuntimeError('aturan rusak')
        first = insight_rules.RULES[0]
        with patch.dict(first, {'fn': boom}), self.assertLogs('odoo.addons.clickerp_insights.models.insight', 'ERROR') as logs:
            self.Insight._refresh_for(self.admin)
        self.assertTrue(any(first['code'] in line for line in logs.output))     # galat dicatat, tetapi aturan lain tetap jalan
        self.assertIn('stale_quotations', self._codes())

    def test_feed_sorted_by_severity_and_counts(self):
        self._stale_so()
        self._overdue_invoice(days_late=60)
        feed = self.Insight.with_user(self.admin).get_feed(force=True)
        sev = [i['severity'] for i in feed['items']]
        self.assertEqual(sev, sorted(sev, key={'critical': 0, 'warning': 1, 'info': 2}.get))
        self.assertEqual(feed['counts']['critical'], sev.count('critical'))
        self.assertTrue({'id', 'title', 'body', 'res_model', 'domain', 'prompt'} <= set(feed['items'][0]))

    def test_stored_feed_is_shown_first_and_renewed_after(self):
        """Layar tidak menunggu hitungan ulang: hasil terakhir tampil, ditandai usang, lalu diminta lagi."""
        mine = self.Insight.with_user(self.admin)
        self.env['ir.config_parameter'].sudo().search([('key', '=', f'clickerp_insights.last_refresh.{self.admin.id}')]).unlink()
        self.assertFalse(mine.get_feed()['stale'], 'yang belum pernah dihitung langsung dihitung')
        self._stale_so()
        old = fields.Datetime.to_string(fields.Datetime.now() - timedelta(hours=1))
        self.env['ir.config_parameter'].sudo().set_str(f'clickerp_insights.last_refresh.{self.admin.id}', old)
        with patch.object(type(self.Insight), '_refresh_for', side_effect=AssertionError('tidak boleh menghitung')):
            feed = mine.get_feed()
            page = self.env['clickerp.insight.workspace'].with_user(self.admin).get_page('inbox')
        self.assertTrue(feed['stale'] and page['stale'])
        self.assertNotIn('stale_quotations', [i['code'] for i in feed['items']])
        feed = mine.get_feed(wait=True)
        self.assertFalse(feed['stale'])
        self.assertIn('stale_quotations', [i['code'] for i in feed['items']])
        self.assertFalse(self.env['clickerp.insight.workspace'].with_user(self.admin).get_page('inbox')['stale'])

    def test_cron_runs(self):
        self._stale_so()
        self.Insight._cron_refresh_all()
        self.assertTrue(self._codes())

    def test_99_simultaneous_refresh_is_retried_not_an_error(self):
        """Dashboard dan lampu rekomendasi menyegarkan bersamaan: bentrok harus diulang Odoo, bukan jadi pesan galat."""
        rule = {**insight_rules.RULES[0], 'code': 'uji_serentak', 'requires': [], 'fn': lambda env: {
            'title': 'x', 'body': '', 'severity': 'info', 'res_model': 'res.partner', 'domain': [], 'count': 1, 'amount': 0, 'prompt': ''}}
        with patch('odoo.addons.clickerp_insights.models.insight.RULES', [rule]), \
                patch.object(type(self.Insight), 'create', side_effect=UniqueViolation()), self.assertRaises(ConcurrencyError):
            self.Insight._refresh_for(self.plain)

    def test_concurrent_write_is_not_swallowed(self):
        """Bentrok penulisan bukan "aturan rusak": harus diteruskan agar Odoo mengulang permintaan dengan transaksi baru."""
        ran = []

        def clash(env):
            raise SerializationFailure()
        rules = [{**insight_rules.RULES[0], 'code': 'uji_bentrok', 'requires': [], 'fn': clash},
                 {**insight_rules.RULES[0], 'code': 'uji_sesudah', 'requires': [], 'fn': lambda env: ran.append(1)}]
        with patch('odoo.addons.clickerp_insights.models.insight.RULES', rules), self.assertRaises(SerializationFailure):
            self.Insight._refresh_for(self.plain)
        self.assertFalse(ran, 'aturan berikutnya tidak boleh jalan di transaksi yang sudah batal')

    def test_duplicate_row_goes_through_odoo_retry(self):
        """Baris ganda dari penyegaran serentak harus benar-benar bisa diulang oleh mekanisme Odoo."""
        rule = {**insight_rules.RULES[0], 'code': 'uji_ganda', 'requires': [], 'fn': lambda env: {
            'title': 'x', 'body': '', 'severity': 'info', 'res_model': 'res.partner', 'domain': [], 'count': 1, 'amount': 0, 'prompt': ''}}
        calls = []
        create = type(self.Insight).create

        def create_clash_once(records, vals):
            calls.append(1)
            if len(calls) == 1:
                raise UniqueViolation()
            return create(records, vals)
        with patch('odoo.addons.clickerp_insights.models.insight.RULES', [rule]), \
                patch.object(type(self.Insight), 'create', create_clash_once), \
                patch('odoo.http.retrying.time.sleep'), patch.object(self.env.cr, 'rollback'), \
                patch.object(self.env.cr, 'commit'), patch.object(self.env.cr, 'close'):
            retrying(lambda: self.Insight._refresh_for(self.plain), self.env)
        self.assertEqual(len(calls), 2)
