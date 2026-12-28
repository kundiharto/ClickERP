from datetime import datetime
from unittest.mock import patch

from freezegun import freeze_time
from lxml import etree

from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'clickerp_project')
class TestInstallProject(TransactionCase):
    """Proyek instalasi dari pesanan: tugasnya dari templat, tertaut dua arah, tidak pernah dobel, dan Keuangan dikabari sekali."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True})
        cls.company = cls.env['res.company'].create({'name': 'Perusahaan Instalasi Uji'})
        cls.env.user.write({'company_ids': [Command.link(cls.company.id)], 'company_id': cls.company.id})
        cls.env = cls.env(context={**cls.env.context, 'allowed_company_ids': cls.company.ids})
        both = 'base.group_user,project.group_project_manager,sales_team.group_sale_salesman_all_leads'
        cls.manager = cls.person('instalasi.pengelola', both)
        cls.service = cls.person('instalasi.layanan', 'base.group_user,project.group_project_manager')
        cls.sales = cls.person('instalasi.sales', 'base.group_user,sales_team.group_sale_salesman_all_leads')
        cls.finance = cls.person('instalasi.keuangan', 'base.group_user,account.group_account_invoice')
        cls.technician = cls.person('instalasi.teknisi', 'base.group_user')
        cls.customer = cls.env['res.partner'].create({'name': 'Pabrik Contoh'})
        cls.product = cls.env['product.product'].create({'name': 'Mesin Uji', 'type': 'consu', 'list_price': 1000})
        cls.template = cls.env.ref('clickerp_project.project_template_install', raise_if_not_found=False)

    @classmethod
    def person(cls, login, groups):
        return new_test_user(cls.env, login, groups=groups, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)], tz='Asia/Jakarta')

    def order(self, confirm=True, **vals):
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'company_id': self.company.id,
                                               'order_line': [Command.create({'product_id': self.product.id, 'product_uom_qty': 1, 'price_unit': 1000})], **vals})
        if confirm:
            order.action_confirm()
        return order

    def install(self, order=None, who=None):
        order = order or self.order()
        order.with_user(who or self.manager).action_create_install_project()
        return order.install_project_id

    def handover(self, project):
        return project.task_ids.filtered('is_handover')

    def billing(self, order):
        return self.env['project.task'].search([('pi_origin_model', '=', 'sale.order'), ('pi_origin_id', '=', order.id), ('pi_task_code', '=', 'install_handover')])

    # ------------------------------------------------------------------ templat
    def test_template_ships_with_five_tasks(self):
        self.assertTrue(self.template.is_template)
        self.assertEqual(self.template.task_ids.sorted('sequence').mapped('name'), ['Survei lokasi', 'Kirim alat', 'Pasang dan uji coba', 'Pelatihan pengguna', 'Berita acara serah terima'])
        self.assertEqual(self.handover(self.template).name, 'Berita acara serah terima')

    def test_template_tasks_are_not_work(self):
        """Pelaksana bawaan boleh ditulis di templatnya tanpa tugas templat itu muncul di Pekerjaan Saya."""
        self.template.task_ids.user_ids = self.technician
        titles = [i['title'] for i in self.env['clickerp.my.work'].with_user(self.technician).get_items()['items']]
        self.assertNotIn('Survei lokasi', titles)
        self.install()
        titles = [i['title'] for i in self.env['clickerp.my.work'].with_user(self.technician).get_items()['items']]
        self.assertEqual(titles.count('Survei lokasi'), 1)

    # ------------------------------------------------------------------ dari pesanan
    @freeze_time('2026-11-02 03:00:00')
    def test_project_from_order(self):
        order = self.order(commitment_date=datetime(2026, 11, 20, 18, 0))   # 21 November di Jakarta
        project = self.install(order)
        self.assertFalse(project.is_template)
        self.assertEqual((project.name, project.partner_id, project.company_id), (f'Instalasi {order.name} – Pabrik Contoh', self.customer, self.company))
        self.assertEqual((str(project.date_start), str(project.date)), ('2026-11-02', '2026-11-21'))
        self.assertEqual(project.task_ids.sorted('sequence').mapped('name'), self.template.task_ids.sorted('sequence').mapped('name'))
        self.assertEqual(project.install_order_ids, order)
        self.assertEqual(len(self.handover(project)), 1)

    def test_no_promise_no_deadline(self):
        project = self.install()
        self.assertFalse(project.date)
        self.assertFalse(project.date_start)

    @freeze_time('2026-11-02 03:00:00')
    def test_promise_already_passed(self):
        project = self.install(self.order(commitment_date=datetime(2026, 10, 20, 3, 0)))
        self.assertEqual(str(project.date), '2026-10-20')

    def test_second_click_opens_the_same_project(self):
        order = self.order()
        first = self.install(order)
        action = order.with_user(self.manager).action_create_install_project()
        self.assertEqual(order.install_project_id, first)
        self.assertEqual(self.env['project.project'].search_count([('install_order_ids', 'in', order.ids)]), 1)
        self.assertEqual(action['res_model'], 'project.task')

    def test_order_row_is_locked_before_looking(self):
        """Dua klik bersamaan: yang kedua menunggu, lalu menemukan proyek yang pertama."""
        order = self.order()
        cr = type(self.env.cr)
        queries, execute = [], cr.execute

        def spy(cursor, query, *args, **kwargs):
            queries.append(str(query))
            return execute(cursor, query, *args, **kwargs)
        with patch.object(cr, 'execute', spy):
            order.with_user(self.manager).action_create_install_project()
        self.assertTrue(any('FOR UPDATE' in q and 'sale_order' in q for q in queries))

    def test_only_confirmed_orders(self):
        with self.assertRaises(UserError):
            self.install(self.order(confirm=False))

    def test_sales_sees_the_link_but_cannot_create(self):
        order = self.order()
        with self.assertRaises(AccessError):
            order.with_user(self.sales).action_create_install_project()
        arch = etree.fromstring(self.env['sale.order'].with_user(self.sales).get_view(view_type='form')['arch'])
        self.assertFalse(arch.xpath("//button[@name='action_create_install_project']"))
        self.assertTrue(arch.xpath("//button[@name='action_open_install_project']"))
        arch = etree.fromstring(self.env['sale.order'].with_user(self.manager).get_view(view_type='form')['arch'])
        self.assertTrue(arch.xpath("//button[@name='action_create_install_project']"))
        project = self.install(order)
        action = order.with_user(self.sales).action_open_install_project()
        self.assertEqual((action['res_model'], project.with_user(self.sales).has_access('read')), ('project.task', True))

    def test_link_cannot_be_forged(self):
        order, other = self.order(), self.env['project.project'].create({'name': 'Proyek Lain', 'company_id': self.company.id})
        with self.assertRaises(AccessError):
            order.with_user(self.sales).write({'install_project_id': other.id})
        with self.assertRaises(AccessError):
            self.env['project.project'].with_user(self.service).create({'name': 'Proyek Titipan', 'install_order_ids': [Command.link(order.id)]})

    def test_deleted_project_can_be_made_again(self):
        order = self.order()
        self.install(order).unlink()
        self.assertFalse(order.install_project_id)
        self.assertTrue(self.install(order))

    def test_copied_order_starts_without_project(self):
        order = self.order()
        self.install(order)
        self.assertFalse(order.copy().install_project_id)

    # ------------------------------------------------------------------ pilihan templat
    def test_one_chosen_template_is_used(self):
        small = self.env['project.project'].create({'name': 'Instalasi Kecil', 'is_template': True, 'company_id': self.company.id, 'task_ids': [Command.create({'name': 'Pasang saja'})]})
        self.company.install_template_ids = small
        self.assertEqual(self.install().task_ids.mapped('name'), ['Pasang saja'])

    def test_several_templates_are_offered(self):
        small = self.env['project.project'].create({'name': 'Instalasi Kecil', 'is_template': True, 'company_id': self.company.id, 'task_ids': [Command.create({'name': 'Pasang saja'})]})
        self.company.install_template_ids = small | self.template
        order = self.order()
        action = order.with_user(self.manager).action_create_install_project()
        self.assertFalse(order.install_project_id)
        self.assertEqual((action['res_model'], action['target']), ('clickerp.install.project', 'new'))
        form = Form(self.env[action['res_model']].with_user(self.manager).with_context(**action['context']))
        form.template_id = small
        form.save().action_create()
        self.assertEqual(order.install_project_id.task_ids.mapped('name'), ['Pasang saja'])

    def test_no_template_left(self):
        self.template.active = False
        with self.assertRaisesRegex(UserError, 'templat'):
            self.install()

    # ------------------------------------------------------------------ pengelola layanan tanpa hak Penjualan
    def wizard(self, number, template=None):
        template = template or self.template
        Wizard = self.env['project.template.create.wizard'].with_user(self.service).with_context(template_id=template.id, template_name=template.name)
        form = Form(Wizard, view='project.project_project_view_form_simplified_template')
        form.install_order_ref = number
        return form

    def test_service_manager_types_the_order_number(self):
        order = self.order(commitment_date=datetime(2027, 1, 20, 3, 0))
        self.assertFalse(order.with_user(self.service).has_access('read'))
        form = self.wizard(f' {order.name.lower()} ')
        self.assertEqual(form.name, f'Instalasi {order.name} – Pabrik Contoh')
        form.save().create_project_from_template()
        project = order.install_project_id
        self.assertEqual((project.name, project.partner_id, str(project.date)), (form.name, self.customer, '2027-01-20'))
        again = self.wizard(order.name)
        again.name = 'Proyek Kedua'
        with self.assertRaisesRegex(UserError, 'sudah punya proyek'):
            again.save().create_project_from_template()

    def test_order_number_must_be_a_confirmed_order_of_this_company(self):
        draft = self.order(confirm=False)
        for number in (draft.name, 'TIDAK-ADA', '%'):
            form = self.wizard(number)
            form.name = 'Coba'
            with self.assertRaisesRegex(UserError, 'dikonfirmasi'):
                form.save().create_project_from_template()

    def test_wizard_without_number_is_the_ordinary_one(self):
        form = self.wizard(False)
        form.name = 'Proyek Biasa'
        form.save().create_project_from_template()
        self.assertFalse(self.env['project.project'].search([('name', '=', 'Proyek Biasa')]).install_order_ids)

    def test_project_leads_back_to_the_order(self):
        order = self.order()
        project = self.install(order)
        self.assertEqual(project.with_user(self.sales).action_open_install_order()['res_id'], order.id)
        self.assertTrue(project.with_user(self.sales).install_order_open)
        self.assertFalse(project.with_user(self.service).install_order_open)
        with self.assertRaises(AccessError):
            project.with_user(self.service).action_open_install_order()

    # ------------------------------------------------------------------ berita acara
    def upload(self, task, who=None, name='berita-acara.pdf'):
        return self.env['ir.attachment'].with_user(who or self.manager).create({'name': name, 'raw': b'%PDF-1.4 uji', 'res_model': 'project.task', 'res_id': task.id})

    def test_handover_file_tells_finance_once(self):
        order = self.order()
        project = self.install(order)
        task = self.handover(project)
        task.name = 'Dokumen akhir'   # dikenali dari tandanya, bukan dari namanya
        self.assertFalse(self.billing(order))
        self.upload(task)
        bill = self.billing(order)
        self.assertEqual((len(bill), bill.user_ids), (1, self.finance))
        self.assertIn(order.name, bill.name)
        self.assertTrue(project.install_handover_date)
        self.upload(task, name='halaman-2.pdf')
        bill.state = '1_done'
        self.upload(task, name='halaman-3.pdf')
        self.assertEqual(len(self.billing(order)), 1)

    def test_technician_may_upload(self):
        order = self.order()
        task = self.handover(self.install(order))
        task.user_ids = self.technician
        self.upload(task, self.technician)
        self.assertEqual(self.billing(order).user_ids, self.finance)

    def test_file_posted_in_the_chatter(self):
        order = self.order()
        task = self.handover(self.install(order))
        pending = self.env['ir.attachment'].with_user(self.manager).create({'name': 'ba.pdf', 'raw': b'%PDF-1.4', 'res_model': 'mail.compose.message', 'res_id': 0})
        self.assertFalse(self.billing(order))
        task.with_user(self.manager).message_post(body='Sudah ditandatangani', attachment_ids=pending.ids)
        self.assertEqual(len(self.billing(order)), 1)

    def test_other_files_say_nothing(self):
        order = self.order()
        project = self.install(order)
        self.upload(project.task_ids.filtered(lambda t: t.name == 'Survei lokasi'))
        self.upload(self.handover(self.template))
        self.assertFalse(self.billing(order))

    def test_chosen_receiver(self):
        self.company.install_billing_user_id = self.manager
        order = self.order()
        self.upload(self.handover(self.install(order)))
        self.assertEqual(self.billing(order).user_ids, self.manager)

    def test_nothing_left_to_bill(self):
        order = self.order()
        project = self.install(order)
        self.env.flush_all()
        self.env.cr.execute("UPDATE sale_order SET invoice_status = 'invoiced' WHERE id = %s", [order.id])
        order.invalidate_recordset(['invoice_status'])
        self.upload(self.handover(project))
        self.assertFalse(self.billing(order))
        self.assertTrue(project.install_handover_date)

    def test_settings_screen(self):
        settings = self.env['res.config.settings'].create({'install_billing_user_id': self.finance.id, 'install_template_ids': [Command.set(self.template.ids)]})
        settings.execute()
        self.assertEqual((self.company.install_billing_user_id, self.company.install_template_ids), (self.finance, self.template))
        arch = self.env['res.config.settings'].get_view(view_type='form')['arch']
        self.assertIn('install_template_ids', arch)
