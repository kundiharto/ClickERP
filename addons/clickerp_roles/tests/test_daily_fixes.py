from datetime import timedelta

from odoo import fields
from odoo.addons.clickerp_mrp_panel.models.rules import mrp_low_oee
from odoo.tests import Form, tagged

from .test_insights_adapter import AdapterCase


@tagged('post_install', '-at_install', 'clickerp_roles', 'daily_fixes')
class TestDailyFixes(AdapterCase):

    def test_director_gets_the_machine_warning(self):
        director = self.person('Direktur Mesin', 'role_director')
        center = self.env['mrp.workcenter'].create({'name': 'Mesin Pelan'})
        now = fields.Datetime.now()
        loss = {kind: self.env['mrp.workcenter.productivity.loss'].search([('loss_type', '=', kind)], limit=1) for kind in ('productive', 'performance')}
        for kind, hours in (('productive', 1), ('performance', 5)):
            self.env['mrp.workcenter.productivity'].create({'workcenter_id': center.id, 'loss_id': loss[kind].id, 'date_start': now - timedelta(hours=hours), 'date_end': now})
        self.assertIn('Mesin Pelan', self.env['mrp.workcenter'].with_user(director).browse(center.id).name)
        self.assertIn('OEE', mrp_low_oee(self.env(user=director))['title'])

    def test_product_documents_have_two_names(self):
        arch = self.env['product.template'].get_view(view_type='form')['arch']
        self.assertIn('string="Dokumen Teknis"', arch)
        self.assertIn('string="Lampiran Penjualan"', arch)
        self.assertLess(arch.index('action_pi_open_documents'), arch.index('name="action_open_documents"'))
        Form(self.env['product.template'])
