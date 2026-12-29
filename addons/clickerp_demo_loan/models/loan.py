"""Pinjaman unit demo. Barangnya berpindah lewat transfer stok biasa; di sini hanya siapa, sampai kapan, dan kelanjutannya."""
from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import format_date

STATES = [('draft', 'Draf'), ('ready', 'Disiapkan Gudang'), ('out', 'Sedang Dipinjam'), ('done', 'Selesai'), ('cancel', 'Batal')]
MANAGER = 'sales_team.group_sale_manager'
TODO = 'clickerp_demo_loan.activity_loan'


class DemoLoan(models.Model):
    _name = 'clickerp.demo.loan'
    _description = 'Pinjaman Demo'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_back, id desc'

    name = fields.Char('Nomor', default='/', readonly=True, copy=False)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company)
    partner_id = fields.Many2one('res.partner', 'Pelanggan', required=True, tracking=True, index=True)
    user_id = fields.Many2one('res.users', 'Sales', required=True, default=lambda s: s.env.user, tracking=True, index=True, domain="[('share', '=', False)]")
    date_out = fields.Date('Mulai', required=True, default=lambda s: s.env.company._clickerp_local_day(), tracking=True)
    date_back = fields.Date('Kembali', required=True, default=lambda s: s.env.company._clickerp_local_day() + timedelta(days=s.env['clickerp.demo.rule']._for(s.env.company).days), tracking=True)
    note = fields.Text('Keperluan', help='Tercetak di tanda terimanya.')
    line_ids = fields.One2many('clickerp.demo.loan.line', 'loan_id', 'Unit', copy=True)
    state = fields.Selection(STATES, 'Status', default='draft', required=True, readonly=True, copy=False, tracking=True, index=True)
    picking_ids = fields.One2many('stock.picking', 'demo_loan_id', 'Transfer', readonly=True)
    picking_count = fields.Integer(compute='_compute_picking_count', compute_sudo=True)
    order_id = fields.Many2one('sale.order', 'Penawaran', readonly=True, copy=False, ondelete='set null')
    late_days = fields.Integer('Lewat (hari)', compute='_compute_late_days')
    mine_to_change = fields.Boolean(compute='_compute_mine_to_change')
    sold = fields.Boolean(compute='_compute_returning', compute_sudo=True)
    returning = fields.Boolean('Menunggu Diterima Gudang', compute='_compute_returning', compute_sudo=True)

    _dates = models.Constraint('CHECK(date_back >= date_out)', 'Tanggal kembali tidak boleh sebelum tanggal mulai.')

    @api.depends('name', 'partner_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.name} · {rec.partner_id.sudo().name}' if rec.partner_id else rec.name

    @api.depends('picking_ids')
    def _compute_picking_count(self):
        for rec in self:
            rec.picking_count = len(rec.picking_ids)

    @api.depends('state', 'date_back')
    def _compute_late_days(self):
        for rec in self:
            rec.late_days = max((rec.company_id._clickerp_local_day() - rec.date_back).days, 0) if rec.state == 'out' and rec.date_back else 0

    @api.depends_context('uid')
    def _compute_mine_to_change(self):
        for rec in self:
            rec.mine_to_change = not rec._origin.id or rec._origin.has_access('write')

    @api.depends('picking_ids.state', 'order_id.state')
    def _compute_returning(self):
        for rec in self:
            rec.sold = rec.order_id.state == 'sale'
            rec.returning = bool(rec.picking_ids.filtered(lambda p: p.location_id == rec._place() and p.location_dest_id.usage == 'internal' and p.state not in ('done', 'cancel')))

    def _place(self):
        return self.env['clickerp.demo.rule']._for(self.company_id or self.env.company).location_id

    # ------------------------------------------------------------------ batas lama pinjam
    def _check_length(self):
        """Dipanggil dari create dan write: aturan @constrains berjalan sebagai sistem, jadi tidak tahu siapa yang menyimpan."""
        for rec in self:
            limit = self.env['clickerp.demo.rule']._for(rec.company_id).max_days
            if limit and (rec.date_back - rec.date_out).days > limit and not self.env.su and not self.env.user.has_group(MANAGER):
                raise ValidationError(self.env._('Pinjaman lebih dari %s hari hanya bisa ditetapkan Manajer Penjualan.', limit))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            company = self.env['res.company'].browse(vals.get('company_id')) or self.env.company
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].sudo().with_company(company).next_by_code('clickerp.demo.loan') or '/'
            if not self.env.su:
                vals.pop('state', None)
        loans = super().create(vals_list)
        loans._check_length()
        return loans

    def write(self, vals):
        if not self.env.su:
            if {'state', 'order_id', 'name', 'company_id'} & set(vals):
                raise AccessError(self.env._('Statusnya berubah lewat tombol dan transfer Gudang.'))
            if {'partner_id', 'line_ids', 'date_out'} & set(vals) and self.filtered(lambda r: r.state != 'draft'):
                raise UserError(self.env._('Unit dan peminjamnya tidak bisa diganti setelah disiapkan. Batalkan, lalu buat pinjaman baru.'))
        res = super().write(vals)
        if {'date_back', 'date_out'} & set(vals):
            self._check_length()
        if 'date_back' in vals:
            self.sudo().activity_unlink([TODO])
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_draft(self):
        if self.filtered(lambda r: r.state != 'draft'):
            raise UserError(self.env._('Yang sudah disiapkan tidak dihapus. Klik “Batalkan”.'))

    # ------------------------------------------------------------------ berangkat
    def _locked(self, *states):
        self.ensure_one()
        self.check_access('write')
        self.sudo().lock_for_update()
        self.invalidate_recordset(['state'])
        if self.state not in states:
            raise UserError(self.env._('Pinjaman ini berstatus %s. Muat ulang halamannya.', dict(self._fields['state']._description_selection(self.env))[self.state]))
        return self.sudo()

    def action_prepare(self):
        """Transfernya disiapkan; unit baru dianggap keluar setelah Gudang memvalidasinya."""
        loan = self._locked('draft')
        if not loan.line_ids:
            raise UserError(self.env._('Isi unit yang dipinjam.'))
        rule = self.env['clickerp.demo.rule']._for(loan.company_id)
        warehouse = self.env['stock.warehouse'].sudo().search([('company_id', '=', loan.company_id.id)], limit=1)
        source = rule.source_id or warehouse.lot_stock_id
        for line in loan.line_ids:
            free = self.env['stock.quant'].sudo()._get_available_quantity(line.product_id, source, lot_id=line.lot_id or None)
            if line.product_id.uom_id.compare(free, line.qty) < 0:
                raise UserError(self.env._('%(p)s di %(l)s tinggal %(q)g yang bebas.', p=line.product_id.display_name + (f' {line.lot_id.name}' if line.lot_id else ''), l=source.display_name, q=max(free, 0)))
        picking = self.env['stock.picking'].sudo().create({
            'picking_type_id': warehouse.int_type_id.id, 'partner_id': loan.partner_id.id, 'location_id': source.id, 'location_dest_id': rule.location_id.id, 'origin': loan.name, 'demo_loan_id': loan.id,
            'scheduled_date': fields.Datetime.to_datetime(loan.date_out), 'company_id': loan.company_id.id,
            'move_ids': [Command.create({'product_id': line.product_id.id, 'product_uom_qty': line.qty, 'uom_id': line.product_id.uom_id.id, 'location_id': source.id, 'location_dest_id': rule.location_id.id,
                                         'company_id': loan.company_id.id, 'demo_line_id': line.id}) for line in loan.line_ids]})
        picking.action_confirm()
        for move in picking.move_ids:
            loan._reserve(move, source, {move.demo_line_id.lot_id: move.product_qty})
        loan.state = 'ready'
        self.message_post(body=self.env._('Transfer %s disiapkan. Unitnya tercatat dipinjam setelah Gudang memvalidasinya.', picking.name))
        return True

    def action_cancel(self):
        loan = self._locked('draft', 'ready')
        loan.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')).with_context(demo_cancel=True).action_cancel()
        loan.state = 'cancel'

    # ------------------------------------------------------------------ kembali atau dibeli
    def _outside(self):
        """{baris: jumlah yang masih di pelanggan}, dihitung dari transfernya sendiri."""
        place, out = self._place(), {}
        for line in self.sudo().line_ids:
            moves = self.env['stock.move'].sudo().search([('demo_line_id', '=', line.id), ('state', '=', 'done')])
            out[line] = sum(m.product_qty * (1 if m.location_dest_id == place else -1) for m in moves if place in (m.location_id, m.location_dest_id))
        return out

    def _outside_lots(self, line):
        """{nomor seri: jumlahnya yang masih di pelanggan ini}. Pinjaman lain di lokasi yang sama tidak ikut terhitung."""
        place, out = self._place(), {}
        for row in self.env['stock.move.line'].sudo().search([('move_id.demo_line_id', '=', line.id), ('state', '=', 'done')]):
            if place in (row.location_id, row.location_dest_id) and row.location_id != row.location_dest_id:
                out[row.lot_id] = out.get(row.lot_id, 0) + row.quantity_product_uom * (1 if row.location_dest_id == place else -1)
        return {lot: qty for lot, qty in out.items() if line.product_id.uom_id.compare(qty, 0) > 0}

    def _reserve(self, move, place, lots):
        """Sisihkan unit yang memang dimaksud, bukan yang paling lama di lokasi itu."""
        named, left = {lot: qty for lot, qty in lots.items() if lot}, move.product_qty
        if not named:
            move._action_assign()
            return
        move._do_unreserve()
        for lot, qty in named.items():
            take = min(qty, left)
            if take > 0:
                move._update_reserved_quantity(take, place, lot_id=lot, strict=False)
                left -= take
        move._recompute_state()

    def action_return(self):
        """Transfer balik untuk semua yang masih di pelanggan. Gudang memeriksa dan memvalidasinya."""
        loan = self._locked('out')
        if loan.returning:
            raise UserError(self.env._('Transfer baliknya sudah disiapkan dan menunggu Gudang.'))
        if loan.order_id.state == 'sale':
            raise UserError(self.env._('Unitnya sudah dipesan pelanggan di %s. Batalkan pesanan itu dulu bila jadi dikembalikan.', loan.order_id.name))
        first = loan.picking_ids.filtered(lambda p: p.location_dest_id == loan._place() and p.state == 'done')[:1]
        left = {line: qty for line, qty in loan._outside().items() if qty > 0}
        picking = self.env['stock.picking'].sudo().create({
            'picking_type_id': first.picking_type_id.id, 'partner_id': loan.partner_id.id, 'location_id': loan._place().id, 'location_dest_id': first.location_id.id, 'origin': loan.name, 'demo_loan_id': loan.id,
            'company_id': loan.company_id.id,
            'move_ids': [Command.create({'product_id': line.product_id.id, 'product_uom_qty': qty, 'uom_id': line.product_id.uom_id.id, 'location_id': loan._place().id, 'location_dest_id': first.location_id.id,
                                         'company_id': loan.company_id.id, 'demo_line_id': line.id}) for line, qty in left.items()]})
        picking.action_confirm()
        for move in picking.move_ids:
            loan._reserve(move, loan._place(), loan._outside_lots(move.demo_line_id))
        self.message_post(body=self.env._('Transfer balik %s disiapkan untuk Gudang.', picking.name))
        return True

    def action_quote(self):
        """Pelanggannya jadi membeli unit yang dipinjam: barangnya tidak perlu kembali dulu."""
        loan = self._locked('out')
        if loan.order_id and loan.order_id.state != 'cancel':
            return self._open_order()
        if loan.returning:
            raise UserError(self.env._('Unitnya sedang dalam proses kembali. Batalkan transfer baliknya dulu bila jadi dibeli.'))
        left = {line: qty for line, qty in loan._outside().items() if qty > 0}
        order = self.env['sale.order'].with_company(loan.company_id).create({
            'partner_id': loan.partner_id.id, 'company_id': loan.company_id.id, 'origin': loan.name,
            'order_line': [Command.create({'product_id': line.product_id.id, 'product_uom_qty': qty}) for line, qty in left.items()]})
        for row, line in zip(order.order_line, left):
            row.sudo().demo_line_id = line
            row._compute_quote_stock_status()
        loan.order_id = order
        return self._open_order()

    def _open_order(self):
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.sudo().order_id.id, 'views': [(False, 'form')]}

    def action_open_pickings(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Transfer'), 'res_model': 'stock.picking', 'domain': [('demo_loan_id', '=', self.id)], 'views': [(False, 'list'), (False, 'form')]}

    def _settle(self):
        """Dipanggil setelah transfernya selesai."""
        for loan in self.sudo():
            left = sum(loan._outside().values())
            if loan.state == 'ready' and left > 0:
                loan.state = 'out'
            elif loan.state == 'out' and left <= 0:
                loan.state = 'done'
                loan.activity_unlink([TODO])
                sold = loan.order_id.state == 'sale'
                loan.message_post(body=self.env._('Dibeli pelanggan lewat %s.', loan.order_id.name) if sold else self.env._('Semua unit sudah kembali.'), partner_ids=loan.user_id.partner_id.ids)

    # ------------------------------------------------------------------ pengingat
    @api.model
    def _cron_remind(self):
        kind = self.env.ref(TODO)
        for loan in self.sudo().search([('state', '=', 'out')]):
            today = loan.company_id._clickerp_local_day()
            if loan.returning or loan.date_back - timedelta(days=self.env['clickerp.demo.rule']._for(loan.company_id).remind_days) > today:
                continue
            person = loan.user_id if loan.user_id.active else loan.partner_id.user_id if loan.partner_id.user_id.active else self.env.ref(MANAGER).all_user_ids.filtered(lambda u: u.active and not u.share)[:1]
            late = (today - loan.date_back).days
            summary = self.env._('Unit demo di %(p)s belum kembali, lewat %(d)s hari', p=loan.partner_id.name, d=late) if late > 0 else \
                self.env._('Unit demo di %(p)s kembali %(d)s', p=loan.partner_id.name, d=format_date(self.env, loan.date_back))
            old = loan.activity_ids.filtered(lambda a: a.activity_type_id == kind)
            if not person or old.filtered(lambda a: a.summary == summary and a.user_id == person):
                continue
            old.unlink()
            loan.activity_schedule(TODO, max(today, loan.date_back), summary=summary, user_id=person.id, note=self.env._('Hubungi pelanggannya: kembali, diperpanjang, atau jadi dibeli?'))


class DemoLoanLine(models.Model):
    _name = 'clickerp.demo.loan.line'
    _description = 'Unit yang Dipinjam'

    loan_id = fields.Many2one('clickerp.demo.loan', required=True, ondelete='cascade', index=True)
    product_id = fields.Many2one('product.product', 'Barang', required=True, domain="[('is_storable', '=', True)]", ondelete='restrict')
    tracking = fields.Selection(related='product_id.tracking')
    lot_id = fields.Many2one('stock.lot', 'Nomor Seri', domain="[('product_id', '=', product_id)]", ondelete='restrict')
    qty = fields.Float('Jumlah', default=1, required=True, digits='Product Unit')
    condition = fields.Char('Kelengkapan', help='Misalnya: tas, charger, buku manual. Tercetak di tanda terimanya.')

    _positive = models.Constraint('CHECK(qty > 0)', 'Jumlahnya harus lebih dari nol.')

    @api.constrains('lot_id', 'product_id', 'qty')
    def _check_serial(self):
        for line in self:
            if line.lot_id and line.lot_id.product_id != line.product_id:
                raise ValidationError(self.env._('Nomor seri %s bukan milik barang ini.', line.lot_id.name))
            if line.product_id.tracking == 'serial' and line.lot_id and line.qty != 1:
                raise ValidationError(self.env._('Satu nomor seri untuk satu unit. Tambahkan baris untuk unit lain.'))
