from collections import defaultdict
from datetime import datetime, timedelta

from odoo import api, fields, models
from odoo.exceptions import LockError, UserError
from odoo.tools.misc import format_date

from .mps import OPEN_MOVE_STATES, PERIODS, _next, _period_start

KINDS = [('make', 'Produksi'), ('buy', 'Pembelian'), ('move', 'Pindah stok')]
KIND_BY_ACTION = {'manufacture': 'make', 'buy': 'buy'}


def _status(rec):
    """'cancel', 'draft' (belum menjadi gerakan stok), atau 'open'. Dokumennya order produksi, baris permintaan pembelian, atau transfer."""
    state = rec.order_id.state if rec._name == 'purchase.order.line' else rec.state
    if state == 'cancel':
        return state
    if rec._name == 'purchase.order.line':
        return 'open' if state == 'purchase' else 'draft'
    return 'draft' if state == 'draft' else 'open'


def _draft(rec, uom):
    """(waktu, jumlah dalam `uom`) pada dokumen yang masih draf."""
    if rec._name == 'purchase.order.line':
        return rec.date_planned or rec.order_id.date_order, rec.uom_id._compute_quantity(rec.product_qty, uom)
    if rec._name == 'mrp.production':
        return rec.date_finished or rec.date_start, rec.uom_id._compute_quantity(rec.product_qty, uom)
    return rec.date, rec.uom_id._compute_quantity(rec.product_uom_qty, uom)


def _open_moves(rec, product):
    """Gerakan stok dokumen ini yang belum selesai."""
    moves = {'purchase.order.line': lambda r: r.move_ids, 'mrp.production': lambda r: r.move_finished_ids}.get(rec._name, lambda r: r)(rec)
    return moves.filtered(lambda m: m.product_id == product and m.state in OPEN_MOVE_STATES)


