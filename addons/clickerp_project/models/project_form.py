from odoo import models


class Project(models.Model):
    """Formulir proyek bagi pengelola yang tidak punya hak Penjualan.

    `sale_project` menampilkan `sale_line_id` kepada mereka, tetapi kodenya mengandaikan hak Penjualan saat formulir dibuka dan disimpan.
    Modul itu bukan dependensi dan dimuat sesudah modul ini, jadi metodenya tidak bisa ditimpa lewat namanya; yang dipakai di sini
    adalah pintu masuk milik inti yang tetap ada walau `sale_project` tidak terpasang."""
    _inherit = 'project.project'

    def _apply_onchange_methods(self, field_name, result, excluded_methods=()):
        order = self._fields.get('reinvoiced_sale_order_id')
        if field_name == 'sale_line_id' and order and not self.has_field_access(order, 'read'):
            # Onchange itu hanya mengisi pesanan yang memang tidak ada di formulir mereka; baris pesanannya sendiri tetap tersimpan.
            excluded_methods = {*excluded_methods, getattr(type(self), '_onchange_sale_line_id', None)}
        return super()._apply_onchange_methods(field_name, result, excluded_methods)

    def web_save(self, vals, specification, next_id=None):
        """Proyek baru dengan baris pesanan: `sale_project` menautkan proyeknya ke order dengan hak pengguna.
        Bila order itu tidak boleh diubahnya, baris pesanan disimpan sesudah proyeknya jadi, dan order dibiarkan."""
        if self or not self._clickerp_order_is_read_only(vals.get('sale_line_id')):
            return super().web_save(vals, specification, next_id=next_id)
        first = {name: value for name, value in vals.items() if name != 'sale_line_id'}
        project = self.browse(super().web_save(first, {})[0]['id'])
        project.write({'sale_line_id': vals['sale_line_id']})
        return (self.browse(next_id) if next_id else project).web_read(specification)

    def _clickerp_order_is_read_only(self, line_id):
        if not line_id or 'sale_line_id' not in self._fields:
            return False
        order = self.env['sale.order.line'].browse(line_id).sudo().order_id
        return not order.project_id and not order.sudo(self.env.su).has_access('write')
