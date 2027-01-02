from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    supply_link_origin = fields.Boolean('Kaitkan PO dengan Pesanan di Dokumen Sumber', default=True)
    supply_link_waiting = fields.Boolean('Kaitkan ke Pesanan yang Menunggu', default=False)
    supply_release_auto = fields.Boolean('Lepaskan Kaitan Bila Stok Sudah Cukup', default=False)
    supply_stock_allocates = fields.Boolean('Gudang Mengatur Alokasi', default=False)
    price_check_direct = fields.Boolean('Harga Tetap Langsung Selesai', default=True)
    price_check_days = fields.Integer('Tenggat Cek Harga (hari)', default=3)

    _price_check_days_range = models.Constraint('CHECK(price_check_days > 0)', 'Tenggat cek harga paling sedikit 1 hari.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    supply_link_origin = fields.Boolean(related='company_id.supply_link_origin', readonly=False)
    supply_link_waiting = fields.Boolean(related='company_id.supply_link_waiting', readonly=False)
    supply_release_auto = fields.Boolean(related='company_id.supply_release_auto', readonly=False)
    supply_stock_allocates = fields.Boolean(related='company_id.supply_stock_allocates', readonly=False)
    price_check_direct = fields.Boolean(related='company_id.price_check_direct', readonly=False)
    price_check_days = fields.Integer(related='company_id.price_check_days', readonly=False)
