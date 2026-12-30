"""Pelanggan atau toko yang kita titipi barang. Tiap penerima punya lokasi sendiri: barangnya tetap milik dan nilai kita, tetapi tidak bisa dijanjikan ke orang lain."""
import logging
from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models, tools
from odoo.exceptions import UserError
from odoo.tools import format_date

from odoo.addons.clickerp_guide.navigation import settings_error

_logger = logging.getLogger(__name__)
MONEY = 'sales_team.group_sale_salesman,account.group_account_readonly,account.group_account_invoice'      # gudang tidak melihat harga
MANAGER = 'sales_team.group_sale_manager'
TODO = 'clickerp_consignment.activity_count'


class StockLocation(models.Model):
    _inherit = 'stock.location'

    consign_root = fields.Boolean(readonly=True, copy=False)       # induk lokasi titipan di tiap perusahaan


class ConsignPoint(models.Model):
    _name = 'clickerp.consign.point'
    _description = 'Penerima Titipan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'partner_id'
    _order = 'next_count, id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, index=True)
    partner_id = fields.Many2one('res.partner', 'Penerima', required=True, tracking=True, index=True, ondelete='restrict')
    user_id = fields.Many2one('res.users', 'Sales', required=True, default=lambda s: s.env.user, tracking=True, index=True, domain="[('share', '=', False)]")
    active = fields.Boolean(default=True, tracking=True)
    warehouse_id = fields.Many2one('stock.warehouse', 'Diambil dari Gudang', required=True, tracking=True, default=lambda s: s.env['stock.warehouse'].search([('company_id', '=', s.env.company.id)], limit=1), domain="[('company_id', '=', company_id)]", ondelete='restrict')
    location_id = fields.Many2one('stock.location', 'Lokasi Titipan', readonly=True, copy=False, ondelete='restrict', index='btree_not_null')
    pricelist_id = fields.Many2one('product.pricelist', 'Daftar Harga', tracking=True, groups=MONEY, domain="[('company_id', 'in', (False, company_id))]", help='Kosong berarti mengikuti pelanggannya.')
    commission = fields.Float('Komisi Penerima (%)', digits='Discount', tracking=True, groups=MONEY, help='Dipotong dari harga jualnya sebagai diskon di pesanan.')
    count_days = fields.Integer('Hitung Stok Tiap (hari)', default=lambda s: s.env.company.consign_out_days, required=True, tracking=True, help='0 berarti tidak diingatkan.')
    count_from = fields.Date(readonly=True, copy=False)
    last_count = fields.Date('Terakhir Dihitung', readonly=True, copy=False)
    next_count = fields.Date('Hitung Lagi', compute='_compute_next_count', store=True, index='btree_not_null')
    turn = fields.Integer(readonly=True, copy=False)
    note = fields.Text('Kesepakatan')
    stock_ids = fields.One2many('clickerp.consign.stock', 'point_id', 'Barang di Titipan', readonly=True)
    stock_qty = fields.Float('Barang di Sana', compute='_compute_stock', digits='Product Unit', compute_sudo=True)
    oldest_days = fields.Integer('Paling Lama (hari)', compute='_compute_stock', compute_sudo=True)
    note_ids = fields.One2many('clickerp.consign.note', 'point_id', 'Catatan', readonly=True)
    order_count = fields.Integer(compute='_compute_order_count', compute_sudo=True)
    mine_to_change = fields.Boolean(compute='_compute_mine_to_change')

    _partner_unique = models.Constraint('unique(company_id, partner_id)', 'Penerima titipan ini sudah terdaftar.')
    _ranges = models.Constraint('CHECK(count_days BETWEEN 0 AND 365 AND commission >= 0 AND commission < 100)', 'Komisinya antara 0 dan 100, dan hitungan stoknya paling jarang setahun sekali.')

    @api.depends('count_from', 'count_days')
    def _compute_next_count(self):
        for point in self:
            point.next_count = point.count_from + timedelta(days=point.count_days) if point.count_from and point.count_days else False

    def _compute_stock(self):
        for point in self:
            point.stock_qty = sum(self.env['stock.quant'].search([('location_id', '=', point.location_id.id)]).mapped('quantity')) if point.location_id else 0
            point.oldest_days = max(self.env['clickerp.consign.stock'].search([('point_id', '=', point._origin.id)]).mapped('age_days'), default=0)

    @api.depends('note_ids.order_id')
    def _compute_order_count(self):
        for point in self:
            point.order_count = len(point.note_ids.order_id)

    @api.depends_context('uid')
    def _compute_mine_to_change(self):
        for point in self:
            point.mine_to_change = not point._origin.id or point._origin.has_access('write')

    # ------------------------------------------------------------------ lokasinya
    @api.model_create_multi
    def create(self, vals_list):
        points = super().create(vals_list)
        for point in points:
            if not point.company_id.sudo().consign_out:
                raise settings_error(self.env, self.env._('Titip jual ke pelanggan belum dinyalakan di perusahaan ini. Nyalakan di Pengaturan ▸ Inventaris ▸ Titip Jual.'),
                                     'stock', 'consign_out', self.env._('Buka Titip Jual'))
            point.sudo().location_id = point._make_location()
        return points

    def _make_location(self):
        """Di luar pohon lokasi gudang dan ditandai tidak siap jual, jadi tidak pernah terhitung Ready."""
        Location, company = self.env['stock.location'].sudo(), self.company_id
        root = Location.search([('consign_root', '=', True), ('company_id', '=', company.id)], limit=1) or \
            Location.create({'name': self.env._('Titipan ke Pelanggan'), 'usage': 'view', 'company_id': company.id, 'sale_ready': False, 'consign_root': True})
        return Location.create({'name': self.partner_id.display_name.replace('/', '-').replace('\n', ' '), 'usage': 'internal', 'location_id': root.id, 'company_id': company.id, 'sale_ready': False})

    def write(self, vals):
        if not self.env.su and {'location_id', 'company_id', 'count_from', 'last_count', 'turn'} & set(vals):
            raise UserError(self.env._('Isian itu diatur sistem.'))
        if vals.get('active') is False and (full := self.filtered(lambda p: p.stock_qty)):
            raise UserError(self.env._('Masih ada barang di %s. Tarik kembali atau catat yang laku dulu.', ', '.join(full.partner_id.mapped('display_name'))))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_unused(self):
        if self.filtered('note_ids'):
            raise UserError(self.env._('Penerima yang sudah punya catatan tidak dihapus. Arsipkan saja.'))

    # ------------------------------------------------------------------ stoknya
    def _free(self):
        """{(barang, nomor seri): jumlah yang masih bisa dicatat laku atau ditarik}. Yang sudah masuk pesanan atau transfer lain tidak ikut."""
        self.ensure_one()
        point, out = self.sudo(), defaultdict(float)
        for quant in self.env['stock.quant'].sudo().search([('location_id', '=', point.location_id.id)], order='in_date, id') if point.location_id else ():
            out[quant.product_id, quant.lot_id] += quant.quantity - quant.reserved_quantity
        for line in self.env['clickerp.consign.note.line'].sudo().search([('note_id.point_id', '=', point.id), ('note_id.kind', '=', 'sold'), ('note_id.order_id.state', 'in', ('draft', 'sent'))]):
            out[line.product_id, line.lot_id] -= line.qty        # laku, tetapi pesanannya belum dikonfirmasi
        return {key: qty for key, qty in out.items() if key[0].uom_id.compare(qty, 0) > 0}

    # ------------------------------------------------------------------ tombol
    def _new_note(self, kind):
        self.ensure_one()
        self.check_access('write')
        old = self.note_ids.filtered(lambda n: n.kind == kind and n.state == 'draft')[:1]
        if not old and kind != 'send' and not self._free():
            raise UserError(self.env._('Tidak ada barang titipan di %s.', self.partner_id.display_name))
        note = old or self.env['clickerp.consign.note'].create({'point_id': self.id, 'kind': kind})
        return {'type': 'ir.actions.act_window', 'res_model': note._name, 'res_id': note.id, 'views': [(False, 'form')]}

    def action_send(self):
        return self._new_note('send')

    def action_sold(self):
        return self._new_note('sold')

    def action_back(self):
        return self._new_note('back')

    def action_open_notes(self):
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_consignment.action_note'), 'domain': [('point_id', '=', self.id)], 'context': {'default_point_id': self.id}}

    def action_open_orders(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pesanan dari Titipan'), 'res_model': 'sale.order', 'domain': [('id', 'in', self.sudo().note_ids.order_id.ids)], 'views': [(False, 'list'), (False, 'form')]}

    # ------------------------------------------------------------------ pengingat
    def _counted(self, day):
        for point in self.sudo():
            point.write({'count_from': day, 'last_count': day})
            point.activity_unlink([TODO])

    def _person(self):
        self.ensure_one()
        if self.user_id.active and not self.user_id.share:
            return self.user_id
        return self.env.ref(MANAGER).sudo().all_user_ids.filtered(lambda u: u.active and not u.share and self.company_id in u.company_ids).sorted(lambda u: (u.has_group('base.group_system'), u.id))[:1]

    def _remind(self):
        """Satu pengingat per penerima. Selama masih terbuka, tidak dibuat lagi."""
        self.ensure_one()
        kind, today = self.env.ref(TODO), self.company_id._clickerp_local_day()
        if self.activity_ids.filtered(lambda a: a.activity_type_id == kind) or not self.stock_qty:
            return
        text = self.env._('Terakhir dihitung %s.', format_date(self.env, self.last_count)) if self.last_count else self.env._('Belum pernah dihitung sejak dikirim.')
        self.activity_schedule(TODO, today, summary=self.env._('Hitung stok titipan di %s', self.partner_id.name), user_id=self._person().id,
                               note=f'{text} {self.env._("Tanyakan sisanya, lalu klik “Catat yang Laku”. Bila tidak ada yang laku, simpan saja hitungannya.")}')

    @api.model
    def _cron_remind(self):
        for point in self.sudo().search([('next_count', '!=', False)]):
            if point.company_id.consign_out and point.next_count <= point.company_id._clickerp_local_day():
                try:
                    with self.env.cr.savepoint():
                        point.with_company(point.company_id)._remind()
                except Exception:
                    _logger.exception('Pengingat titipan %s tidak bisa dibuat', point.id)
            if self.env.context.get('ir_cron_progress_id'):
                self.env['ir.cron']._commit_progress(1)


class ConsignStock(models.Model):
    """Isi lokasi titipan sekarang, beserta sejak kapan barangnya ada di sana. Yang keluar dianggap yang lebih dulu dikirim."""
    _name = 'clickerp.consign.stock'
    _description = 'Barang di Titipan'
    _auto = False
    _order = 'since, id'
    _rec_name = 'product_id'

    point_id = fields.Many2one('clickerp.consign.point', 'Penerima', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)
    user_id = fields.Many2one('res.users', 'Sales', readonly=True)
    product_id = fields.Many2one('product.product', 'Barang', readonly=True)
    lot_id = fields.Many2one('stock.lot', 'Nomor Seri', readonly=True)
    qty = fields.Float('Jumlah', digits='Product Unit', readonly=True)
    since = fields.Date('Di Sana Sejak', readonly=True)
    age_days = fields.Integer('Umur (hari)', readonly=True, aggregator='max')
    old = fields.Boolean('Sudah Lama', readonly=True)

    _depends = {'stock.quant': ['location_id', 'product_id', 'lot_id', 'quantity'], 'stock.move.line': ['state', 'location_id', 'location_dest_id', 'product_id', 'lot_id', 'quantity_product_uom', 'date'],
                'clickerp.consign.point': ['location_id', 'company_id', 'user_id'], 'res.company': ['consign_out_old', 'tz']}

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""CREATE VIEW clickerp_consign_stock AS
            WITH held AS (
                SELECT MIN(q.id) AS id, p.id AS point_id, p.company_id, p.user_id, c.consign_out_old, COALESCE(c.tz, 'Asia/Jakarta') AS tz, q.product_id, q.lot_id, SUM(q.quantity) AS qty
                  FROM clickerp_consign_point p JOIN res_company c ON c.id = p.company_id JOIN stock_quant q ON q.location_id = p.location_id
                 GROUP BY p.id, p.company_id, p.user_id, c.consign_out_old, c.tz, q.product_id, q.lot_id HAVING SUM(q.quantity) > 0),
            arrived AS (
                SELECT p.id AS point_id, l.product_id, l.lot_id, l.date, l.quantity_product_uom AS qty,
                       SUM(l.quantity_product_uom) OVER (PARTITION BY p.id, l.product_id, l.lot_id ORDER BY l.date DESC, l.id DESC) AS total
                  FROM clickerp_consign_point p JOIN stock_move_line l ON l.location_dest_id = p.location_id AND l.location_id != p.location_id
                 WHERE l.state = 'done')
            SELECT h.id, h.point_id, h.company_id, h.user_id, h.product_id, h.lot_id, h.qty, (a.since AT TIME ZONE 'UTC' AT TIME ZONE h.tz)::date AS since,
                   GREATEST(EXTRACT(EPOCH FROM (now() at time zone 'UTC') - a.since)::int / 86400, 0) AS age_days,
                   a.since < (now() at time zone 'UTC') - h.consign_out_old * interval '1 day' AS old
              FROM held h
         LEFT JOIN LATERAL (SELECT MIN(r.date) AS since FROM arrived r
                             WHERE r.point_id = h.point_id AND r.product_id = h.product_id AND r.lot_id IS NOT DISTINCT FROM h.lot_id AND r.total - r.qty < h.qty) a ON TRUE""")
