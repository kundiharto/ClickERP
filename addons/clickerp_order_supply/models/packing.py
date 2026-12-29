"""Packing list: satu kiriman pemasok yang memuat sebagian barang dari beberapa PO.

Isinya penerimaan stok yang sudah ada, dipecah sebanyak yang dikirim, lalu dikelompokkan dalam batch bawaan. Tidak ada catatan stok kedua.
`packing_list_id` di penerimaan menyimpan keanggotaannya, karena inti melepas `batch_id` bila satu penerimaan divalidasi sendirian."""
from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.clickerp_brand.models.timezone import DEFAULT_TZ

from .move import plain

BUYER, STOCK = 'purchase.group_purchase_user', 'stock.group_stock_user'
READERS = f'{BUYER},{STOCK},clickerp_roles.group_business_view'
HEADER = {'list_ref', 'waybill_ref', 'etd', 'eta', 'description', 'forwarder_id', 'transit_step'}
ON_THE_WAY = ('shipped', 'port', 'customs', 'released')
TALK = ('message_', 'activity_', 'website_message_')
TRANSIT = [('port', 'Tiba di Pelabuhan'), ('customs', 'Proses Bea Cukai'), ('released', 'Menuju Gudang')]
STAGES = [('preparing', 'Disiapkan'), ('shipped', 'Berangkat'), *TRANSIT, ('arrived', 'Tiba'), ('cancel', 'Batal')]


