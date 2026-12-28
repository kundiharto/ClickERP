from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    supply_link_origin = fields.Boolean('Kaitkan PO dengan Pesanan di Dokumen Sumber', default=True)
    supply_link_waiting = fields.Boolean('Kaitkan ke Pesanan yang Menunggu', default=False)
    supply_release_auto = fields.Boolean('Lepaskan Kaitan Bila Stok Sudah Cukup', default=False)
    supply_stock_allocates = fields.Boolean('Gudang Mengatur Alokasi', default=False)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    supply_link_origin = fields.Boolean(related='company_id.supply_link_origin', readonly=False)
    supply_link_waiting = fields.Boolean(related='company_id.supply_link_waiting', readonly=False)
    supply_release_auto = fields.Boolean(related='company_id.supply_release_auto', readonly=False)
    supply_stock_allocates = fields.Boolean(related='company_id.supply_stock_allocates', readonly=False)