class MpsLine(models.Model):
    _inherit = 'clickerp.mps.line'

    # ---------- pratinjau ----------
    @api.model
    def mps_preview(self, line_ids=None, date_from=None, count=12, period='week'):
        """Pasokan yang akan dibuat bila disetujui. Tidak membuat apa pun.
        Yang tercentang dari awal: periode terdekat dan yang tenggat pesannya jatuh di periode berjalan, kecuali yang kekurangannya tertutup kiriman menyusul."""
        rows = self._mps_open_rows(self.mps_get_data(date_from, count, period), line_ids)
        for row in rows:
            row.update(self._mps_supply(row))
        rows.sort(key=lambda r: r['start'])
        nearest = min((r['start'] for r in rows if not r['problem']), default=False)
        period = period if period in PERIODS else 'week'
        # Menunggu periode berikutnya berarti terlambat memesan yang tenggatnya sebelum hari ini.
        next_period = _next(_period_start(fields.Date.context_today(self), period), period).isoformat()
        covered = defaultdict(float)
        for row in rows:
            row['pick'] = not row['problem'] and (row['start'] == nearest or row['order_by'] < next_period)
            # Kekurangan yang sudah tertutup kiriman menyusul tidak dicentang: memesannya lagi berarti dobel. Satu kiriman hanya menutup satu kekurangan.
            if row['pick'] and row['later'] >= covered[row['line_id']] + row['qty']:
                covered[row['line_id']] += row['qty']
                row['pick'] = False
        return {'rows': rows, 'nearest': nearest}

    @api.model
    def _mps_open_rows(self, data, line_ids=None):
        wanted = set(line_ids) if line_ids else None
        labels = {p['start']: p['label'] for p in data['periods']}
        return [{
            'line_id': line['id'], 'product': line['product'], 'warehouse': line['warehouse'], 'uom': line['uom'],
            'start': row['start'], 'label': labels[row['start']], 'qty': row['remaining'],
            # Yang menyusul untuk kebutuhan yang sudah dipesan tidak dihitung menutup kekurangan ini.
            'later': max(0.0, sum(r['supply'] for r in line['rows'] if r['start'] > row['start']) - row['owed']),
        } for line in data['lines'] if wanted is None or line['id'] in wanted for row in line['rows'] if row['remaining'] > 1e-9]

    def _mps_procurement(self, start, qty, arrive=None, supplierinfo_id=None):
        """`arrive`: tanggal barangnya bisa ada bila lebih akhir daripada tanggal kebutuhan, yang tetap menjadi tenggat dokumennya."""
        self.ensure_one()
        when = datetime.combine(max(fields.Date.to_date(start), fields.Date.context_today(self)), datetime.min.time()) + timedelta(hours=8)
        planned = datetime.combine(fields.Date.to_date(arrive), when.time()) if arrive else when
        # Pemasoknya dikunci ke yang ditampilkan: tanggal datang yang mundur bisa membuat aturan stok memilih pemasok lain.
        seller = {'supplierinfo_id': self.env['product.supplierinfo'].sudo().browse(supplierinfo_id)} if supplierinfo_id else {}
        # Asal 'MPS' dikenali aturan stok: setiap permintaan menjadi order produksi sendiri, tidak digabung ke order lain.
        return self.env['stock.rule'].Procurement(
            self.product_id, qty, self.uom_id, self.warehouse_id.lot_stock_id, self.env._('MPS %s', self.product_id.display_name), 'MPS', self.company_id,
            {'date_planned': planned, 'warehouse_id': self.warehouse_id, 'date_deadline': when, 'company_id': self.company_id, **seller})

    @api.model
    def _mps_supply(self, row):
        """Cara pasokan ini dipenuhi, dan apa yang kurang bila belum bisa dibuat."""
        line = self.browse(row['line_id'])
        need = line._mps_procurement(row['start'], row['qty'])
        # sudo: rute dan pemasok dibaca untuk ditampilkan saja; perencana produksi belum tentu memegang peran pembelian.
        Rule = self.env['stock.rule'].sudo()
        rule = Rule._get_rule(need.product_id, need.location_id, need.values)
        if not rule:
            return {'kind': False, 'kind_label': '-', 'vendor': '', 'problem': self.env._('Belum ada rute produksi atau pembelian pada produknya.'), **line._mps_order_by(need)}
        kind, vendor, problem, seller = KIND_BY_ACTION.get(rule.action, 'move'), '', '', {}
        if kind == 'buy':
            seller = Rule._find_procurement_supplier(line.company_id, need) or {}
            vendor = seller['partner_id'].display_name if seller.get('partner_id') else ''
            problem = '' if vendor else self.env._('Belum ada pemasok pada produknya.')
        elif kind == 'make' and not Rule._get_matching_bom(need.product_id, need.company_id, need.values):
            problem = self.env._('Belum ada daftar bahan (BoM).')
        return {'kind': kind, 'kind_label': dict(KINDS)[kind], 'vendor': vendor, 'problem': problem, **line._mps_order_by(need, not problem and rule, seller)}

    def _mps_order_by(self, need, rule=False, seller=None):
        """Tanggal paling lambat memesan supaya barangnya ada saat dibutuhkan, berapa hari sudah lewat, dan kapan barangnya datang bila dipesan sekarang.
        Tanpa `rule`: belum bisa dibuat, jadi tanpa tanggal."""
        if not rule:
            return {'order_by': False, 'order_by_label': '', 'late_days': 0, 'arrive': False, 'arrive_label': '', 'supplierinfo_id': False}
        values = {'supplierinfo': seller['supplierinfo']} if (seller or {}).get('supplierinfo') else {}
        # Horizon hanya mengatur kapan kebutuhan dilihat, bukan lamanya barang datang.
        rules = need.product_id.sudo()._get_rules_from_location(need.location_id) if rule.action in ('pull', 'pull_push') else rule
        delays, _text = rules.with_context(bypass_global_horizon_days=True)._get_lead_days(need.product_id.sudo(), bypass_delay_description=True, **values)
        lead, today, needed = timedelta(days=int(delays['total_delay'])), fields.Date.context_today(self), need.values['date_planned'].date()
        day, arrive = needed - lead, max(needed, today + lead)
        return {
            'order_by': day.isoformat(), 'order_by_label': format_date(self.env, day, date_format='d MMM yyyy'),
            'late_days': max(0, (today - day).days),
            'arrive': arrive.isoformat(), 'arrive_label': format_date(self.env, arrive, date_format='d MMM yyyy'),
            'supplierinfo_id': values['supplierinfo'].id if values else False}

    # ---------- pasokan yang sudah dibuat ----------
    def _mps_made(self, periods):
        """Keadaan sekarang dari pasokan yang pernah dibuat di sini, per baris jadwal induk:
        `draft` jumlah yang dokumennya masih draf sehingga belum terbaca sebagai gerakan stok, menurut tanggal datangnya, `gone` yang dokumennya sudah dibatalkan, dan
        `owed` yang dibuat untuk periode itu atau sebelumnya tetapi baru datang sesudahnya."""
        count, today = len(periods), fields.Date.context_today(self)
        found = {line.id: {'draft': [0.0] * count, 'draft_before': 0.0, 'gone': [0.0] * count, 'owed': [0.0] * count} for line in self}
        drafts, left, others = defaultdict(list), {}, {}
        for row in self.env['clickerp.mps.run.line'].search([('mps_line_id', 'in', self.ids), ('state', '=', 'done')], order='date, id'):
            line, mine = row.mps_line_id, found[row.mps_line_id.id]
            alive = {(rec._name, rec.id): rec for rec, _qty in row._records()}
            total = sum(qty for _model, _id, qty in row.documents or []) or 1.0
            for model, res_id, qty in row.documents or []:
                share, rec = row.qty * qty / total, alive.get((model, res_id))
                status = _status(rec) if rec is not None else 'cancel'
                if status == 'cancel':
                    for i, (start, end) in enumerate(periods):
                        mine['gone'][i] += share if start <= row.date < end else 0.0
                elif status == 'draft':
                    # Jumlah di dokumennya bisa sudah diubah, atau memuat kebutuhan lain dari periode berbeda.
                    rest = left.setdefault((model, res_id), _draft(rec, line.uom_id)[1])
                    others[model, res_id] = (line, rec)
                    take = min(share, rest)
                    left[model, res_id] = rest - take
                    # Dokumennya bisa memuat kebutuhan beberapa periode dengan satu tanggal; yang datang lebih awal tetap dihitung di periodenya.
                    day = max(row.date, line._day(_draft(rec, line.uom_id)[0]))
                    drafts[line].append((day, take))
                    for i, (start, end) in enumerate(periods):
                        mine['owed'][i] += take if row.date < end <= day else 0.0
                else:
                    moves = [(max(line._day(move.date), today), move.uom_id._compute_quantity(move.product_uom_qty, line.uom_id)) for move in _open_moves(rec, line.product_id)]
                    for i, (start, end) in enumerate(periods):
                        if row.date < end:
                            mine['owed'][i] += min(share, sum(qty for day, qty in moves if day >= end))
        for key, (line, rec) in others.items():
            drafts[line].append((line._day(_draft(rec, line.uom_id)[0]), left[key]))
        for line, items in drafts.items():
            found[line.id]['draft'], found[line.id]['draft_before'] = line._spread(periods, items)
        return found

    # ---------- pembuatan ----------
    @api.model
    def mps_execute(self, rows, date_from=None, count=12, period='week'):
        """Buat pasokan persis seperti baris yang dicentang di pratinjau, dalam satu kelompok bernomor."""
        rows = [r for r in rows or [] if r.get('qty')]
        if not rows:
            raise UserError(self.env._('Centang dulu pasokan yang akan dibuat.'))
        lines = self.browse({r['line_id'] for r in rows})
        try:
            lines.sudo().lock_for_update(allow_referencing=True)
        except LockError:
            raise UserError(self.env._('Pasokan untuk produk ini sedang dibuat. Tunggu sebentar, lalu buka lagi pratinjaunya.')) from None
        data = self.mps_get_data(date_from, count, period)
        current = {(r['line_id'], r['start']): r for r in self._mps_open_rows(data)}
        chosen = []
        for r in rows:
            now = current.pop((r['line_id'], r['start']), None)
            if not now or self.browse(r['line_id']).uom_id.compare(now['qty'], r['qty']) != 0:
                raise UserError(self.env._('Angkanya sudah berubah sejak pratinjau dibuka, mungkin karena pasokannya baru saja dibuat. Tidak ada yang dibuat; buka lagi pratinjaunya.'))
            now.update(self._mps_supply(now))
            if now['problem']:
                raise UserError(f"{now['product']}: {now['problem']}")
            chosen.append(now)
        run = self.env['clickerp.mps.run'].sudo().create({'user_id': self.env.uid})
        for row in chosen:
            self.browse(row['line_id'])._mps_make(run, row)
        return {'id': run.id, 'name': run.name, 'count': len(chosen)}

    def _mps_make(self, run, row):
        self.ensure_one()
        before = self._mps_documents()
        self.env['stock.rule'].with_context(manual_replenishment=True).run([self._mps_procurement(row['start'], row['qty'], row['arrive'], row['supplierinfo_id'])])
        documents = []
        for key, qty in self._mps_documents(before['since']).items():
            if key != 'since' and qty > before.get(key, 0.0):
                documents.append([*key, qty - before.get(key, 0.0)])
        if not documents:
            raise UserError(self.env._('Pasokan %s tidak terbentuk. Periksa rute dan pemasok pada produknya.', self.product_id.display_name))
        self._mps_bring_forward(documents, row)
        self._mps_mark(row['start'], row['qty'])
        made = self.env['clickerp.mps.run.line'].sudo().create({
            'run_id': run.id, 'mps_line_id': self.id, 'product_id': self.product_id.id, 'date': row['start'], 'qty': row['qty'],
            'kind': row['kind'], 'documents': documents})
        for order in made._orders():
            if run.name not in (order.origin or ''):
                order.origin = ', '.join(filter(None, [order.origin if order.origin != 'MPS' else '', run.name]))

    def _mps_bring_forward(self, documents, row):
        """Kebutuhan yang lebih mendesak bisa digabung ke baris draf yang datangnya lebih akhir. Tanggalnya dimajukan; yang sudah lebih awal dibiarkan."""
        for model, res_id, _qty in documents:
            if model != 'purchase.order.line':
                continue
            made, arrive = self.env[model].sudo().browse(res_id), fields.Date.to_date(row['arrive'])
            if self._day(made.date_planned) > arrive:
                order_by = datetime.combine(max(fields.Date.to_date(row['order_by']), fields.Date.context_today(self)), made.date_planned.time())
                made.date_planned = datetime.combine(arrive, made.date_planned.time())
                made.order_id.date_order = min(made.order_id.date_order, order_by)

    def _mps_documents(self, since=None):
        """Jumlah pada dokumen terbuka produk ini, untuk mengetahui apa yang bertambah setelah aturan stok dijalankan."""
        self.ensure_one()
        product, env = self.product_id, self.sudo().env
        models_ = ['mrp.production', 'stock.move'] + (['purchase.order.line'] if 'purchase.order.line' in env else [])
        first = since is None
        since = since or {m: env[m].search([], order='id desc', limit=1).id or 0 for m in models_}
        found = {'since': since}
        if 'purchase.order.line' in models_:
            for line in env['purchase.order.line'].search([('product_id', '=', product.id), ('order_id.state', '=', 'draft')]):
                found['purchase.order.line', line.id] = line.product_qty
        if not first:
            for mo in env['mrp.production'].search([('id', '>', since['mrp.production']), ('product_id', '=', product.id)]):
                found['mrp.production', mo.id] = mo.product_qty
            if not any(key[0] == 'mrp.production' for key in found if key != 'since'):
                for move in env['stock.move'].search([('id', '>', since['stock.move']), ('product_id', '=', product.id), ('picking_id', '!=', False)]):
                    found['stock.move', move.id] = move.product_uom_qty
        return found

    def _mps_mark(self, start, qty):
        self.ensure_one()
        start = fields.Date.to_date(start)
        rec = self.forecast_ids.filtered(lambda r: r.date == start)[:1]
        if rec:
            rec.done_qty = max(0.0, rec.done_qty + qty)
        elif qty > 0:
            self.env['clickerp.mps.forecast'].create({'line_id': self.id, 'date': start, 'done_qty': qty})


