"""Pekerjaan Saya terisi dan kosong sendiri mengikuti dokumennya, dan tugas selesai bersama dokumennya."""
from datetime import timedelta

from odoo import fields
from odoo.addons.clickerp_roles.models.my_work_documents import DOCUMENTS
from odoo.addons.clickerp_roles.tests.test_task_links import LINKED, TestTaskLinks as Base
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

TAGS = ('post_install', '-at_install', 'clickerp_roles', 'clickerp_project')


class AutoCase(TransactionCase):
    person = classmethod(Base.person.__func__)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'no_reset_password': True})
        cls.company = cls.env.company
        cls.sales = cls.person('Sales Otomatis', 'clickerp_roles.role_sales')
        cls.supply = cls.person('Pembelian Otomatis', 'clickerp_roles.role_supply')
        cls.customer = cls.env['res.partner'].create({'name': 'Toko Otomatis'})
        cls.product = cls.env['product.product'].create({'name': 'Jasa Uji', 'type': 'service', 'list_price': 100, 'invoice_policy': 'order', 'purchase_method': 'purchase', 'taxes_id': False, 'supplier_taxes_id': False})
        cls.order = cls.env['sale.order'].create({'partner_id': cls.customer.id, 'user_id': cls.sales.id, 'order_line': [(0, 0, {'product_id': cls.product.id})]})

    def rows(self, user, kind=None):
        items = self.env['clickerp.my.work'].with_user(user).get_items()['items']
        return {(i['model'], i['res_id']): i for i in items if not kind or i['kind'] == kind}


@tagged(*TAGS)
class TestAutoDocuments(AutoCase):

    def test_quotation_appears_and_leaves_by_itself(self):
        key = ('sale.order', self.order.id)
        item = self.rows(self.sales)[key]
        self.assertEqual((item['kind'], item['origin'], item['can_done'], item['can_snooze']), ('document', 'Penawaran', False, False))
        self.assertEqual(item['sub'], 'Periksa, lalu kirim ke pelanggan')
        self.assertIn('Toko Otomatis', item['title'])
        self.assertNotIn(key, self.rows(self.supply), 'dokumen orang lain tidak ikut')
        self.order.action_quotation_sent()
        self.assertNotIn(key, self.rows(self.sales), 'sudah terkirim, jadi giliran pelanggan')

    def test_purchase_waits_for_supplier(self):
        order = self.env['purchase.order'].create({'partner_id': self.customer.id, 'user_id': self.supply.id})
        self.assertIn(('purchase.order', order.id), self.rows(self.supply, 'document'))
        order.state = 'sent'
        self.assertNotIn(('purchase.order', order.id), self.rows(self.supply))

    def test_ticket_until_closed(self):
        self.supply.group_ids += self.env.ref('clickerp_roles.role_service')
        team = self.env['clickerp.helpdesk.team'].search([], limit=1) or self.env['clickerp.helpdesk.team'].create({'name': 'Tim Uji'})
        ticket = self.env['clickerp.helpdesk.ticket'].create({'name': 'Mesin mati', 'user_id': self.supply.id, 'team_id': team.id})
        self.assertIn((ticket._name, ticket.id), self.rows(self.supply, 'document'))
        ticket.stage_id = self.env['clickerp.helpdesk.stage'].create({'name': 'Tuntas Uji', 'fold': True, 'team_ids': [(6, 0, team.ids)]})
        self.assertNotIn((ticket._name, ticket.id), self.rows(self.supply))

    def test_pending_approval_is_not_my_turn(self):
        gate = self.env['clickerp.approval.gate'].search([('model_id.model', '=', 'sale.order')], limit=1)
        category = gate.category_id or self.env['clickerp.approval.category'].create({'name': 'Izin Uji', 'approver_ids': [(0, 0, {'user_id': self.supply.id, 'required': True})]})
        request = self.env['clickerp.approval.request'].create({'name': 'Uji', 'category_id': category.id, 'request_owner_id': self.sales.id, 'res_model': 'sale.order', 'res_id': self.order.id,
                                                                'approver_ids': [(0, 0, {'user_id': self.supply.id, 'required': True})]})
        request.action_confirm()
        self.assertEqual(request.state, 'pending')
        self.assertNotIn(('sale.order', self.order.id), self.rows(self.sales, 'document'))

    def test_special_terms_ask_then_wait(self):
        """Penawaran di luar syarat standar: petunjuknya mengajukan, lalu hilang selama penyetuju memutuskan."""
        Control = self.env['clickerp.sale.control']
        Control.search([]).unlink()
        long = self.env['account.payment.term'].create({'name': '60 hari uji', 'line_ids': [(0, 0, {'value': 'percent', 'value_amount': 100, 'nb_days': 60})]})
        Control.create({'company_id': self.company.id, 'payment_term_id': self.env.ref('account.account_payment_term_30days').id}).approver_ids = self.supply
        self.order.payment_term_id = long
        key = ('sale.order', self.order.id)
        self.assertIn('Ajukan Persetujuan', self.rows(self.sales)[key]['sub'])
        order = self.order.with_user(self.sales)
        wizard = self.env['clickerp.sale.exception.wizard'].with_user(self.sales).browse(order.action_request_exception()['res_id'])
        wizard.reason_note = 'Pelanggan lama'
        wizard.action_submit()
        self.assertNotIn(key, self.rows(self.sales))

    def test_one_row_per_document(self):
        self.order.activity_schedule('mail.mail_activity_data_todo', summary='Telepon dulu', user_id=self.sales.id)
        found = [i for i in self.env['clickerp.my.work'].with_user(self.sales).get_items()['items'] if (i['model'], i['res_id']) == ('sale.order', self.order.id)]
        self.assertEqual([i['kind'] for i in found], ['activity'])

    def test_forgotten_documents_do_not_flood(self):
        self.env.flush_all()
        self.env.cr.execute('UPDATE sale_order SET write_date = %s WHERE id = %s', (fields.Datetime.now() - timedelta(days=120), self.order.id))
        self.env.invalidate_all()
        self.assertNotIn(('sale.order', self.order.id), self.rows(self.sales))

    def test_undated_task_and_document_can_share_the_page(self):
        """Tugas dan dokumen sama-sama tanpa tenggat: urutannya tidak boleh membuat halaman gagal."""
        self.env['project.task'].create([{'name': f'Tanpa tenggat {n}', 'user_ids': [(6, 0, self.sales.ids)]} for n in range(3)])
        self.env.flush_all()
        self.env.cr.execute("UPDATE clickerp_sla_instance SET due_at = NULL WHERE res_model = 'sale.order' AND res_id = %s", (self.order.id,))
        self.env.invalidate_all()
        self.assertIn(('sale.order', self.order.id), self.rows(self.sales))

    def test_overdue_opportunities_are_one_row(self):
        today = fields.Date.context_today(self.env['crm.lead'].with_context(tz=self.sales.tz or 'Asia/Jakarta'))   # hari menurut penggunanya
        leads = self.env['crm.lead'].create([
            {'name': f'Proyek {n}', 'type': 'opportunity', 'user_id': self.sales.id, 'date_deadline': today - timedelta(days=n)} for n in (0, 3, 9)])
        self.env['crm.lead'].create({'name': 'Milik lain', 'type': 'opportunity', 'user_id': self.supply.id, 'date_deadline': today - timedelta(days=5)})
        row = self.rows(self.sales)[('crm.lead', False)]
        self.assertEqual((row['title'], row['bucket'], row['date_label']), ('2 peluang lewat Perkiraan Penutupan', 'late', 'Lewat 9 hari'))
        self.assertEqual(self.env['crm.lead'].search(row['action']['domain']), leads[1] | leads[2])
        leads[1].date_deadline = today + timedelta(days=5)
        row = self.rows(self.sales)[('crm.lead', leads[2].id)]
        self.assertIn('Proyek 9', row['title'], 'satu peluang langsung dibuka')
        leads[2].action_set_lost()
        self.assertFalse([key for key in self.rows(self.sales) if key[0] == 'crm.lead'])

    def test_every_listed_document_is_measured(self):
        for model, (owner, domain, _label, _step) in DOCUMENTS.items():
            with self.subTest(model=model):
                self.assertTrue(hasattr(self.env[model], '_work_state'))
                self.env[model].search([(owner, '=', self.env.uid), *domain], limit=1)

    def test_staff_without_documents_can_open(self):
        self.assertFalse(self.rows(self.person('Staf Polos'), 'document'))


