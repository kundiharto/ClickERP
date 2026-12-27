"""Kapan barang pesanan lengkap, dan pesanan mana yang mundur dari jadwal kirimnya.

Tanggalnya berasal dari perkiraan stok yang sama dengan ikon grafik di baris pesanan. Di sini hasilnya disimpan, supaya
bisa disaring di daftar pesanan dan perubahannya bisa dikabarkan ke sales. Nama pemasok dan harga beli tidak ikut."""
from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import format_date

FIELDS = ('ready_state', 'ready_date', 'ready_promise', 'ready_late_date', 'ready_late_days', 'ready_late_items')
BATCH = 100


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    ready_state = fields.Selection([('ready', 'Siap'), ('waiting', 'Menunggu barang'), ('short', 'Belum dipesan')], 'Kesiapan Barang', readonly=True, copy=False, index='btree_not_null')
    ready_date = fields.Date('Barang Lengkap', readonly=True, copy=False, help='Perkiraan tanggal semua barang yang sudah dipesan tersedia.')
    ready_promise = fields.Date('Jadwal Kirim Semula', readonly=True, copy=False)
    ready_late_date = fields.Date('Barang Mundur ke', readonly=True, copy=False)
    ready_late_days = fields.Integer('Mundur (hari)', readonly=True, copy=False)
    ready_late_items = fields.Char('Barang yang Mundur', readonly=True, copy=False)
    ready_changed_at = fields.Datetime('Jadwal Barang Berubah', readonly=True, copy=False)
    ready_label = fields.Char('Perkiraan Lengkap', compute='_compute_ready_label')

    @api.depends('ready_state', 'ready_date', 'ready_late_days')
    @api.depends_context('lang')
    def _compute_ready_label(self):
        for order in self:
            if order.ready_state != 'waiting':
                order.ready_label = {'ready': self.env._('Siap'), 'short': self.env._('Belum dipesan')}.get(order.ready_state, '')
                continue
            day = format_date(self.env, order.ready_date, date_format='d MMM y')
            if order.ready_date < order.company_id._clickerp_local_day():
                order.ready_label = self.env._('%s, belum datang', day)
                continue
            order.ready_label = self.env._('%(day)s, mundur %(count)s hari', day=day, count=order.ready_late_days) if order.ready_late_days else day

    def write(self, vals):
        if not self.env.su and any(name in vals for name in (*FIELDS, 'ready_changed_at')):
            raise AccessError(self.env._('Perkiraan barang lengkap dihitung sistem dari jadwal kedatangan barang.'))
        return super().write(vals)

    def _action_confirm(self):
        out = super()._action_confirm()
        self._wake_ready_date()
        return out

    def _is_delayed(self):
        self.ensure_one()
        return self.state == 'sale' and self.ready_late_days > 0

    # ------------------------------------------------------------------ perhitungan
    def _ready_values(self):
        """Perkiraan satu pesanan dari pengiriman yang belum selesai. Kosong bila tidak ada barang stok yang ditunggu."""
        self.ensure_one()
        day = self.company_id._clickerp_local_day
        seen = short = False
        dates, late = [], []
        for line in self.order_line:
            moves = line.move_ids.filtered(lambda m: m.state not in ('draft', 'done', 'cancel') and m.product_id.is_storable and m._is_consuming())
            if not moves:
                continue
            seen = True
            short |= any(not m.forecast_expected_date and m.product_id.uom_id.compare(m.forecast_availability, m.product_qty) < 0 for m in moves)
            arrivals = [m.forecast_expected_date for m in moves if m.forecast_expected_date]
            if not arrivals:
                continue
            arrival, promise = day(max(arrivals)), day(self.commitment_date or line._expected_date())
            dates.append(arrival)
            if arrival > promise and arrival >= day():        # tanggal yang sudah lewat bukan jadwal baru; tunggu Pembelian memperbaruinya
                late.append(((arrival - promise).days, arrival, promise, line.product_id.name))
        worst = max(late, key=lambda item: item[:2]) if late else (0, False, False, False)
        return {'ready_state': 'short' if short else 'waiting' if dates else 'ready' if seen else False, 'ready_date': max(dates, default=False),
                'ready_promise': worst[2], 'ready_late_date': worst[1], 'ready_late_days': worst[0], 'ready_late_items': ', '.join(dict.fromkeys(item[3] for item in late)) or False}

    def _sync_ready_date(self):
        """Simpan yang berubah saja. Jadwal yang mundur dicatat sebagai peristiwa supaya sales segera dikabari."""
        Event, moved = self.env['clickerp.domain.event'].sudo(), False
        for company, orders in self.sudo().grouped('company_id').items():
            for order in orders.with_company(company):
                vals = order._ready_values() if order.state == 'sale' else dict.fromkeys(FIELDS, False)
                was = order.ready_late_date
                if all((order[name] or False) == (value or False) for name, value in vals.items()):
                    continue
                if vals['ready_late_date'] and vals['ready_late_date'] != was:
                    vals['ready_changed_at'] = fields.Datetime.now()
                order.write(vals)
                if vals['ready_late_date'] != was:
                    moved = True
                    Event._emit('sale.ready.changed', order, {'date': fields.Date.to_string(vals['ready_late_date']) or ''}, key=f'sale.ready.changed:{order.id}:{vals["ready_late_date"]}:{fields.Datetime.now()}')
        if moved:
            self.env.ref('clickerp_pi_core.ir_cron_pi_events').sudo()._trigger()

    @api.model
    def _cron_sync_ready_date(self):
        orders = self.sudo().search(['|', '&', ('state', '=', 'sale'), ('delivery_status', 'in', ('pending', 'started', 'partial')), ('ready_state', '!=', False)])
        left = len(orders)
        for start in range(0, len(orders), BATCH):
            batch = orders[start:start + BATCH]
            batch._sync_ready_date()
            left -= len(batch)
            if self.env.context.get('ir_cron_progress_id'):
                self.env['ir.cron']._commit_progress(len(batch), remaining=left)

    @api.model
    def _wake_ready_date(self):
        cron = self.env.ref('clickerp_roles.ir_cron_ready_date', raise_if_not_found=False)
        if cron:
            cron.sudo()._trigger()


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    def write(self, vals):
        out = super().write(vals)
        if 'date_planned' in vals and any(line.state == 'purchase' for line in self):
            self.env['sale.order']._wake_ready_date()
        return out


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def write(self, vals):
        out = super().write(vals)
        if vals.get('state') in ('purchase', 'cancel'):
            self.env['sale.order']._wake_ready_date()
        return out
