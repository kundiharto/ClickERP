"""Dua arah titip jual, dinyalakan sendiri-sendiri per perusahaan. Menunya baru ada setelah salah satu perusahaan menyalakannya."""
from odoo import api, fields, models
from odoo.exceptions import UserError

# {pengaturan: [(tanda bahwa fiturnya dipakai, siapa yang mendapatnya)]}. Menunya mengikuti tanda ini, jadi aplikasi lain tidak ikut terbuka bagi yang tidak memakainya.
SWITCHES = {
    'consign_in': [('clickerp_consignment.group_consign_in', 'base.group_user'), ('clickerp_consignment.group_consign_in_buyer', 'purchase.group_purchase_user')],
    'consign_out': [('clickerp_consignment.group_consign_out_sales', 'sales_team.group_sale_salesman'), ('clickerp_consignment.group_consign_out_stock', 'stock.group_stock_user')],
}


class ResGroups(models.Model):
    _inherit = 'res.groups'

    def _get_light_group_xmlids(self):
        return (*super()._get_light_group_xmlids(), *(mark for pairs in SWITCHES.values() for mark, _holder in pairs))


class ResCompany(models.Model):
    _inherit = 'res.company'

    consign_in = fields.Boolean('Pemasok Menitip Barang ke Kita')
    consign_in_document = fields.Selection([('bill', 'Draf tagihan pemasok'), ('order', 'Draf order pembelian')], 'Barang Laku Dibuatkan', default='bill', required=True)
    consign_in_account_id = fields.Many2one('account.account', 'Akun Pokok Barang Titipan', domain="[('company_ids', 'in', id), ('internal_group', '=', 'expense')]")
    consign_out = fields.Boolean('Kita Menitip Barang ke Pelanggan')
    consign_out_days = fields.Integer('Hitung Stok Tiap (hari)', default=30, required=True)
    consign_out_old = fields.Integer('Dianggap Lama Setelah (hari)', default=90, required=True)
    consign_out_auto = fields.Boolean('Pengeluaran Barang Laku Divalidasi Sendiri')

    _consign_days = models.Constraint('CHECK(consign_out_days BETWEEN 0 AND 365 AND consign_out_old BETWEEN 1 AND 3650)', 'Periksa lagi jumlah hari titip jualnya.')

    @api.model
    def _sync_consign_groups(self):
        everyone = self.env['res.company'].sudo().search([])
        for name, pairs in SWITCHES.items():
            used = any(everyone.mapped(name))
            for mark, holder in pairs:
                group, holder = self.env.ref(mark).sudo(), self.env.ref(holder).sudo()
                if used:
                    holder._apply_group(group)
                elif group in holder.implied_ids:
                    holder.implied_ids -= group
        if any(everyone.mapped('consign_in')):      # pemilik stok bawaan; tidak dimatikan lagi, karena bisa dipakai untuk hal lain
            self.env.ref('base.group_user').sudo()._apply_group(self.env.ref('stock.group_tracking_owner').sudo())

    @api.model_create_multi
    def create(self, vals_list):
        companies = super().create(vals_list)
        if any(set(SWITCHES) & set(vals) for vals in vals_list):
            self._sync_consign_groups()
        return companies

    def write(self, vals):
        for name in SWITCHES:
            if name in vals and not vals[name]:
                self.filtered(name)._consign_unfinished(name)
        res = super().write(vals)
        if set(SWITCHES) & set(vals):
            self._sync_consign_groups()
        return res

    def _consign_unfinished(self, name):
        """Menunya ikut hilang saat dimatikan, jadi yang belum selesai harus dibereskan dulu."""
        _ = self.env._
        for company in self.sudo():
            left = []
            if name == 'consign_in':
                for vendor in self.env['clickerp.consign.vendor'].sudo().with_context(active_test=False).search([('company_id', '=', company.id)]):
                    if vendor.stock_qty:
                        left.append(_('kembalikan atau jual %(q)g barang titipan %(p)s', q=vendor.stock_qty, p=vendor.partner_id.name))
                    if vendor._open_rows():
                        left.append(_('tagihkan yang laku dari %s', vendor.partner_id.name))
            else:
                left += [_('tarik kembali atau catat laku %(q)g barang di %(p)s', q=point.stock_qty, p=point.partner_id.name)
                         for point in self.env['clickerp.consign.point'].sudo().with_context(active_test=False).search([('company_id', '=', company.id)]) if point.stock_qty]
                left += [_('selesaikan %s', note.display_name) for note in self.env['clickerp.consign.note'].sudo().search([('company_id', '=', company.id), '|', ('state', '=', 'ready'), ('order_id.state', 'in', ('draft', 'sent'))])]
            if left:
                raise UserError(_('Titip jual di %(c)s belum bisa dimatikan. Selesaikan dulu: %(l)s.', c=company.name, l='; '.join(left)))


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    consign_in = fields.Boolean(related='company_id.consign_in', readonly=False)
    consign_in_document = fields.Selection(related='company_id.consign_in_document', readonly=False, required=True)
    consign_in_account_id = fields.Many2one(related='company_id.consign_in_account_id', readonly=False, domain="[('company_ids', 'in', company_id), ('internal_group', '=', 'expense')]")
    consign_out = fields.Boolean(related='company_id.consign_out', readonly=False)
    consign_out_days = fields.Integer(related='company_id.consign_out_days', readonly=False)
    consign_out_old = fields.Integer(related='company_id.consign_out_old', readonly=False)
    consign_out_auto = fields.Boolean(related='company_id.consign_out_auto', readonly=False)

    @api.onchange('consign_in')
    def _onchange_consign_in(self):
        if self.consign_in:
            self.group_stock_tracking_owner = True

    def set_values(self):
        super().set_values()
        self.env['res.company']._sync_consign_groups()
