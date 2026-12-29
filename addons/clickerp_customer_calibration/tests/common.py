from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.tests import new_test_user

from odoo.addons.clickerp_helpdesk_stock.tests.common import AssetCommon


class UnitCommon(AssetCommon):
    """Dua pelanggan, satu kategori yang dikalibrasi setahun sekali, serta sales, manajer, agen, dan petugas mutu."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['clickerp.customer.unit'].with_context(active_test=False).search([]).unlink()
        cls.env['product.category'].search([]).write({'recal_months': 0, 'recal_skip': False})
        cls.sales = new_test_user(cls.env, 'sales_alat', 'base.group_user,sales_team.group_sale_salesman', name='Sales Alat', tz='Asia/Jakarta')
        cls.mate = new_test_user(cls.env, 'sales_rekan', 'base.group_user,sales_team.group_sale_salesman', name='Sales Rekan', tz='Asia/Jakarta')
        cls.boss = new_test_user(cls.env, 'manajer_jual', 'base.group_user,sales_team.group_sale_manager', name='Manajer Jual', tz='Asia/Jakarta')
        cls.issuer = new_test_user(cls.env, 'penerbit_hasil', 'base.group_user,clickerp_quality.group_quality_manager', name='Penerbit Hasil', tz='Asia/Jakarta')
        cls.root_categ = cls.env['product.category'].create({'name': 'Alat Ukur Uji', 'recal_months': 12})
        cls.categ = cls.env['product.category'].create({'name': 'Anemometer Uji', 'parent_id': cls.root_categ.id})
        (cls.device | cls.plain).categ_id = cls.categ
        cls.plain.product_tmpl_id.recal_skip = True
        cls.bulk = cls.env['product.product'].create({'name': 'Termometer Tanpa Seri', 'type': 'consu', 'is_storable': True, 'categ_id': cls.categ.id})
        cls.service = cls.env['product.product'].create({'name': 'Jasa Kalibrasi Uji', 'type': 'service', 'list_price': 650000})
        if 'clickerp.warranty.policy' in cls.env:
            cls.env['clickerp.warranty.policy']._for(cls.env.company).track = 'off'      # yang diuji di sini hanya karena kalibrasinya
        cls.policy = cls.env['clickerp.recal.policy']._for(cls.env.company)
        cls.policy.write({'service_product_id': cls.service.id, 'ahead_days': 60, 'history_months': 36, 'remind': True})
        cls.customer.user_id = cls.sales
        cls.Unit = cls.env['clickerp.customer.unit']
        cls.today = cls.env.company._clickerp_local_day()
        category = cls.env['maintenance.equipment.category'].create({'name': 'Acuan Uji', 'needs_calibration': True})
        cls.standard = cls.env['maintenance.equipment'].create({'name': 'Anemometer Acuan', 'serial_no': 'STD-1', 'category_id': category.id})
        cls.standard_plan = cls.env['maintenance.request'].create({'name': 'Kalibrasi', 'equipment_id': cls.standard.id, 'maintenance_type': 'preventive',
                                                                   'schedule_date': fields.Datetime.now() + timedelta(days=100)})

    @classmethod
    def sold(cls, product=None, serial=None, qty=1, months_ago=11, partner=None):
        """Barang yang sudah dikirim sekian bulan lalu, lalu daftarnya diperbarui."""
        when = fields.Datetime.now() - relativedelta(months=months_ago)
        order, picking = cls.deliver(partner or cls.customer, product or cls.device, serial, date=when, qty=qty)
        cls.Unit._sync_deliveries(cls.env.company)
        return cls.Unit.with_context(active_test=False).search([('picking_id', '=', picking.id)]).with_context(active_test=True)

    @classmethod
    def give_back(cls, picking, qty=None):
        back = cls.env['stock.picking'].browse(picking.action_return()['res_id'])
        for move in back.move_ids:
            move.product_uom_qty = qty or move.origin_returned_move_id.quantity
        back.action_confirm()
        back.action_assign()
        for line, source in zip(back.move_line_ids, picking.move_line_ids):
            line.lot_id = source.lot_id
        back.move_ids.picked = True
        back.with_context(skip_backorder=True).button_validate()
        assert back.state == 'done', back.state
        return back