@tagged(*TAGS)
class TestCloseWithOrigin(AutoCase):

    def make(self, record=None, **extra):
        return self.env['clickerp.task.service'].with_user(self.sales).create_task((record or self.order).with_user(self.sales), 'Telepon pelanggan', users=self.supply, **extra).sudo()

    def test_closes_when_order_is_really_finished(self):
        task, manual = self.make(subtasks=['Satu', 'Dua']), self.make(follow=False)
        self.assertEqual((task.close_with_origin, manual.close_with_origin), (True, False))
        self.order.action_confirm()
        self.rows(self.supply)
        self.assertFalse(task.is_closed, 'dikonfirmasi belum berarti tuntas')
        self.order._create_invoices().action_post()
        self.assertEqual(self.order.invoice_status, 'invoiced')
        self.assertNotIn(('project.task', task.id), self.rows(self.supply))
        self.assertEqual((task.state, set(task.child_ids.mapped('state')), manual.state), ('1_done', {'1_done'}, '01_in_progress'))
        self.assertIn('Selesai sendiri', task.message_ids[0].body)

    def test_cancelled_order_cancels_task(self):
        task = self.make()
        self.order._action_cancel()
        self.env['clickerp.task.service']._cron_close_finished()
        self.assertEqual(task.state, '1_canceled')

    def test_finished_document_gets_a_manual_task(self):
        self.order._action_cancel()
        self.assertFalse(self.make().close_with_origin, 'pekerjaan susulan pada dokumen yang sudah berakhir tidak langsung tertutup')

    def test_every_linked_document_knows_its_end(self):
        for model in LINKED:
            with self.subTest(model=model):
                self.assertEqual(set(self.env[model].search([], limit=3)._task_ended()) - {'1_done', '1_canceled'}, set())
                done, cancelled = self.env[model]._task_end()
                for domain in (done, cancelled):
                    self.env[model].sudo().search(domain, limit=1)
