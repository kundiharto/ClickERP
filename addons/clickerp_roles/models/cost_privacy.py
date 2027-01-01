"""Modal dan margin hanya untuk yang berhak (docs/product-intelligence-pricing.md bagian 4).

Hak dipasang pada field, jadi berlaku di semua pintu: layar, RPC, filter, pengelompokan, ekspor, dan spreadsheet.
Perhitungan di server tetap memakai angka aslinya lewat sudo."""
from lxml import etree

from odoo import api, fields, models
from odoo.tools.translate import code_translations

# Modal dan margin pada dokumen penjualan.
COST = 'clickerp_pi_core.group_pi_cost'
# Biaya pada kartu produk dan stok: juga dibutuhkan yang mengerjakan pembelian, produksi, dan pembukuan, serta manajer stok.
# Petugas gudang tidak termasuk: ia bekerja dengan barang, jumlah, dan jadwal, bukan nilainya.
COST_OPERATIONAL = ','.join([
    COST, 'product.group_product_manager', 'purchase.group_purchase_user', 'stock.group_stock_manager', 'mrp.group_mrp_user',
    'account.group_account_invoice', 'account.group_account_readonly'])
# Harga pada order pembelian. Pemasok di portal tetap melihat harga pada ordernya sendiri.
PURCHASE_PRICE = COST_OPERATIONAL + ',base.group_portal'
MARGIN_LABEL = 'Margin (%(percent).0f%%)'


class CarriedPrice(float):
    """Harga satuan yang dibawa server dari baris asalnya. Kiriman dari layar atau RPC tidak pernah bertipe ini, jadi tidak bisa dipalsukan."""


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    standard_price = fields.Float(groups=COST_OPERATIONAL)


class ProductProduct(models.Model):
    _inherit = 'product.product'

    standard_price = fields.Float(groups=COST_OPERATIONAL)
    avg_cost = fields.Monetary(groups=COST_OPERATIONAL)
    total_value = fields.Monetary(groups=COST_OPERATIONAL)

    # Memilih pemasok (mis. untuk perkiraan tanggal kirim di penawaran) membandingkan harga beli tanpa menampilkannya.
    def _prepare_sellers(self, params=False):
        return super(ProductProduct, self.sudo())._prepare_sellers(params).sudo(self.env.su)

    def _select_seller(self, *args, **kwargs):
        info = super(ProductProduct, self.sudo())._select_seller(*args, **kwargs)
        return {key: value.sudo(self.env.su) if isinstance(value, models.BaseModel) else value for key, value in info.items()}


class ProductSupplierinfo(models.Model):
    _inherit = 'product.supplierinfo'

    price = fields.Float(groups=COST_OPERATIONAL)
    price_discounted = fields.Float(groups=COST_OPERATIONAL)
    discount = fields.Float(groups=COST_OPERATIONAL)


class StockLot(models.Model):
    _inherit = 'stock.lot'

    standard_price = fields.Float(groups=COST_OPERATIONAL)
    avg_cost = fields.Monetary(groups=COST_OPERATIONAL)
    total_value = fields.Monetary(groups=COST_OPERATIONAL)


class StockMove(models.Model):
    _inherit = 'stock.move'

    price_unit = fields.Float(groups=COST_OPERATIONAL)
    standard_price = fields.Float(groups=COST_OPERATIONAL)
    value = fields.Monetary(groups=COST_OPERATIONAL)
    value_manual = fields.Monetary(groups=COST_OPERATIONAL)
    value_justification = fields.Text(groups=COST_OPERATIONAL)
    value_computed_justification = fields.Text(groups=COST_OPERATIONAL)
    remaining_value = fields.Monetary(groups=COST_OPERATIONAL)

    # Petugas gudang memproses barang tanpa melihat nilainya. Penggabungan, sisa kiriman, dan penilaian tetap memakai harga aslinya.
    @api.model_create_multi
    def create(self, vals_list):
        if self.has_field_access(self._fields['price_unit'], 'write'):
            return super().create(vals_list)
        prices = [vals.get('price_unit') for vals in vals_list]
        moves = super().create([{key: value for key, value in vals.items() if key != 'price_unit'} for vals in vals_list])
        for move, price in zip(moves, prices, strict=True):
            if isinstance(price, CarriedPrice):
                move.sudo().price_unit = float(price)
        return moves

    def _prepare_move_split_vals(self, qty):
        if self.has_field_access(self._fields['price_unit'], 'read'):
            return super()._prepare_move_split_vals(qty)
        vals = super(StockMove, self.sudo())._prepare_move_split_vals(qty)
        return {**vals, 'price_unit': CarriedPrice(vals.get('price_unit') or 0)}

    def _merge_moves(self, merge_into=False):
        if self.has_field_access(self._fields['price_unit'], 'read'):
            return super()._merge_moves(merge_into)
        return super(StockMove, self.sudo())._merge_moves(merge_into and merge_into.sudo()).sudo(self.env.su)

    def _set_value(self, *args, **kwargs):
        moves = super(StockMove, self.sudo())._set_value(*args, **kwargs)
        return moves.sudo(self.env.su) if isinstance(moves, models.BaseModel) else moves


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    amount_untaxed = fields.Monetary(groups=PURCHASE_PRICE)
    amount_tax = fields.Monetary(groups=PURCHASE_PRICE)
    amount_total = fields.Monetary(groups=PURCHASE_PRICE)
    amount_total_cc = fields.Monetary(groups=PURCHASE_PRICE)
    tax_totals = fields.Json(groups=PURCHASE_PRICE)


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    price_unit = fields.Float(groups=PURCHASE_PRICE)
    technical_price_unit = fields.Float(groups=PURCHASE_PRICE)
    price_unit_product_uom = fields.Float(groups=PURCHASE_PRICE)
    price_unit_discounted = fields.Float(groups=PURCHASE_PRICE)
    discount = fields.Float(groups=PURCHASE_PRICE)
    price_subtotal = fields.Monetary(groups=PURCHASE_PRICE)
    price_subtotal_to_invoice = fields.Monetary(groups=PURCHASE_PRICE)
    price_total = fields.Monetary(groups=PURCHASE_PRICE)
    price_tax = fields.Float(groups=PURCHASE_PRICE)
    non_deductible_tax = fields.Float(groups=PURCHASE_PRICE)
    amount_to_invoice_at_date = fields.Float(groups=PURCHASE_PRICE)


