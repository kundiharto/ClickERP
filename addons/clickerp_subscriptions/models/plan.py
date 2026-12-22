from odoo import api, fields, models
from odoo.exceptions import ValidationError

UNITS = [('week', 'Minggu'), ('month', 'Bulan'), ('year', 'Tahun')]


class SubscriptionPlan(models.Model):
    _name = 'clickerp.subscription.plan'
    _description = 'Plan Berulang'
    _order = 'sequence, id'

    name = fields.Char('Plan', required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    billing_number = fields.Integer('Periode Penagihan', default=1, required=True)
    billing_unit = fields.Selection(UNITS, 'Satuan', default='month', required=True)
    auto_close_days = fields.Integer('Tutup Otomatis (hari)', default=0,
                                     help='Tutup langganan bila ada faktur belum dibayar lebih dari jumlah hari ini setelah jatuh tempo. 0 = nonaktif.')
    align_period_start = fields.Boolean('Selaraskan ke Awal Periode',
                                        help='Faktur pertama dihitung prorata sampai awal periode berikutnya (bulan/tahun/minggu kalender).')
    send_invoice_email = fields.Boolean('Kirim Faktur Lewat Email', default=True)
    closable = fields.Boolean('Pelanggan Boleh Menutup', default=True)
    can_renew = fields.Boolean('Pelanggan Boleh Memperpanjang', default=True)
    price_ids = fields.One2many('clickerp.subscription.plan.price', 'plan_id', 'Harga Berulang', copy=True)
    subscription_count = fields.Integer(compute='_compute_count')

    _check_number = models.Constraint('check(billing_number > 0)', 'Periode penagihan harus lebih dari 0.')

    def _compute_count(self):
        data = self.env['sale.order']._read_group([('plan_id', 'in', self.ids), ('sub_state', '=', 'progress')], ['plan_id'], ['__count'])
        counts = {p.id: c for p, c in data}
        for rec in self:
            rec.subscription_count = counts.get(rec.id, 0)

    def _delta(self, times=1):
        self.ensure_one()
        from dateutil.relativedelta import relativedelta
        n = self.billing_number * times
        return relativedelta(**{{'week': 'weeks', 'month': 'months', 'year': 'years'}[self.billing_unit]: n})

    def _months_per_period(self):
        self.ensure_one()
        return {'week': 12.0 / 52.0, 'month': 1.0, 'year': 12.0}[self.billing_unit] * self.billing_number

    def _period_end_aligned(self, day):
        """Awal periode kalender berikutnya setelah `day` (dipakai bila 'selaraskan ke awal periode')."""
        self.ensure_one()
        from datetime import timedelta
        from dateutil.relativedelta import relativedelta
        if self.billing_unit == 'week':
            return day + timedelta(days=7 - day.weekday())
        if self.billing_unit == 'year':
            return day.replace(year=day.year + 1, month=1, day=1)
        return day.replace(day=1) + relativedelta(months=1)


class SubscriptionPlanPrice(models.Model):
    _name = 'clickerp.subscription.plan.price'
    _description = 'Harga Berulang per Plan'

    plan_id = fields.Many2one('clickerp.subscription.plan', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Produk', required=True, domain=[('sale_ok', '=', True)])
    price = fields.Float('Harga Berulang', required=True)

    @api.onchange('product_id')
    def _onchange_product_price(self):
        if self.product_id and not self.price:
            self.price = self.product_id.lst_price

    _unique = models.Constraint('unique(plan_id, product_id)', 'Produk sudah punya harga pada plan ini.')


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    clickerp_recurring = fields.Boolean('Produk Berlangganan', help='Ditagih berulang pada langganan; produk lain hanya ditagih pada faktur pertama.')
