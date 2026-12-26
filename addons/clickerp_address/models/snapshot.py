from odoo import api, fields, models
from odoo.exceptions import UserError

SNAP_FIELDS = ('address_snapshot_json', 'address_formatted_snapshot')


class AddressSnapshotMixin(models.AbstractModel):
    """Alamat dibekukan (immutable) saat dokumen dikonfirmasi: perubahan alamat induk tidak mengubah dokumen lama."""
    _name = 'clickerp.address.snapshot.mixin'
    _description = 'Snapshot alamat dokumen'

    address_snapshot_json = fields.Text('Snapshot alamat (JSON)', readonly=True, copy=False)
    address_formatted_snapshot = fields.Text('Snapshot alamat (cetak)', readonly=True, copy=False)
    _clickerp_snapshot_states = ()

    def _clickerp_snapshot_roles(self):
        """Override per model: {'peran': (partner, tipe_alamat)}."""
        return {}

    def _clickerp_capture_snapshot(self):
        svc = self.env['clickerp.address.service']
        for r in self.filtered(lambda x: not x.address_snapshot_json):
            roles = {k: v for k, v in r._clickerp_snapshot_roles().items() if v[0]}
            if not roles:
                continue
            js, text = svc.snapshot_for_document(roles)
            r.with_context(clickerp_snapshot_force=True).write({'address_snapshot_json': js, 'address_formatted_snapshot': text})

    def _clickerp_snapshot_due(self):
        return self.filtered(lambda r: r.state in r._clickerp_snapshot_states and not r.address_snapshot_json)

    @api.model_create_multi
    def create(self, vals_list):
        for v in vals_list:
            if any(k in v for k in SNAP_FIELDS):
                raise UserError(self.env._('Snapshot alamat hanya dibuat sistem saat konfirmasi.'))
        recs = super().create(vals_list)
        recs._clickerp_snapshot_due()._clickerp_capture_snapshot()
        return recs

    def write(self, vals):
        if any(k in vals for k in SNAP_FIELDS) and not self.env.context.get('clickerp_snapshot_force'):
            if any(self.mapped('address_snapshot_json')):
                raise UserError(self.env._('Snapshot alamat bersifat tetap dan tidak dapat diubah.'))
        res = super().write(vals)
        if 'state' in vals and not self.env.context.get('clickerp_snapshot_force'):
            self._clickerp_snapshot_due()._clickerp_capture_snapshot()
        return res

    def _write(self, vals):
        # `_write` juga dipanggil saat field state terhitung (mis. stock.picking) ikut di-flush
        res = super()._write(vals)
        if 'state' in vals and not self.env.context.get('clickerp_snapshot_force'):
            self._clickerp_snapshot_due()._clickerp_capture_snapshot()
        return res


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'clickerp.address.snapshot.mixin']
    _clickerp_snapshot_states = ('sale',)

    def _clickerp_snapshot_roles(self):
        return {'invoice': (self.partner_invoice_id, 'invoice'), 'delivery': (self.partner_shipping_id, 'delivery')}


class PurchaseOrder(models.Model):
    _name = 'purchase.order'
    _inherit = ['purchase.order', 'clickerp.address.snapshot.mixin']
    _clickerp_snapshot_states = ('purchase',)

    def _clickerp_snapshot_roles(self):
        return {'partner': (self.partner_id, 'contact'), 'delivery': (self.dest_address_id, 'delivery')}


class AccountMove(models.Model):
    _name = 'account.move'
    _inherit = ['account.move', 'clickerp.address.snapshot.mixin']
    _clickerp_snapshot_states = ('posted',)

    def _clickerp_snapshot_roles(self):
        return {'invoice': (self.partner_id, 'invoice'), 'delivery': (self.partner_shipping_id, 'delivery')}


class StockPicking(models.Model):
    _name = 'stock.picking'
    _inherit = ['stock.picking', 'clickerp.address.snapshot.mixin']
    _clickerp_snapshot_states = ('confirmed', 'assigned', 'done')

    def _clickerp_snapshot_roles(self):
        return {'delivery': (self.partner_id, 'delivery')}

    # state stock.picking adalah field terhitung (tak lewat write) → kaitkan ke aksi yang mengubahnya
    def action_confirm(self):
        res = super().action_confirm()
        self._clickerp_snapshot_due()._clickerp_capture_snapshot()
        return res

    def action_assign(self):
        res = super().action_assign()
        self._clickerp_snapshot_due()._clickerp_capture_snapshot()
        return res

    def _action_done(self):
        res = super()._action_done()
        self._clickerp_snapshot_due()._clickerp_capture_snapshot()
        return res


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _action_confirm(self, merge=True, merge_into=False, create_proc=True):
        moves = super()._action_confirm(merge=merge, merge_into=merge_into, create_proc=create_proc)
        # Pindahan yang digabung ke pindahan lain sudah terhapus di sini, misalnya saat jumlah pesanan ditambah.
        (self.exists() | moves).picking_id._clickerp_snapshot_due()._clickerp_capture_snapshot()
        return moves