class ApprovalItem(models.Model):
    _inherit = 'clickerp.approval.item'

    asked_price = fields.Float(groups=PURCHASE_PRICE)
    ok_price = fields.Float(groups=PURCHASE_PRICE)
    discount = fields.Float(groups=PURCHASE_PRICE)
    subtotal = fields.Monetary(groups=PURCHASE_PRICE)


class AccountInvoiceReport(models.Model):
    _inherit = 'account.invoice.report'

    price_margin = fields.Monetary(groups=COST_OPERATIONAL)
    inventory_value = fields.Monetary(groups=COST_OPERATIONAL)


class SaleReport(models.Model):
    _inherit = 'sale.report'

    margin = fields.Monetary(groups=COST)
    margin_percent = fields.Float(groups=COST)
    purchase_price = fields.Monetary(groups=COST)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    margin = fields.Monetary(groups=COST)
    margin_percent = fields.Float(groups=COST)

    def _compute_extra_total_fields(self):
        """Baris Margin di bawah total hanya dikirim ke pemegang hak biaya."""
        if self.has_field_access(self._fields['margin'], 'read'):
            return super()._compute_extra_total_fields()
        super(SaleOrder, self.sudo())._compute_extra_total_fields()
        label = code_translations.get_python_translations('sale_margin', self.env.lang or 'en_US').get(MARGIN_LABEL, MARGIN_LABEL)
        for order in self:
            sudo = order.sudo()
            hidden = {MARGIN_LABEL % {'percent': sudo.margin_percent * 100}, label % {'percent': sudo.margin_percent * 100}}
            # Nilai juga dibandingkan supaya baris tetap tertutup bila teks labelnya berubah.
            order.extra_total_fields = [
                dict(group, lines=[line for line in group['lines'] if line['label'] not in hidden and line['value'] != sudo.margin])
                for group in order.extra_total_fields or []]
        return None


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    margin = fields.Float(groups=COST)
    margin_percent = fields.Float(groups=COST)
    purchase_price = fields.Float(groups=COST)

    def _prepare_template_line_values(self):
        vals = super(SaleOrderLine, self.sudo())._prepare_template_line_values()
        return self.env['sale.order.template.line']._without_hidden_cost(vals)


class ProjectProject(models.Model):
    _inherit = 'project.project'

    # Milik `sale_project_margin`, yang tidak selalu terpasang. Tanpa modul itu keduanya tidak tampil di mana pun dan nilainya nol.
    estimated_cost = fields.Monetary(compute='_compute_estimated_cost', export_string_translation=False, groups=COST)
    estimated_cost_ratio = fields.Float(compute='_compute_estimated_cost', export_string_translation=False, groups=COST)

    def _compute_estimated_cost(self):
        compute = getattr(super(), '_compute_estimated_cost', None)
        if compute:
            return compute()
        self.estimated_cost = self.estimated_cost_ratio = 0
        return None

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """Tanpa hak biaya, tombolnya ikut hilang; kalau tidak, yang tersisa hanya tombol kosong."""
        arch, view = super()._get_view(view_id, view_type, **options)
        for button in arch.xpath("//button[@name='action_estimated_margin']"):
            box = etree.Element('t', groups=COST)
            button.addprevious(box)
            box.append(button)
        return arch, view


class SaleOrderTemplateLine(models.Model):
    _inherit = 'sale.order.template.line'

    purchase_price = fields.Float(groups=COST)

    def _prepare_order_line_values(self, *args, **kwargs):
        return self._without_hidden_cost(super(SaleOrderTemplateLine, self.sudo())._prepare_order_line_values(*args, **kwargs))

    def _without_hidden_cost(self, vals):
        """Tanpa hak biaya, modal baris tanpa produk tidak ikut disalin (menulisnya pun ditolak)."""
        if not self.has_field_access(self._fields['purchase_price'], 'write'):
            vals.pop('purchase_price', None)
        return vals


class HrExpense(models.Model):
    _inherit = 'hr.expense'

    # Karyawan biasa hanya perlu tahu apakah jenis pengeluaran punya tarif tetap.
    product_has_cost = fields.Boolean(compute_sudo=True)
    product_has_tax = fields.Boolean(compute_sudo=True)


class HrExpenseSplit(models.TransientModel):
    _inherit = 'hr.expense.split'

    def _compute_from_product_id(self):
        super(HrExpenseSplit, self.sudo())._compute_from_product_id()