class StockPickingBatch(models.Model):
    _inherit = 'stock.picking.batch'

    packing_list = fields.Boolean('Packing List', readonly=True, copy=False, index=True)
    list_ref = fields.Char('Nomor Packing List', tracking=True, copy=False)
    waybill_ref = fields.Char('Nomor Resi, AWB, atau BL', tracking=True, copy=False)
    forwarder_id = fields.Many2one('clickerp.expedition', 'Forwarder atau Ekspedisi', tracking=True, copy=False, ondelete='restrict')
    transit_step = fields.Selection(TRANSIT, 'Posisi Terakhir', tracking=True, copy=False, help='Untuk kiriman impor. Dikosongkan berarti masih di perjalanan. Setiap perubahan tercatat beserta tanggalnya.')
    etd = fields.Date('Berangkat', tracking=True, copy=False)
    eta = fields.Date('Perkiraan Tiba', tracking=True, copy=False, help='Dipakai untuk semua barang di packing list ini, dan langsung terlihat di pesanan pelanggan yang menunggunya.')
    list_picking_ids = fields.One2many('stock.picking', 'packing_list_id', 'Penerimaan', readonly=True, groups=READERS)
    list_move_ids = fields.One2many('stock.move', compute='_compute_list_content', string='Isi', groups=READERS)
    list_purchase_ids = fields.Many2many('purchase.order', compute='_compute_list_content', string='PO', groups=READERS)
    list_vendor_ids = fields.Many2many('res.partner', compute='_compute_list_vendors', compute_sudo=True, string='Pemasok', groups=READERS)
    list_stage = fields.Selection(STAGES, 'Status Kiriman', compute='_compute_list_stage', compute_sudo=True)
    list_late = fields.Boolean(compute='_compute_list_stage', compute_sudo=True)
    list_can_plan = fields.Boolean(compute='_compute_list_can_plan')

    @api.depends('list_picking_ids.move_ids.state')
    def _compute_list_content(self):
        for batch in self:
            moves = batch.list_picking_ids.move_ids.filtered(lambda m: m.state != 'cancel')
            batch.list_move_ids = moves
            batch.list_purchase_ids = moves.purchase_line_id.order_id

    @api.depends('list_picking_ids.move_ids.state')
    def _compute_list_vendors(self):
        for batch in self:
            batch.list_vendor_ids = batch.list_picking_ids.move_ids.filtered(lambda m: m.state != 'cancel').purchase_line_id.order_id.partner_id

    @api.depends('list_picking_ids.state')
    def _compute_state(self):
        """Packing list selesai menurut seluruh penerimaannya. Bawaannya hanya melihat yang masih tertaut ke batch."""
        lists = self.filtered('packing_list')
        super(StockPickingBatch, self - lists)._compute_state()
        for packing in lists.filtered(lambda b: b.state not in ('done', 'cancel')).sudo():
            states = set(packing.list_picking_ids.mapped('state'))
            if states and states <= {'done', 'cancel'}:
                packing.state = 'done' if 'done' in states else 'cancel'

    @api.depends('state', 'etd', 'eta', 'transit_step', 'list_picking_ids.state')
    def _compute_list_stage(self):
        for batch in self:
            today = batch.company_id._clickerp_local_day()
            states = set(batch.list_picking_ids.mapped('state')) - {'cancel'}
            if states == {'done'}:
                stage = 'arrived'
            elif batch.state == 'cancel':
                stage = 'cancel'
            else:
                stage = batch.transit_step or ('shipped' if 'done' in states or batch.etd and batch.etd <= today else 'preparing')
            batch.list_stage = stage
            batch.list_late = bool(stage not in ('arrived', 'cancel') and batch.eta and batch.eta < today)

    @api.depends_context('uid')
    def _compute_list_can_plan(self):
        self.list_can_plan = self.env.user.has_group(BUYER)

    @api.depends('packing_list', 'list_ref')
    @api.depends_context('uid')
    def _compute_display_name(self):
        """Nama ini ikut terbaca lewat kolom batch di penerimaan, jadi nomor pemasoknya hanya untuk yang berhak."""
        super()._compute_display_name()
        if not any(self.env.user.has_group(group) for group in READERS.split(',')):
            return
        for batch in self.filtered(lambda b: b.packing_list and b.list_ref):
            batch.display_name = f'{batch.list_ref} · {batch.name}'

    @api.constrains('etd', 'eta')
    def _check_list_dates(self):
        for batch in self:
            if batch.etd and batch.eta and batch.eta < batch.etd:
                raise ValidationError(self.env._('Perkiraan tiba tidak boleh sebelum tanggal berangkat.'))

    # ------------------------------------------------------------------ hak
    def _check_buyer(self):
        if not self.env.su and not self.env.user.has_group(BUYER):
            raise AccessError(self.env._('Packing list disusun oleh Pembelian. Gudang menerima barangnya.'))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(vals.get('packing_list') for vals in vals_list):
            raise AccessError(self.env._('Packing list dibuat dari PO, lewat tombol “Buat Packing List”.'))
        return super().create(vals_list)

    def write(self, vals):
        lists = self.sudo().filtered('packing_list')
        if not self.env.su and ('packing_list' in vals or lists):
            if 'packing_list' in vals or lists and {'picking_ids', 'picking_type_id', 'state'} & set(vals):
                raise AccessError(self.env._('Isi packing list diubah lewat “Ubah Isi”.'))
            if HEADER & set(vals):
                self._check_buyer()
            other = [name for name in vals if name not in HEADER and not name.startswith(TALK)]
            if other and not self.env.user.has_group(STOCK):
                raise AccessError(self.env._('Pembelian mengubah nomor dan tanggalnya; barangnya diterima oleh Gudang.'))
        out = super().write(vals)
        if lists and {'etd', 'eta', 'transit_step'} & set(vals):
            lists._packing_dates()
            lists._packing_sync()
        return out

    @api.ondelete(at_uninstall=False)
    def _unlink_except_packing(self):
        if any(self.sudo().mapped('packing_list')):
            raise UserError(self.env._('Packing list tidak dihapus. Klik “Batalkan” supaya barangnya kembali menunggu di PO-nya.'))

    def action_merge(self):
        if any(self.sudo().mapped('packing_list')):
            raise UserError(self.env._('Packing list tidak bisa digabung. Pindahkan barangnya lewat “Ubah Isi”.'))
        return super().action_merge()

    def action_cancel(self):
        lists = self.filtered(lambda b: b.sudo().packing_list)
        if lists:
            self._check_buyer()
            self.check_access('write')
            for packing in lists.sudo():
                packing._packing_check_cancel()
                packing._packing_take_back(packing._packing_open_moves())
            super(StockPickingBatch, lists.sudo()).action_cancel()
        return super(StockPickingBatch, self - lists).action_cancel() if self - lists else True

    def _packing_check_cancel(self):
        self.ensure_one()
        if self.state in ('done', 'cancel'):
            raise UserError(self.env._('Packing list ini sudah selesai.'))
        if any(picking.state == 'done' for picking in self.sudo().list_picking_ids):
            raise UserError(self.env._('Sebagian barangnya sudah diterima. Keluarkan yang belum datang lewat “Ubah Isi”.'))

    def action_done(self):
        """Barang masuk ke stok hanya oleh Gudang, walau Pembelian boleh mengubah packing list-nya."""
        if not self.env.su and any(self.sudo().mapped('packing_list')) and not self.env.user.has_group(STOCK):
            raise AccessError(self.env._('Barangnya diterima oleh Gudang.'))
        for packing in self.sudo().filtered('packing_list'):        # yang terlepas dari batch tetap bagian dari kiriman ini
            packing.list_picking_ids.filtered(lambda p: p.state not in ('done', 'cancel') and p.batch_id != packing).batch_id = packing
        return super().action_done()

    # ------------------------------------------------------------------ tombol
    def action_packing_edit(self):
        self.ensure_one()
        self._check_buyer()
        if self.state != 'in_progress':
            raise UserError(self.env._('Packing list ini sudah selesai.'))
        return self.env['clickerp.packing.build']._open(self.sudo()._packing_open_moves().purchase_line_id.order_id, self)

    def action_packing_cancel(self):
        self.ensure_one()
        self.action_cancel()

    def action_packing_landed_cost(self):
        """Satu dokumen biaya impor untuk semua penerimaan di packing list ini."""
        self.ensure_one()
        self.check_access('read')
        if not any(self.env.user.has_group(group) for group in (BUYER, 'account.group_account_user', 'stock.group_stock_manager')):
            raise AccessError(self.env._('Biaya impor diisi oleh Pembelian atau Keuangan.'))
        receipts = self.sudo().list_picking_ids.filtered(lambda p: p.state == 'done').sudo(False)
        if not receipts:
            raise UserError(self.env._('Biaya impor diisi setelah barangnya diterima Gudang.'))
        receipts.invalidate_recordset(['landed_cost_ids'])
        return (receipts.filtered(lambda p: not p.landed_cost_ids) or receipts).action_landed_cost()

    # ------------------------------------------------------------------ isi
    @api.model
    def _packing_moves_of(self, purchases):
        """Barang PO yang belum datang, tanpa retur. Termasuk komponen bila barangnya paket."""
        return purchases.sudo().order_line.move_ids.filtered(
            lambda m: m.state not in ('draft', 'done', 'cancel') and m.picking_id and m.picking_id.picking_type_code == 'incoming' and m.location_dest_id.usage != 'supplier')

    def _packing_open_moves(self):
        return self.sudo().list_picking_ids.move_ids.filtered(lambda m: m.state not in ('draft', 'done', 'cancel'))

    def _packing_set(self, targets):
        """`targets`: {(baris PO, produk): jumlah dalam satuan produk}. Yang tidak disebut tidak berubah."""
        self.ensure_one()
        packing, into, back = self.sudo(), {}, {}
        lines = self.env['purchase.order.line'].sudo().union(line for line, _product in targets)
        everything = self._packing_moves_of(lines.order_id)
        self.env['clickerp.supply.link']._lock(everything)
        everything.invalidate_recordset(['product_uom_qty', 'state', 'picking_id'])
        for (line, product), wanted in targets.items():
            moves = everything.filtered(lambda m: m.purchase_line_id == line and m.product_id == product and m.state not in ('done', 'cancel'))
            inside = moves.filtered(lambda m: m.picking_id.packing_list_id == packing)
            change = wanted - sum(inside.mapped('product_qty'))
            if product.uom_id.is_zero(change):
                continue
            source = moves.filtered(lambda m: not m.picking_id.packing_list_id) if change > 0 else inside
            if product.uom_id.compare(sum(source.mapped('product_qty')), abs(change)) < 0:
                raise UserError(self.env._('%(product)s di %(order)s tinggal %(left)s. Jumlahnya mungkin baru saja dipakai packing list lain; buka lagi layarnya.',
                                           product=product.display_name, order=line.order_id.name, left=plain(self.env, sum(source.mapped('product_qty')))))
            (into if change > 0 else back).update(self._packing_plan(source, abs(change)))
        self._packing_carry(back, self.browse())
        self._packing_carry(into, packing)
        packing._packing_dates()

    @api.model
    def _packing_plan(self, moves, qty):
        """Ambil sebanyak `qty`, dari jadwal terdekat: {gerakan: jumlah}."""
        plan = {}
        for move in moves.sorted(lambda m: (m.date, m.id)):
            part = min(qty, move.product_qty)
            if move.product_id.uom_id.compare(part, 0) > 0:
                plan[move] = part
                qty -= part
        return plan

    @api.model
    def _packing_carry(self, plan, packing):
        """Pindahkan barangnya ke packing list, atau kembali ke penerimaan biasa PO-nya bila `packing` kosong."""
        moves = self.env['stock.move'].sudo().union(plan)
        self._packing_refuse(moves.filtered('picked'))
        if not packing:     # sebelum digabung: penggabungan mengambil tanggal terawal, dan itu menimpa janji pemasok di PO
            for move in moves.filtered(lambda m: m.purchase_line_id.date_planned and m.date != m.purchase_line_id.date_planned):
                move.date = move.purchase_line_id.date_planned
        for (picking, order), group in moves.grouped(lambda m: (m.picking_id, m.purchase_line_id.order_id)).items():
            open_ = picking.move_ids.filtered(lambda m: m.state not in ('done', 'cancel'))
            whole = open_ == group and all(m.product_id.uom_id.compare(plan[m], m.product_qty) == 0 for m in group)
            target = self._packing_home(order, picking, packing)
            if whole and not target:
                self._packing_mark(picking, packing)
                continue
            if not target:
                target = picking.create(picking.copy_data({'move_ids': [], 'move_line_ids': []})[0])
            for move in group:
                self._packing_move(move, plan[move], target)
            target.move_ids._merge_moves()
            self._packing_checks(picking, target)
            self._packing_mark(target, packing)
            if not picking.move_ids:
                self._packing_drop(picking, target)

    @api.model
    def _packing_refuse(self, started):
        if started:
            raise UserError(self.env._('Gudang sudah mulai menerima %s. Selesaikan penerimaannya dulu.', ', '.join(started.picking_id.mapped('name'))))

    @api.model
    def _packing_drop(self, picking, target):
        """Penerimaan yang isinya sudah pindah. Yang punya foto atau percakapan dibatalkan saja, supaya catatannya tidak hilang."""
        picking.write({'packing_list_id': False, **({'batch_id': False} if picking.batch_id.packing_list else {})})
        talk = picking.message_ids.filtered(lambda m: m.message_type in ('comment', 'email') or m.attachment_ids)
        if not talk and not self.env['ir.attachment'].search_count([('res_model', '=', picking._name), ('res_id', '=', picking.id)], limit=1):
            picking.unlink()
            return
        picking.message_post(body=self.env._('Barangnya pindah ke %s.', target.name))
        picking.action_cancel()

    @api.model
    def _packing_home(self, order, picking, packing):
        """Penerimaan PO yang sama di tempat tujuannya, supaya satu PO tidak terpecah lebih dari yang perlu."""
        mates = order.order_line.move_ids.picking_id - picking
        return mates.filtered(lambda p: p.state not in ('done', 'cancel') and p.packing_list_id == packing and p.picking_type_id == picking.picking_type_id
                              and p.location_dest_id == picking.location_dest_id and not p.return_id and not any(p.move_ids.mapped('picked')))[:1]

    @api.model
    def _packing_move(self, move, qty, target):
        if move.product_id.uom_id.compare(qty, move.product_qty) == 0:
            move.move_line_ids.picking_id = target
            move.picking_id = target
            return
        # nomor atau jumlah yang sudah diketik Gudang terhapus bila barisnya dipecah
        typed = any(line.lot_id or line.lot_name or 'serial_checked' in line._fields and line.serial_checked for line in move.move_line_ids)
        if typed or move.quantity and move.uom_id.compare(move.quantity, move.product_uom_qty) < 0:
            self._packing_refuse(move)
        move._do_unreserve()
        piece = self.env['stock.move'].sudo().create([{**vals, 'picking_id': target.id} for vals in move._split(qty)])
        piece._action_confirm(merge=False)
        (move | piece)._action_assign()

    @api.model
    def _packing_mark(self, picking, packing):
        packing.invalidate_recordset(['allowed_picking_ids'])
        batch = {'batch_id': packing.id} if packing or picking.batch_id.packing_list else {}        # batch biasa milik Gudang dibiarkan
        picking.write({'packing_list_id': packing.id, **batch})

    @api.model
    def _packing_checks(self, picking, target):
        """Pemeriksaan mutu, dikerjakan atau belum, ikut ke penerimaan tempat barangnya berada."""
        moved = picking.quality_check_ids.filtered(lambda c: c.product_id not in picking.move_ids.product_id) if picking.move_ids else picking.quality_check_ids
        moved.picking_id = target
        if picking.quality_check_ids or moved:
            target._create_quality_checks()

    def _packing_take_back(self, moves):
        """Kembalikan barangnya ke PO, dengan jadwal PO-nya."""
        orders = moves.move_dest_ids.sale_line_id.order_id
        self._packing_carry({move: move.product_qty for move in moves}, self.browse())
        self._packing_sync(orders)

    def _packing_settle(self):
        """Setelah Gudang memvalidasi: PO yang tidak ikut datang kembali menunggu, tidak terkunci di packing list yang selesai."""
        for packing in self.sudo():
            left = packing.list_picking_ids.filtered(lambda p: p.state not in ('done', 'cancel') and p.batch_id != packing)
            if left:
                left.move_ids.picked = False
                packing.message_post(body=self.env._('Tidak ikut datang, kembali menunggu di PO: %s.', ', '.join(left.move_ids.purchase_line_id.order_id.mapped('name'))))
                packing._packing_take_back(left.move_ids.filtered(lambda m: m.state not in ('done', 'cancel')))

    # ------------------------------------------------------------------ tanggal dan kabar
    def _packing_dates(self):
        """Barang di packing list memakai perkiraan tibanya; tanpa itu, jadwal PO-nya."""
        for packing in self:
            noon = packing.eta and datetime.combine(packing.eta, time(12), ZoneInfo(packing.company_id.tz or DEFAULT_TZ)).astimezone(UTC).replace(tzinfo=None)
            for move in packing._packing_open_moves():
                date = noon or move.purchase_line_id.date_planned
                if date and move.date != date:
                    move.date = date

    def _packing_sync(self, orders=None):
        """Pesanan yang menunggu barang ini langsung dihitung ulang; yang lain menyusul lewat penjadwal."""
        if self.env.context.get('packing_later'):      # satu PO dengan banyak baris: dihitung sekali di akhir
            return
        orders = self.sudo().list_picking_ids.move_ids.move_dest_ids.sale_line_id.order_id if orders is None else orders
        self.env.flush_all()
        orders.order_line.move_ids.invalidate_recordset(['forecast_expected_date', 'forecast_availability'])
        orders._sync_ready_date()
        self.env['sale.order']._wake_ready_date()

    def _packing_tell(self, before):
        """Catat perubahan isinya di riwayat, supaya selisih dengan surat pemasok bisa ditelusuri."""
        self.ensure_one()
        now, rows = self._packing_amounts(), []
        for key in {**before, **now}:
            old, new = before.get(key, 0), now.get(key, 0)
            if key[1].uom_id.compare(old, new):
                rows.append(f'{key[0].order_id.name}, {key[1].display_name}: {plain(self.env, old)} → {plain(self.env, new)}')
        if rows:
            self.message_post(body=Markup('<br/>').join(escape(row) for row in rows))

    def _packing_amounts(self):
        """{(baris PO, produk): jumlah yang belum diterima}, dalam satuan produk."""
        out = {}
        for move in self._packing_open_moves():
            key = (move.purchase_line_id, move.product_id)
            out[key] = out.get(key, 0) + move.product_qty
        return out

    def _packing_close_if_empty(self):
        """Setelah PO-nya dikurangi, packing list yang tidak lagi berisi apa pun ikut batal."""
        for packing in self.sudo():
            if packing.state == 'in_progress' and all(p.state == 'cancel' for p in packing.list_picking_ids):
                packing.state = 'cancel'


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    packing_list_id = fields.Many2one('stock.picking.batch', 'Packing List', readonly=True, copy=False, index='btree_not_null', ondelete='set null', groups=READERS)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(vals.get('packing_list_id') for vals in vals_list):
            raise AccessError(self.env._('Isi packing list diubah lewat “Ubah Isi”.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and ('packing_list_id' in vals or vals.get('batch_id') and self._packing_blocks(vals['batch_id'])):
            raise AccessError(self.env._('Isi packing list diubah lewat “Ubah Isi”.'))
        return super().write(vals)

    def _packing_blocks(self, batch_id):
        """Barang tidak masuk ke packing list, atau pindah dari sana ke batch lain, tanpa lewat isinya."""
        target = self.env['stock.picking.batch'].sudo().browse(batch_id)
        return target.packing_list or any(picking.packing_list_id and picking.packing_list_id != target and picking.state not in ('done', 'cancel') for picking in self.sudo())

    def button_validate(self):
        lists = (self | self.browse(self.env.context.get('pickings_to_detach'))).sudo().packing_list_id
        out = super().button_validate()
        if out is True:
            lists._packing_settle()
            if lists:
                lists._packing_sync()
        return out


class StockMove(models.Model):
    _inherit = 'stock.move'

    packing_purchase_id = fields.Many2one(related='purchase_line_id.order_id', string='PO', groups=READERS)

    def _set_date_planned(self, date_planned):
        """Satu PO bisa tiba dalam beberapa kiriman, jadi tanggal kirimannya tidak menimpa janji pemasok di PO."""
        return super(StockMove, self.filtered(lambda m: not m.sudo().picking_id.packing_list_id))._set_date_planned(date_planned)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def write(self, vals):
        if 'order_line' not in vals or self.env.context.get('packing_later'):
            return super().write(vals)
        Batch = self.env['stock.picking.batch']
        lists = Batch._packing_moves_of(self).picking_id.packing_list_id
        orders = self.sudo().order_line.move_ids.move_dest_ids.sale_line_id.order_id if lists else None
        out = super(PurchaseOrder, self.with_context(packing_later=True) if lists else self).write(vals)
        if lists:
            Batch._packing_sync(orders.exists())
        return out

    packing_count = fields.Integer(compute='_compute_packing_count', groups=READERS)
    packing_open = fields.Boolean(compute='_compute_packing_count', groups=READERS)

    @api.depends('order_line.move_ids.state', 'order_line.move_ids.picking_id.packing_list_id')
    def _compute_packing_count(self):
        for order in self:
            order.packing_count = len(order.sudo().order_line.move_ids.picking_id.packing_list_id)
            order.packing_open = order.state == 'purchase' and any(not m.picking_id.packing_list_id for m in self.env['stock.picking.batch']._packing_moves_of(order))

    def action_packing_build(self):
        """Dari satu PO, atau beberapa yang dicentang di daftarnya."""
        return self.env['clickerp.packing.build']._open(self)

    def action_view_packing(self):
        self.ensure_one()
        self.check_access('read')
        lists = self.sudo().order_line.move_ids.picking_id.packing_list_id
        action = {**self.env['ir.actions.actions']._for_xml_id('clickerp_order_supply.action_packing_list'), 'domain': [('id', 'in', lists.ids)], 'context': {}}
        return {**action, 'res_id': lists.id, 'views': [(self.env.ref('clickerp_order_supply.view_packing_list_form').id, 'form')]} if len(lists) == 1 else action


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    @api.model_create_multi
    def create(self, vals_list):
        """Barang yang ditambahkan ke PO berjalan tidak ikut masuk ke kiriman yang sudah disusun."""
        lines = super().create(vals_list)
        packed = lines.sudo().move_ids.filtered(lambda m: m.picking_id.packing_list_id and m.state not in ('done', 'cancel'))
        if packed:
            self.env['stock.picking.batch']._packing_take_back(packed)
        return lines

    def write(self, vals):
        if 'product_qty' not in vals:
            return super().write(vals)
        # jumlah PO berubah: barangnya dikembalikan dulu ke PO, disesuaikan, lalu dimasukkan lagi sebanyak yang masih ada
        Batch, held = self.env['stock.picking.batch'].sudo(), {}
        packed_of = lambda line: Batch._packing_moves_of(line.order_id).filtered(lambda m: m.purchase_line_id == line and m.picking_id.packing_list_id and not any(m.picking_id.move_ids.mapped('picked')))
        changed = self.sudo().filtered(lambda l: l.order_id.state == 'purchase' and l.uom_id.compare(l.product_qty, vals['product_qty']) != 0)
        Batch, orders = Batch.with_context(packing_later=True), changed.move_ids.move_dest_ids.sale_line_id.order_id
        for line in changed:
            packed = packed_of(line)
            if packed:
                held[line] = [(packing, product, sum(moves.mapped('product_qty'))) for (packing, product), moves in packed.grouped(lambda m: (m.picking_id.packing_list_id, m.product_id)).items()]
                Batch._packing_take_back(packed)
        out = super().write(vals)
        slipped = self.env['stock.move'].sudo().union(packed_of(line) for line in changed)
        if slipped:     # tambahannya masuk ke penerimaan terbuka mana pun, juga yang sudah disusun untuk barang lain
            Batch._packing_take_back(slipped)
        for line, parts in held.items():
            for packing, product, qty in sorted(parts, key=lambda part: (part[0].list_stage not in ON_THE_WAY, part[0].eta or fields.Date.to_date('9999-12-31'), part[0].id)):
                free = sum(Batch._packing_moves_of(line.order_id).filtered(lambda m: m.purchase_line_id == line and m.product_id == product and not m.picking_id.packing_list_id).mapped('product_qty'))
                if product.uom_id.compare(min(qty, free), 0) > 0:
                    packing._packing_set({(line, product): min(qty, free)})
                    if packing.state != 'in_progress':      # sempat terbaca selesai selama barangnya dikeluarkan
                        packing.state = 'in_progress'
                packing._packing_close_if_empty()
        if held or slipped:
            self.env['stock.picking.batch']._packing_sync(orders.exists())
        return out

    def _update_move_dates(self, date_planned=False, date_promised=False):
        """Barang di packing list memakai perkiraan tiba kirimannya, bukan tanggal PO yang baru."""
        kept = {move: move.date for move in self.sudo().move_ids if move.state not in ('done', 'cancel') and move.picking_id.packing_list_id.eta}
        out = super()._update_move_dates(date_planned, date_promised)
        for move, date in kept.items():
            if move.date != date:
                move.date = date
        return out