class MpsRun(models.Model):
    _name = 'clickerp.mps.run'
    _description = 'Pasokan dari Jadwal Induk'
    _order = 'id desc'

    name = fields.Char('Nomor', required=True, readonly=True, copy=False, default=lambda s: s.env['ir.sequence'].sudo().next_by_code('clickerp.mps.run') or 'MPS')
    user_id = fields.Many2one('res.users', 'Dibuat oleh', readonly=True, default=lambda s: s.env.user)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True, default=lambda s: s.env.company)
    line_ids = fields.One2many('clickerp.mps.run.line', 'run_id', 'Pasokan', readonly=True)
    can_cancel = fields.Boolean(compute='_compute_can_cancel')

    @api.depends('line_ids.state', 'line_ids.documents')
    def _compute_can_cancel(self):
        for run in self:
            run.can_cancel = any(line.state == 'done' and not line._cancel_blocker() for line in run.line_ids)

    def action_cancel_open(self):
        """Batalkan semua pasokan di kelompok ini yang belum dikerjakan; yang sudah berjalan dibiarkan."""
        self.ensure_one()
        lines = self.line_ids.filtered(lambda l: l.state == 'done')
        free = lines.filtered(lambda l: not l._cancel_blocker())
        if not free:
            raise UserError(self.env._('Semua pasokan di kelompok ini sudah berjalan atau sudah dibatalkan.'))
        free.action_cancel()
        left = lines - free
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'warning' if left else 'success',
            'message': self.env._('%(n)s pasokan dibatalkan.', n=len(free)) + (
                ' ' + self.env._('Yang sudah berjalan tidak diubah: %s.', ', '.join(left.mapped('product_id.display_name'))) if left else ''),
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}


