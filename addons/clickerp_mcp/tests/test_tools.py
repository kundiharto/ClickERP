"""Alat lewat pintu luar: cakupan, hak pengguna, modal, gaji, dan usulan."""
import json
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.tests import tagged

from odoo.addons.clickerp_ai.models.ai_tools import TOOLS, ToolError, register_tool, run_tool
from odoo.addons.clickerp_mcp.models.catalog import CATALOG, _filter_report, check_arguments

from .common import McpCase


@tagged('post_install', '-at_install', 'clickerp_mcp')
class TestTools(McpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'PT Pelanggan Uji'})
        cls.has_sale = 'sale.order' in cls.env and 'stock.quant' in cls.env
        if cls.has_sale:
            cls.sales = cls._user('sales', [cls.group_mcp.id], 'sales_team.group_sale_salesman_all_leads')
            cls.product = cls.env['product.product'].create({'name': 'Kursi Uji Pintu', 'type': 'consu', 'is_storable': True, 'list_price': 150000, 'standard_price': 90000, 'taxes_id': False})
            cls.order = cls.env['sale.order'].create({'partner_id': cls.partner.id, 'user_id': cls.sales.id, 'order_line': [Command.create({'product_id': cls.product.id, 'product_uom_qty': 2})]})
            cls.order.action_confirm()

    def _sale(self):
        if not self.has_sale:
            self.skipTest('Penjualan dan Stok tidak terpasang')

    # ---- cakupan
    def test_new_tools_stay_closed_until_listed(self):
        register_tool('alat_uji_baru', lambda env, args, ctx: '{}', 'uji', {'type': 'object', 'properties': {}})
        self.addCleanup(TOOLS.pop, 'alat_uji_baru')
        connection, _key = self.connect(free_search=True, allow_propose=True, area_finance=True, area_stock=True, area_product=True, area_service=True)
        self.assertNotIn('alat_uji_baru', self.tool_names(connection))
        self.assertEqual(self.tool(connection, 'alat_uji_baru'), ('tertutup', True))

    def test_studio_tools_never_listed(self):
        self.assertFalse({n for n in CATALOG if 'studio' in n or 'report' in n and n != 'financial_report' or 'automation' in n or n == 'propose_plan'})

    def test_default_is_read_only(self):
        connection, _key = self.connect(self.user, free_search=True)
        self.assertFalse({n for n in self.tool_names(connection) if 'propose' in n or 'usul' in n})
        connection, _key = self.connect(self.user, free_search=True, allow_propose=True)
        self.assertTrue({'propose_update', 'status_usulan'} <= self.tool_names(connection))

    def test_free_search_is_opt_in(self):
        connection, _key = self.connect(self.user)
        self.assertNotIn('search_records', self.tool_names(connection))
        self.assertEqual(self.tool(connection, 'search_records', model='res.partner'), ('tertutup', True))

    def test_scope_never_adds_rights(self):
        """Mencentang Keuangan tidak memberi akses kepada orang yang memang tidak boleh membuka faktur."""
        connection, _key = self.connect(self.user, area_finance=True, area_stock=True, free_search=True, show_cost=True)
        self.assertNotIn('piutang_jatuh_tempo', self.tool_names(connection))
        if 'account.move' in self.env:
            _text, err = self.tool(connection, 'search_records', model='account.move')
            self.assertTrue(err)

    def test_arguments_are_checked(self):
        schema = {'type': 'object', 'properties': {'a': {'type': 'string'}, 'n': {'type': 'integer'}, 'b': {'type': 'array', 'items': {'type': 'object', 'properties': {'q': {'type': 'number'}}, 'required': ['q']}}}, 'required': ['a']}
        check_arguments(schema, {'a': 'x', 'n': 1, 'b': [{'q': 1.5}]})
        for bad in ({}, {'a': 1}, {'a': 'x', 'n': True}, {'a': 'x', 'n': '1'}, {'a': 'x', 'z': 1}, {'a': 'x', 'b': ['q']}, {'a': 'x', 'b': [{'q': 'satu'}]}, {'a': 'x', 'b': [{}]}):
            with self.assertRaises(ToolError):
                check_arguments(schema, bad)

    # ---- alat bisnis
    def test_customer_summary(self):
        self._sale()
        connection, _key = self.connect(self.sales)
        data, err = self.tool(connection, 'ringkasan_pelanggan', pelanggan='PT Pelanggan Uji')
        self.assertFalse(err, data)
        self.assertEqual(data['pesanan_terbaru'][0]['nomor'], self.order.name)
        self.assertEqual(data['penjualan_12_bulan'][0]['total'], 300000)
        self.assertNotIn('piutang', data)
        self.assertIn('piutang', data['tidak_ditampilkan'])
        self.assertNotIn('90000', json.dumps(data))

    def test_ambiguous_customer_is_never_guessed(self):
        self._sale()
        self.env['res.partner'].create([{'name': 'Toko Kembar Satu'}, {'name': 'Toko Kembar Dua'}])
        connection, _key = self.connect(self.sales)
        text, err = self.tool(connection, 'ringkasan_pelanggan', pelanggan='Toko Kembar')
        self.assertTrue(err)
        self.assertIn('Satu', text)
        self.assertIn('Dua', text)

    def test_sales_summary(self):
        self._sale()
        connection, _key = self.connect(self.sales)
        data, err = self.tool(connection, 'ringkasan_penjualan')
        self.assertFalse(err, data)
        self.assertGreaterEqual(data['penjualan'][0]['jumlah_pesanan'], 1)
        for bad in ({'dari': 'kemarin'}, {'dari': '2026-02-01', 'sampai': '2026-01-01'}, {'dari': '1990-01-01'}):
            _text, err = self.tool(connection, 'ringkasan_penjualan', **bad)
            self.assertTrue(err, bad)

    def test_sales_summary_follows_record_rules(self):
        """Salesperson yang hanya boleh melihat dokumennya sendiri tidak melihat total orang lain."""
        self._sale()
        own = self._user('sales_sendiri', [self.group_mcp.id], 'sales_team.group_sale_salesman')
        connection, _key = self.connect(own)
        data, err = self.tool(connection, 'ringkasan_penjualan')
        self.assertFalse(err, data)
        self.assertEqual(data['penjualan'], [])

    def test_stock_check(self):
        self._sale()
        stock = self._user('gudang', [self.group_mcp.id], 'stock.group_stock_user')
        self.env['stock.quant']._update_available_quantity(self.product, self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1).lot_stock_id, 10)
        connection, _key = self.connect(stock, area_sales=False, area_stock=True)
        data, err = self.tool(connection, 'cek_stok', produk='Kursi Uji Pintu')
        self.assertFalse(err, data)
        self.assertEqual((data['produk'][0]['di_tangan'], data['produk'][0]['akan_keluar']), (10, 2))
        self.assertNotIn('90000', json.dumps(data))

    def test_overdue(self):
        self._sale()
        keuangan = self._user('keuangan', [self.group_mcp.id], 'account.group_account_invoice')
        connection, _key = self.connect(keuangan, area_finance=True)
        today = fields.Date.context_today(connection.with_env(connection._user_env()))  # tanggal setempat, sama dengan yang dipakai alat
        invoice = self.env['account.move'].create({'move_type': 'out_invoice', 'partner_id': self.partner.id, 'invoice_date': today - timedelta(days=60), 'invoice_date_due': today - timedelta(days=45),
                                                   'invoice_line_ids': [Command.create({'product_id': self.product.id, 'price_unit': 1000, 'tax_ids': [Command.clear()]})]})
        invoice.action_post()
        before, err = self.tool(connection, 'piutang_jatuh_tempo')
        self.assertFalse(err, before)
        row = next(f for f in before['faktur'] if f['nomor'] == invoice.name)
        self.assertEqual((row['telat_hari'], row['sisa']), (45, 1000))
        self.assertGreaterEqual(before['ringkasan']['telat_31_60_hari'], 1000)
        summary, err = self.tool(connection, 'ringkasan_pelanggan', pelanggan=self.partner.id)
        self.assertEqual(summary['piutang']['total'], 1000)

    # ---- modal & margin
    def _cost_right(self, user):
        group = self.env.ref('clickerp_pi_core.group_pi_cost', raise_if_not_found=False) or self.env.ref('purchase.group_purchase_user', raise_if_not_found=False) or self.env.ref('base.group_system')
        user.write({'group_ids': [(4, group.id)]})

    def test_cost_needs_both_right_and_choice(self):
        self._sale()
        ask = {'model': 'product.product', 'domain': [['id', '=', self.product.id]], 'fields': ['standard_price']}
        connection, _key = self.connect(self.sales, free_search=True, show_cost=True)
        self.assertTrue(self.tool(connection, 'search_records', **ask)[1], 'pilihan tanpa hak')
        self._cost_right(self.sales)
        hidden, _key = self.connect(self.sales, free_search=True)
        self.assertTrue(self.tool(hidden, 'search_records', **ask)[1], 'hak tanpa pilihan')
        for probe in ({'domain': [['standard_price', '>', 1]]}, {'domain': [['product_tmpl_id.standard_price', '>', 1]]}, {'order': 'standard_price'}):
            self.assertTrue(self.tool(hidden, 'search_records', model='product.product', **probe)[1], probe)
        self.assertTrue(self.tool(hidden, 'aggregate', model='sale.order', measures=[{'field': 'margin', 'op': 'sum'}])[1])
        data, err = self.tool(connection, 'search_records', **ask)
        self.assertFalse(err, data)
        self.assertEqual(data['data'][0]['standard_price'], 90000)

    # ---- gaji
    def test_hr_and_pay_always_closed(self):
        boss = self._user('bos', [self.group_mcp.id], 'base.group_system')
        connection, _key = self.connect(boss, free_search=True, area_finance=True)
        for model in ('hr.employee', 'hr.payslip', 'hr.version', 'res.users', 'ir.config_parameter', 'clickerp.mcp.token', 'clickerp.ai.log'):
            _text, err = self.tool(connection, 'search_records', model=model)
            self.assertTrue(err, model)
        listed, _err = self.tool(connection, 'list_models', query='hr.')
        self.assertFalse([r for r in listed['data'] if r['model'].startswith('hr.')])

    def test_payroll_journal_is_invisible(self):
        if 'hr.payslip' not in self.env:
            self.skipTest('Penggajian tidak terpasang')
        accountant = self._user('akuntan', [self.group_mcp.id], 'account.group_account_manager')
        journal = self.env['account.journal'].search([('type', '=', 'general'), ('company_id', '=', self.env.company.id)], limit=1)
        account = self.env['account.account'].search([('account_type', '=', 'expense')], limit=1)
        worker = self.env['hr.employee'].create({'name': 'Karyawan Rahasia'})

        def entry(ref):
            return self.env['account.move'].create({'journal_id': journal.id, 'ref': ref, 'line_ids': [
                Command.create({'name': ref, 'account_id': account.id, 'debit': 7654321}), Command.create({'name': ref, 'account_id': account.id, 'credit': 7654321})]})
        pay, normal = entry('Gaji Karyawan Rahasia'), entry('Biaya biasa')
        kind = self.env.ref('clickerp_payroll.structure_type_employee')
        worker.write({'contract_date_start': '2037-01-01', 'wage': 7654321, 'structure_type_id': kind.id})
        slip = self.env['hr.payslip'].create({'employee_id': worker.id, 'date_from': '2037-01-01', 'date_to': '2037-01-31', 'struct_id': kind.default_struct_id.id})
        slip.sudo().move_id = pay
        self._cost_right(accountant)
        connection, _key = self.connect(accountant, free_search=True, area_finance=True, allow_propose=True, show_cost=True)
        for model, ref in (('account.move', 'ref'), ('account.move.line', 'name')):
            data, err = self.tool(connection, 'search_records', model=model, domain=[[ref, 'in', ['Gaji Karyawan Rahasia', 'Biaya biasa']]], fields=[ref])
            self.assertFalse(err, data)
            self.assertEqual({r[ref] for r in data['data']}, {'Biaya biasa'}, model)
        self.assertTrue(self.tool(connection, 'get_record', model='account.move', id=pay.id)[1])
        self.assertFalse(self.tool(connection, 'get_record', model='account.move', id=normal.id)[1])
        total, err = self.tool(connection, 'aggregate', model='account.move.line', domain=[['name', '=', 'Gaji Karyawan Rahasia']], measures=[{'field': 'debit', 'op': 'sum'}])
        self.assertFalse(err, total)
        self.assertNotIn('7654321', json.dumps(total))
        for model, path in (('account.journal', 'last_statement_id.line_ids.move_id.ref'), ('res.partner', 'invoice_ids.ref')):
            self.assertTrue(self.tool(connection, 'search_records', model=model, domain=[[path, 'ilike', 'Gaji']])[1], path)
        paid = self.env['account.payment'].create({'payment_type': 'outbound', 'partner_id': worker.work_contact_id.id, 'amount': 7654321})
        self.assertTrue(self.tool(connection, 'get_record', model='account.payment', id=paid.id)[1], 'pembayaran gaji ke karyawan')
        report = _filter_report(connection._user_env(), {'report': 'umur_hutang'}, {'baris': [{'baris': '  Karyawan Rahasia', 'nilai': ['7.654.321']}, {'baris': 'PT Lain', 'nilai': ['5']}, {'baris': 'Total', 'nilai': ['7.654.326']}]})
        self.assertNotIn('7.654.326', json.dumps(report), 'total dikurangi baris lain = gaji')
        self.assertNotIn('Rahasia', json.dumps(report))
        self.assertNotIn('7.654.321', json.dumps(report))
        self.assertIn('PT Lain', json.dumps(report))

        # ID tebakan pada alat usul tidak boleh membuka nama jurnal gaji
        for model, rec in (('account.move', pay), ('account.move.line', pay.line_ids[0]), ('res.partner', worker.work_contact_id)):
            text, err = self.tool(connection, 'propose_update', model=model, ids=[rec.id], values={'ref' if model == 'account.move' else 'name': 'x'}, reason='uji')
            self.assertTrue(err, model)
            self.assertNotIn('Rahasia', text)

    def test_only_reviewed_models_are_open(self):
        boss = self._user('bos_dua', [self.group_mcp.id], 'base.group_system', 'base.group_partner_manager')
        self._cost_right(boss)
        connection, _key = self.connect(boss, free_search=True)
        for model in ('purchase.order', 'purchase.order.line', 'account.invoice.report', 'account.batch.payment', 'clickerp.anomaly', 'product.supplierinfo', 'resource.calendar.leaves',
                      'res.partner.bank', 'clickerp.partner.address', 'stock.avco.report', 'pi.supplier.quotation.line'):
            self.assertTrue(self.tool(connection, 'search_records', model=model)[1], model)
        for field in ('debit', 'credit', 'total_invoiced', 'bank_ids', 'employee_ids', 'user_ids', 'message_ids'):
            self.assertTrue(self.tool(connection, 'search_records', model='res.partner', fields=[field])[1], field)
            self.assertTrue(self.tool(connection, 'search_records', model='res.partner', domain=[[field, '!=', False]])[1], field)

    def test_purchase_documents_hidden_without_cost(self):
        """Tagihan pemasok memuat harga beli: butuh hak DAN pilihan."""
        self._sale()
        accountant = self._user('akuntan_dua', [self.group_mcp.id], 'account.group_account_manager')
        self._cost_right(accountant)
        bill = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': self.partner.id, 'invoice_date': fields.Date.today(), 'invoice_line_ids': [
            Command.create({'product_id': self.product.id, 'price_unit': 90000, 'tax_ids': [Command.clear()]})]})
        for show in (False, True):
            connection, _key = self.connect(accountant, free_search=True, show_cost=show)
            self.assertEqual(self.tool(connection, 'get_record', model='account.move', id=bill.id)[1], not show)
            data, err = self.tool(connection, 'search_records', model='account.move.line', domain=[['move_id', '=', bill.id]], fields=['price_unit'])
            self.assertFalse(err, data)
            self.assertEqual(bool(data['data']), show)

    def test_today_never_reveals_cost(self):
        if 'clickerp.insight' not in self.env:
            self.skipTest('Insight tidak terpasang')
        items = [{'code': c, 'title': c, 'body': 'Rp 90.000', 'severity': 'info', 'res_model': m, 'count': 1} for c, m in (
            ('slow_stock', 'product.product'), ('stale_leads', 'crm.lead'), ('aturan_baru', 'sale.order'), ('payslips_unpaid', 'hr.payslip'))]
        Insight = type(self.env['clickerp.insight'])
        with patch.object(Insight, 'get_feed', lambda self, force=False, wait=False: {'items': items}):
            connection, _key = self.connect(self.user, free_search=True, area_product=True)
            data, err = self.tool(connection, 'pekerjaan_hari_ini')
            self.assertFalse(err, data)
            self.assertEqual([i['judul'] for i in data['pekerjaan']], ['stale_leads'])

    # ---- usulan
    def _propose(self, connection, **args):
        text, err = self.tool(connection, 'usulkan_penawaran', **{'pelanggan': self.partner.id, 'baris': [{'produk': self.product.id, 'jumlah': 3}], **args})
        return text, err, self.env['clickerp.ai.action'].search([('connection_id', '=', connection.id)])

    def test_quotation_waits_for_approval(self):
        self._sale()
        connection, _key = self.connect(self.sales, allow_propose=True)
        before = self.env['sale.order'].search_count([])
        text, err, action = self._propose(connection)
        self.assertFalse(err, text)
        self.assertIn(f'/{action.id}', text)
        self.assertEqual((self.env['sale.order'].search_count([]), action.state), (before, 'pending'))
        self.assertIn('450', action.with_user(self.sales).detail_html)
        self.assertEqual(self._propose(connection)[2], action, 'usulan yang sama tidak digandakan')
        action.with_user(self.sales).action_approve()
        self.assertEqual(action.state, 'done', action.result)
        order = self.env['sale.order'].browse(action.res_ids)
        self.assertEqual((order.state, order.partner_id, order.order_line.product_uom_qty, order.order_line.price_unit), ('draft', self.partner, 3, 150000))
        status, err = self.tool(connection, 'status_usulan', nomor=action.id)
        self.assertEqual(status['usulan'][0]['status'], 'Terlaksana')

    def test_ai_cannot_set_prices_or_bad_lines(self):
        self._sale()
        connection, _key = self.connect(self.sales, allow_propose=True)
        for lines in ([{'produk': self.product.id, 'jumlah': 1, 'harga': 1}], [{'produk': self.product.id, 'jumlah': 0}], [{'produk': self.product.id, 'jumlah': -1}], [], [{'produk': 'produk ngawur zz', 'jumlah': 1}]):
            _text, err, action = self._propose(connection, baris=lines)
            self.assertTrue(err, lines)
            self.assertFalse(action)

    def test_no_tool_can_approve(self):
        self.assertFalse([n for n in CATALOG if 'approve' in n or 'setuju' in n])
        connection, _key = self.connect(self.user, free_search=True, allow_propose=True)
        _text, err = self.tool(connection, 'propose_action', model='clickerp.ai.action', ids=[1], method='action_approve', reason='x')
        self.assertTrue(err)

    def test_stale_and_expired_proposals_do_nothing(self):
        manager = self._user('kontak', [self.group_mcp.id], 'base.group_partner_manager')
        connection, _key = self.connect(manager, free_search=True, allow_propose=True)

        def propose():
            _text, err = self.tool(connection, 'propose_update', model='res.partner', ids=[self.partner.id], values={'city': 'Bandung'}, reason='uji')
            self.assertFalse(err, _text)
            return self.env['clickerp.ai.action'].search([('connection_id', '=', connection.id)], limit=1)
        action = propose()
        self.env.flush_all()
        self.env.cr.execute("UPDATE res_partner SET write_date = write_date + interval '1 minute' WHERE id = %s", (self.partner.id,))
        self.env.invalidate_all()
        action.with_user(manager).action_approve()
        self.assertEqual(action.state, 'rejected')
        self.assertIn('berubah', action.result)
        action = propose()
        self.env.flush_all()
        self.env.cr.execute("UPDATE clickerp_ai_action SET create_date = create_date - interval '8 days' WHERE id = %s", (action.id,))
        self.env.invalidate_all()
        action.with_user(manager).action_approve()
        self.assertEqual(action.state, 'rejected')
        self.assertNotEqual(self.partner.city, 'Bandung')
        action = propose()
        action.with_user(manager).action_approve()
        self.assertEqual((action.state, self.partner.city), ('done', 'Bandung'))

    def test_chat_keeps_working_without_connection(self):
        """Alat yang sama tetap jalan dari chat ClickERP, tanpa cakupan koneksi."""
        self._sale()
        env = self.env(user=self.sales)
        text, err = run_tool(env, env['clickerp.ai.conversation'].create({}), 'ringkasan_penjualan', {})
        self.assertFalse(err, text)

    def test_today(self):
        if 'clickerp.insight' not in self.env:
            self.skipTest('Insight tidak terpasang')
        connection, _key = self.connect(self.user)
        data, err = self.tool(connection, 'pekerjaan_hari_ini')
        self.assertFalse(err, data)
        self.assertIsInstance(data['pekerjaan'], list)
