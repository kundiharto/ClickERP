"""Tugas yang menyatu dengan dokumen bisnis (docs/kelola-kerja/README.md)."""
from datetime import date, timedelta

from lxml import etree

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.service.model import call_kw
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase

LINKED = ('sale.order', 'purchase.order', 'account.move', 'crm.lead', 'stock.picking', 'mrp.production', 'hr.applicant', 'clickerp.quality.alert', 'clickerp.eco',
          'clickerp.helpdesk.ticket', 'pi.inquiry', 'pi.creative.request', 'pi.content')


@tagged('post_install', '-at_install', 'clickerp_roles', 'clickerp_project')
class TestTaskLinks(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'no_reset_password': True})
        cls.company = cls.env.company
        cls.sales = cls.person('Sales Tugas', 'clickerp_roles.role_sales')
        cls.supply = cls.person('Pembelian Tugas', 'clickerp_roles.role_supply')
        cls.outsider = cls.person('Staf Lain Tugas')
        cls.customer = cls.env['res.partner'].create({'name': 'Toko Uji Tugas'})
        cls.order = cls.env['sale.order'].create({'partner_id': cls.customer.id, 'user_id': cls.sales.id})
        cls.Service = cls.env['clickerp.task.service']

    @classmethod
    def person(cls, name, *groups):
        login = name.lower().replace(' ', '.') + '@example.com'
        return cls.env['res.users'].create({'name': name, 'login': login, 'email': login, 'tz': 'Asia/Jakarta', 'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
                                            'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})

    def make(self, users=None, name='Telepon pelanggan', who=None, **extra):
        who = who or self.sales
        return self.Service.with_user(who).create_task(self.order.with_user(who), name, users=users if users is not None else who, **extra)

    # ------------------------------------------------------------------ pembuatan
    def test_staff_without_project_right_creates_and_finishes_task(self):
        self.assertFalse(self.sales.has_group('project.group_project_user'))
        task = self.make(users=self.supply, deadline=fields.Datetime.now())
        self.assertEqual((task.sudo().pi_origin_model, task.sudo().pi_origin_id, task.create_uid), ('sale.order', self.order.id, self.sales))
        self.assertEqual(task.sudo().origin_kind, self.env['ir.model'].with_context(lang='id_ID')._get('sale.order').name)
        self.assertIn(self.supply.partner_id, task.sudo().message_partner_ids)
        self.assertIn('Tugas dibuat', self.order.message_ids[0].body)
        mine = task.with_user(self.supply)
        mine.write({'state': '1_done'})
        self.assertTrue(mine.is_closed)
        self.assertIn('Tugas selesai', self.order.message_ids[0].body)

    def test_assignee_cannot_move_or_relink(self):
        task = self.make(users=self.supply).with_user(self.supply)
        other = self.env['project.project'].create({'name': 'Proyek Lain', 'privacy_visibility': 'employees'})
        for vals in ({'project_id': other.id}, {'pi_origin_id': 1}, {'active': False}, {'company_id': False}):
            with self.assertRaises(AccessError):
                task.write(vals)
        task.write({'stage_id': self.env.ref('clickerp_project.stage_doing').id, 'priority': '2'})
        self.assertEqual(task.priority, '2')

    def test_task_is_hidden_from_other_staff(self):
        task = self.make(users=self.supply)
        self.assertFalse(task.with_user(self.outsider).has_access('read'))
        self.assertFalse(self.env['project.task'].with_user(self.outsider).search([('id', '=', task.id)]))
        with self.assertRaises(AccessError):
            task.with_user(self.outsider).write({'state': '1_done'})

    def test_unreadable_document_cannot_get_tasks(self):
        self.assertFalse(self.order.with_user(self.outsider).has_access('read'))
        with self.assertRaises(AccessError):
            self.make(who=self.outsider)
        with self.assertRaises(UserError):
            self.Service._linkable('res.users', self.env.uid)

    def test_other_project_needs_project_right(self):
        project = self.env['project.project'].create({'name': 'Proyek Terbuka', 'privacy_visibility': 'employees'})
        with self.assertRaises(AccessError):
            self.make(project=project)
        manager = self.person('Pengelola Proyek', 'project.group_project_user', 'clickerp_roles.role_sales_manager')
        self.assertEqual(self.make(who=manager, project=project).project_id, project)

    def test_validation_and_code(self):
        with self.assertRaises(ValidationError):
            self.make(name='  ')
        stranger = self.env['res.users'].create({'name': 'Cabang Lain', 'login': 'cabang.lain@example.com', 'company_id': (c := self.env['res.company'].create({'name': 'PT Cabang'})).id, 'company_ids': [(6, 0, c.ids)]})
        with self.assertRaises(ValidationError):
            self.make(users=stranger)
        first = self.make(code='uji.kode')
        self.assertEqual(self.make(code='uji.kode'), first)
        first.sudo().state = '1_done'
        self.assertNotEqual(self.make(code='uji.kode'), first)

    # ------------------------------------------------------------------ dokumen asal
    def test_origin_follows_reader_rights(self):
        task = self.make(users=self.outsider)
        self.assertEqual(task.with_user(self.sales).origin_name, self.order.with_user(self.sales).display_name)
        self.assertEqual(task.with_user(self.sales).action_open_origin()['res_id'], self.order.id)
        hidden = task.with_user(self.outsider)
        self.assertFalse(hidden.origin_open)
        self.assertNotIn(self.order.name, hidden.origin_name)
        with self.assertRaises(AccessError):
            hidden.action_open_origin()
        self.order.with_context(force_delete=True).unlink()
        task.invalidate_recordset()
        self.assertEqual(task.origin_name, 'Dokumen sudah dihapus')

    def test_counts_and_buttons_on_every_linked_document(self):
        task = self.make()
        self.make(name='Kedua')
        order = self.order.with_user(self.sales)
        self.assertEqual((order.clickerp_task_open, order.clickerp_task_total), (2, 2))
        task.sudo().state = '1_canceled'
        order.invalidate_recordset()
        self.assertEqual((order.clickerp_task_open, order.clickerp_task_total), (1, 2))
        self.assertEqual(self.env['project.task'].with_user(self.sales).search_count(order.action_view_tasks()['domain']), 2)
        for model in LINKED:
            with self.subTest(model=model):
                arch = etree.fromstring(self.env[model].get_view(view_type='form')['arch'])
                self.assertEqual(len(arch.xpath("//button[@name='action_view_tasks']")), 1)
                self.assertEqual(len(arch.xpath("/form/sheet//button[@name='action_new_task'][not(ancestor::field)]")), 1)

    def test_inquiry_shows_tasks_of_its_lines(self):
        inquiry = self.env['pi.inquiry'].create({'partner_id': self.customer.id, 'line_ids': [(0, 0, {'name': 'Mikrofon'})]})
        self.env['project.task'].create({'name': 'Cari mikrofon', 'project_id': self.env.ref('clickerp_project.project_followup').id, 'pi_origin_model': 'pi.inquiry.line', 'pi_origin_id': inquiry.line_ids.id})
        self.assertEqual(inquiry.clickerp_task_total, 1)

    # ------------------------------------------------------------------ formulir
    def test_list_button_like_the_browser(self):
        """Peramban mengirim id baris terpilih sebagai argumen pertama, juga saat tidak ada yang dipilih."""
        task = self.make()
        context = self.order.with_user(self.sales).action_view_tasks()['context']
        for ids in ([], task.ids):
            action = call_kw(self.env['project.task'].with_user(self.sales), 'action_new_from_list', [ids], {'context': dict(context)})
            self.assertEqual((action['res_model'], action['context']['default_res_id']), ('clickerp.task.create', self.order.id))
        with self.assertRaises(UserError):
            call_kw(self.env['project.task'].with_user(self.sales), 'action_new_from_list', [[]], {})

    def test_wizard(self):
        wizard = self.env['clickerp.task.create'].with_user(self.sales).with_context(**self.order.with_user(self.sales).action_new_task()['context'])
        with Form(wizard) as form:
            form.name = 'Kirim contoh barang'
            form.date_deadline = date(2027, 3, 1)
            form.subtasks = 'Siapkan barang\n\nPesan kurir'
            form.user_ids.add(self.outsider)
            self.assertIn(self.outsider.name, form.blind_names)
        task = self.env['project.task'].browse(form.save().action_create_open()['res_id'])
        self.assertEqual(fields.Datetime.context_timestamp(task.with_user(self.sales), task.date_deadline).date(), date(2027, 3, 1))
        self.assertEqual(task.sudo().child_ids.sorted('sequence').mapped('name'), ['Siapkan barang', 'Pesan kurir'])
        self.assertEqual(task.sudo().user_ids, self.sales | self.outsider)

    def test_assignee_form_opens(self):
        """Pelaksana tanpa hak aplikasi Proyek dapat membuka dan mengubah tugasnya lewat formulir biasa."""
        task = self.make(users=self.supply)
        with Form(task.with_user(self.supply)) as form:
            form.date_deadline = fields.Datetime.now() + timedelta(days=2)
        self.assertTrue(task.sudo().date_deadline)
