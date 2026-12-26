"""Templat peran: keterangan boleh/tidak pada tiap peran, dan bahan layar pemilihnya (static/src/role_picker).

Batas yang sebenarnya ada di security/. Keterangan di sini hanya menjelaskannya dengan bahasa sehari-hari."""
from odoo import api, fields, models
from odoo.exceptions import AccessError

SALES_OWNED = "Dokumen ini dipegang %s. Anda bisa membaca, berkomentar, dan menyalinnya, tetapi perubahan dilakukan pemegangnya atau Admin Penjualan."

OPTIONAL_APPS = [(('repair.order', 'repair.service.line', 'repair.tags'), ('repair.menu_repair_order', 'repair.repair_order_menu'))]


class ResGroups(models.Model):
    _inherit = 'res.groups'

    role_area = fields.Char('Bidang')
    role_allow = fields.Text('Boleh')
    role_deny = fields.Text('Tidak Boleh')

    @api.model
    def _clickerp_open_optional_apps(self):
        """Hak baca pimpinan untuk aplikasi pilihan. Tidak ditulis di ir.access.csv karena modelnya belum tentu ada."""
        group = self.env.ref('clickerp_roles.group_business_view')
        for models_, menus in OPTIONAL_APPS:
            if any(name not in self.env for name in models_):
                continue
            for name in models_:
                model = self.env['ir.model']._get(name)
                if not self.env['ir.access'].search_count([('model_id', '=', model.id), ('group_id', '=', group.id)], limit=1):
                    self.env['ir.access'].create({'name': f'Pimpinan membaca {name}', 'model_id': model.id, 'group_id': group.id, 'operation': 'r'})
            for xmlid in menus:
                menu = self.env.ref(xmlid, raise_if_not_found=False)
                if menu:
                    menu.group_ids = [(4, group.id)]


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _default_view_group_hierarchy(self):
        """Peran dipilih lewat kartu yang bisa lebih dari satu, jadi dikeluarkan dari daftar pilihan tunggal bawaan."""
        data = self.env['res.groups']._get_view_group_hierarchy()
        privilege = self.env.ref('clickerp_roles.privilege_roles', raise_if_not_found=False)
        if not privilege:
            return data
        roles = [{'id': g.id, 'name': g.name, 'area': g.role_area or self.env._('Lainnya'), 'allow': g.role_allow or g.comment or '', 'deny': g.role_deny or ''}
                 for g in privilege.sudo().group_ids.sorted(lambda g: (g.sequence, g.id))]
        categories = [dict(c, privilege_ids=[p for p in c['privilege_ids'] if p != privilege.id]) for c in data['categories']]
        return {**data, 'categories': [c for c in categories if c['privilege_ids']], 'clickerp_roles': roles}

    view_group_hierarchy = fields.Json(default=_default_view_group_hierarchy)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    held_by_note = fields.Char(compute='_compute_held_by_note')

    @api.depends('user_id')
    @api.depends_context('uid')
    def _compute_held_by_note(self):
        for order in self:
            order.held_by_note = order._origin.id and order.user_id and not order.has_access('write') and self.env._(SALES_OWNED, order.user_id.name)


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    held_by_note = fields.Char(compute='_compute_held_by_note')

    @api.depends('user_id')
    @api.depends_context('uid')
    def _compute_held_by_note(self):
        for lead in self:
            lead.held_by_note = lead._origin.id and lead.user_id and not lead.has_access('write') and self.env._(SALES_OWNED, lead.user_id.name)


class Dashboard(models.AbstractModel):
    _inherit = 'clickerp.dashboard'

    # Pimpinan membaca bidang-bidang ini tanpa memegang grup pengerjanya.
    _BUSINESS_VIEWS = {'sales_team.group_sale_salesman', 'sales_team.group_sale_salesman_all_leads', 'purchase.group_purchase_user', 'stock.group_stock_user'}

    def _has(self, groups):
        return super()._has(groups) or bool(self._BUSINESS_VIEWS & set(groups)) and self.env.user.has_group('clickerp_roles.group_business_view')


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def button_validate(self):
        """Yang memesan bukan yang menyatakan barangnya sudah datang. Hak tulis Pembelian atas penerimaan tetap ada karena dipakai saat order diubah atau dibatalkan."""
        user = self.env.user
        if not self.env.su and user.has_group('clickerp_roles.role_supply') and not user.has_group('stock.group_stock_user'):
            raise AccessError(self.env._('Barang masuk dan keluar divalidasi oleh Staf Gudang. Bila Anda juga bertugas di gudang, minta Administrator menambahkan peran Staf Gudang.'))
        return super().button_validate()


class StockWarehouseOrderpoint(models.Model):
    _inherit = 'stock.warehouse.orderpoint'

    def _quantity_in_progress(self):
        """Jumlah yang sedang dipesan atau dirakit. Pembelian perlu angkanya untuk memutuskan pesan berapa, tanpa hak membuka perintah produksinya."""
        return super(StockWarehouseOrderpoint, self.sudo())._quantity_in_progress()
