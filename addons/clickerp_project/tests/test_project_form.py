from odoo.fields import Command
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'clickerp_project')
class TestProjectForm(TransactionCase):
    """Formulir proyek dan tugas bisa dipakai pengelola proyek tanpa hak Penjualan, juga saat `sale_project` terpasang."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True})
        cls.manager = new_test_user(cls.env, 'formulir.pengelola', groups='base.group_user,project.group_project_manager')
        cls.partner = cls.env['res.partner'].create({'name': 'Pelanggan Formulir'})
        cls.Project = cls.env['project.project']

    def _billable(self):
        """Proyek yang bisa ditagih dan baris pesanan yang terbaca pengelolanya (sudah tertaut ke tugas)."""
        if 'reinvoiced_sale_order_id' not in self.Project._fields:
            self.skipTest('sale_project tidak terpasang')
        service = self.env['product.product'].create({'name': 'Jasa Formulir', 'type': 'service', 'list_price': 100})
        order = self.env['sale.order'].create({
            'partner_id': self.partner.id, 'order_line': [Command.create({'product_id': service.id, 'product_uom_qty': 1, 'price_unit': 100})]})
        order.action_confirm()
        project = self.Project.create({'name': 'Bisa Ditagih', 'allow_billable': True, 'partner_id': self.partner.id})
        order.order_line.project_id = project
        self.env.flush_all()
        self.env.invalidate_all()
        return project, order.order_line

    def test_new_project(self):
        self.assertFalse(self.manager.has_group('sales_team.group_sale_salesman'))
        with Form(self.Project.with_user(self.manager)) as form:
            form.name = 'Proyek Baru'
        self.assertEqual(form.record.name, 'Proyek Baru')

    def test_new_task(self):
        project = self.Project.create({'name': 'Tempat Tugas'})
        with Form(self.env['project.task'].with_user(self.manager).with_context(default_project_id=project.id)) as form:
            form.name = 'Tugas Baru'
        self.assertEqual(form.record.project_id, project)

    def test_sale_line_on_the_project(self):
        project, line = self._billable()
        with Form(project.with_user(self.manager)) as form:
            form.sale_line_id = line.with_user(self.manager)
        self.assertEqual(project.sale_line_id, line)

    def test_new_project_with_a_sale_line(self):
        """Proyeknya tersimpan dengan baris pesanannya; order yang tidak boleh diubah pengelolanya dibiarkan."""
        _project, line = self._billable()
        self.manager.group_ids += self.env.ref('base.group_partner_manager')   # formulirnya ikut menyimpan telepon dan email pelanggan
        self.assertFalse(line.order_id.project_id)
        with Form(self.Project.with_user(self.manager)) as form:
            form.name = 'Dari Pesanan'
            form.allow_billable = True
            form.partner_id = self.partner
            form.sale_line_id = line.with_user(self.manager)
        self.assertEqual((form.record.name, form.record.sudo().sale_line_id), ('Dari Pesanan', line))
        self.assertFalse(line.order_id.project_id)
        self.assertFalse(line.order_id.with_user(self.manager).has_access('write'))

    def test_salesperson_still_links_the_order(self):
        _project, line = self._billable()
        self.manager.group_ids += self.env.ref('sales_team.group_sale_salesman_all_leads')
        vals = {'name': 'Dari Sales', 'allow_billable': True, 'partner_id': self.partner.id, 'sale_line_id': line.id}
        [saved] = self.Project.with_user(self.manager).web_save(vals, {'sale_line_id': {}})
        self.assertEqual(saved['sale_line_id'], line.id)
        self.assertEqual(line.order_id.project_id.id, saved['id'])

    def test_task_follows_the_sale_line(self):
        project, line = self._billable()
        project.sale_line_id = line
        with Form(self.env['project.task'].with_user(self.manager).with_context(default_project_id=project.id)) as form:
            form.name = 'Tugas Berbayar'
        self.assertEqual(form.record.sudo().sale_line_id, line)

    def test_order_stays_restricted(self):
        """Perbaikannya tidak membuka pesanan proyek kepada yang tidak berhak."""
        project, line = self._billable()
        field = project._fields['reinvoiced_sale_order_id']
        self.assertFalse(project.with_user(self.manager).has_field_access(field, 'read'))
        self.assertNotIn(field.name, Form(project.with_user(self.manager))._view['fields'])

    def test_salesperson_still_gets_the_order(self):
        project, line = self._billable()
        self.manager.group_ids += self.env.ref('sales_team.group_sale_salesman_all_leads')
        # Langsung ke onchange dengan dua field saja, supaya pembatasan harga beli dari modul lain tidak ikut diuji di sini.
        values = {'allow_billable': True, 'partner_id': self.partner.id, 'sale_line_id': line.id}
        result = self.Project.with_user(self.manager).onchange(values, ['sale_line_id'], {'sale_line_id': {}, 'reinvoiced_sale_order_id': {}})
        self.assertEqual(result['value'].get('reinvoiced_sale_order_id'), line.order_id.id)