class MpsRunLine(models.Model):
    _name = 'clickerp.mps.run.line'
    _description = 'Baris Pasokan dari Jadwal Induk'
    _order = 'date, id'

    run_id = fields.Many2one('clickerp.mps.run', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='run_id.company_id', store=True)
    mps_line_id = fields.Many2one('clickerp.mps.line', readonly=True, ondelete='set null', index='btree_not_null')
    product_id = fields.Many2one('product.product', 'Produk', required=True, readonly=True)
    date = fields.Date('Awal Periode', required=True, readonly=True)
    qty = fields.Float('Jumlah', digits='Product Unit', readonly=True)
    uom_id = fields.Many2one(related='product_id.uom_id', string='Satuan')
    kind = fields.Selection(KINDS, 'Pasokan', readonly=True)
    state = fields.Selection([('done', 'Dibuat'), ('cancel', 'Dibatalkan')], 'Status', default='done', required=True, readonly=True)
    documents = fields.Json(readonly=True, help='Dokumen yang terbentuk: model, id, dan jumlah yang ditambahkan.')
    document_names = fields.Char('Dokumen', compute='_compute_document_names')

    def _records(self):
        """Pasangan (dokumen, jumlah) yang masih ada. sudo: hanya untuk nama, status, dan pembatalan yang diperiksa di bawah."""
        self.ensure_one()
        found = []
        for model, res_id, qty in self.documents or []:
            if model in self.env:
                rec = self.env[model].sudo().browse(res_id).exists()
                if rec:
                    found.append((rec, qty))
        return found

    def _orders(self):
        """Dokumen induknya: order produksi, permintaan pembelian, atau transfer."""
        return [{'purchase.order.line': lambda r: r.order_id, 'stock.move': lambda r: r.picking_id}.get(rec._name, lambda r: r)(rec) for rec, _qty in self._records()]

    @api.depends('documents')
    def _compute_document_names(self):
        for line in self:
            line.document_names = ', '.join(dict.fromkeys(o.display_name for o in line._orders() if o)) or '-'

    def _cancel_blocker(self):
        """Nama dokumen yang sudah berjalan, sehingga barisnya tidak boleh dibatalkan dari sini."""
        self.ensure_one()
        for rec, qty in self._records():
            if rec._name == 'mrp.production' and (rec.state not in ('draft', 'confirmed') or any(rec.move_raw_ids.mapped('picked'))):
                return rec.name
            if rec._name == 'purchase.order.line' and (rec.order_id.state != 'draft' or rec.uom_id.compare(rec.product_qty, qty) < 0):
                return rec.order_id.name
            if rec._name == 'stock.move' and (rec.state == 'done' or rec.picked):
                return rec.picking_id.name
        return False

    def action_open(self):
        self.ensure_one()
        order = next((o for o in self._orders() if o), None)
        if order is None:
            raise UserError(self.env._('Dokumennya sudah tidak ada.'))
        return {'type': 'ir.actions.act_window', 'res_model': order._name, 'res_id': order.id, 'views': [(False, 'form')]}

    def action_cancel(self):
        """Batalkan dokumennya dan kembalikan jumlahnya ke jadwal induk."""
        for line in self.filtered(lambda l: l.state == 'done'):
            if line.run_id.user_id != self.env.user and not self.env.user.has_group('mrp.group_mrp_manager'):
                raise UserError(self.env._('Hanya pembuatnya (%s) atau Manajer Produksi yang boleh membatalkan pasokan ini.', line.run_id.user_id.name))
            blocker = line._cancel_blocker()
            if blocker:
                raise UserError(self.env._('%s sudah berjalan. Batalkan dari dokumennya.', blocker))
            for rec, qty in line._records():
                if rec._name == 'mrp.production':
                    rec.action_cancel()
                elif rec._name == 'stock.move':
                    rec._action_cancel()
                else:
                    order = rec.order_id
                    if rec.uom_id.compare(rec.product_qty, qty) > 0:
                        rec.product_qty -= qty   # baris yang sama juga memuat kebutuhan lain
                    else:
                        rec.unlink()
                    if not order.order_line:
                        order.button_cancel()
            if line.mps_line_id:
                line.mps_line_id._mps_mark(line.date, -line.qty)
            line.sudo().state = 'cancel'
        return True
