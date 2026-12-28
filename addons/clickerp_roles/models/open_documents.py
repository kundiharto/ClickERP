"""Dokumen yang boleh dibaca harus bisa dibuka.

Beberapa hitungan di formulir membaca dokumen lain dengan hak pembacanya, jadi seluruh formulirnya gagal terbuka bagi peran yang tidak
memegang dokumen lain itu. Yang dihitung di sini hanya jumlahnya; isinya tetap tertutup."""
from odoo import api, models

SEES_PRICE = ('sales_team.group_sale_salesman', 'account.group_account_invoice', 'account.group_account_readonly', 'clickerp_roles.group_business_view')
PRICES = ('price_unit', 'technical_price_unit', 'price_subtotal', 'price_total', 'price_tax', 'price_reduce_taxexcl', 'price_reduce_taxinc', 'discount', 'tax_ids', 'tax_totals',
          'amount_untaxed', 'amount_tax', 'amount_total', 'amount_to_invoice', 'amount_invoiced')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _get_invoiced(self):
        orders = self if self.env.su or self.env['account.move'].has_access('read') else self.sudo()
        return super(SaleOrder, orders)._get_invoiced()

    @api.model
    def _hides_price(self):
        """Gudang dan Produksi membuka pesanan untuk melihat barang, jumlah, dan jadwalnya, bukan nilainya."""
        user = self.env.user
        return not self.env.su and not any(user.has_group(group) for group in SEES_PRICE) and (user.has_group('stock.group_stock_user') or user.has_group('mrp.group_mrp_user'))

    @api.model
    def _get_view_cache_key(self, view_id=None, view_type='form', **options):
        return (*super()._get_view_cache_key(view_id, view_type, **options), self._hides_price())

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type in ('form', 'list') and self._hides_price():
            for node in arch.xpath(' | '.join(f"//field[@name='{name}'] | //label[@for='{name}']" for name in PRICES)):
                node.getparent().remove(node)
        return arch, view


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    def _with_groups(self):
        return self if self.env.su or self.env['mrp.production.group'].has_access('read') else self.sudo()

    def _compute_mrp_production_child_count(self):
        return super(MrpProduction, self._with_groups())._compute_mrp_production_child_count()

    def _compute_mrp_production_all_child_count(self):
        return super(MrpProduction, self._with_groups())._compute_mrp_production_all_child_count()

    def _compute_mrp_production_source_count(self):
        return super(MrpProduction, self._with_groups())._compute_mrp_production_source_count()

    def _compute_mrp_production_backorder(self):
        return super(MrpProduction, self._with_groups())._compute_mrp_production_backorder()


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _compute_tax_totals(self):
        """Tagihan dari pengeluaran karyawan: totalnya sudah boleh dibaca, tetapi pajaknya dihitung dari berkas pengeluarannya."""
        expenses = self.sudo().line_ids.expense_id
        closed = expenses and not self.env.su and not expenses.with_env(self.env).has_access('read')
        return super(AccountMove, self.sudo() if closed else self)._compute_tax_totals()
