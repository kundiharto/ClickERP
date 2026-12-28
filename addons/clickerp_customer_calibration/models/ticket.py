"""Nomor seri yang tidak ada di pengiriman dicari di Alat Pelanggan, mis. alat lama yang didaftarkan dengan tangan."""
from odoo import api, models
from odoo.tools.sql import escape_like_value


class HelpdeskTicket(models.Model):
    _inherit = 'clickerp.helpdesk.ticket'

    def _customer_unit(self):
        """Tepat satu alat dengan nomor itu. Yang sama pada beberapa produk dipersempit dengan produk lalu pelanggan tiket."""
        self.ensure_one()
        Unit = self.env['clickerp.customer.unit'].sudo()
        number = (self.serial or '').strip()
        units = Unit.search([('company_id', '=', (self.company_id or self.env.company).id), ('serial', '=ilike', escape_like_value(number))], limit=20) if number else Unit
        for narrow in (lambda u: u.product_id == self.product_id, lambda u: u.partner_id == self.partner_id.commercial_partner_id):
            if len(units) > 1:
                units = units.filtered(narrow) or units
        return units if len(units) == 1 else Unit

    def _apply_serial(self):
        res = super()._apply_serial()
        for rec in self.filtered(lambda t: t.serial and not t.sudo().delivery_line_id):
            unit = rec._customer_unit()
            if not unit:
                continue
            if unit.move_line_id:       # nomornya ditambahkan belakangan pada kiriman yang tercatat
                rec.sudo().delivery_line_id = unit.move_line_id
            else:
                rec.product_id = unit.product_id.with_env(rec.env)       # nomor yang dikoreksi tidak boleh meninggalkan data alat sebelumnya
                rec.delivered_on, rec.warranty_months = unit.delivered_on, unit.product_id.product_tmpl_id.quote_warranty_months
            rec.partner_id = rec.partner_id or unit.partner_id.with_env(rec.env)
        return res

    @api.depends('serial', 'delivery_line_id', 'partner_id', 'product_id')
    def _compute_asset_warning(self):
        super()._compute_asset_warning()
        for rec in self.filtered(lambda t: t.serial and not t.delivery_line_id and t.asset_warning):
            unit = rec._customer_unit()
            if unit:
                rec.asset_warning = False if not rec.partner_id or unit.partner_id == rec.partner_id.commercial_partner_id else \
                    self.env._('Alat dengan nomor ini terdaftar milik %s, bukan pelanggan tiket ini.', unit.partner_id.name)
