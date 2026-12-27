from odoo import fields, models


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

    workcenter_id = fields.Many2one('mrp.workcenter', 'Pusat Kerja', index='btree_not_null', check_company=True, tracking=True,
                                    help='Alat ini muncul sebagai pilihan saat operator meminta perawatan dari Shop Floor.')


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'

    workcenter_id = fields.Many2one('mrp.workcenter', 'Pusat Kerja', index='btree_not_null', readonly=True, copy=False)
