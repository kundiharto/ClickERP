"""Layanan pemindaian: menerima kode terpindai, meresolusinya, dan mengubah dokumen stok.

Seluruh logika ada di sini (bukan di JavaScript) sehingga dapat diuji tanpa browser.
UI Owl hanya menampilkan hasil dan meneruskan kode. Setiap metode publik mengembalikan dict
yang dapat diserialisasi JSON dan TIDAK memakai sudo untuk dokumen stok: izin & aturan perusahaan
Inventori Community berlaku apa adanya.
"""

import re

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.clickerp_smartfill.models.parsers import to_number

from . import gs1

COMMANDS = {
    'O-CMD.VALIDATE': 'validate',
    'O-CMD.CANCEL': 'cancel',
    'O-CMD.MENU': 'menu',
    'O-CMD.PACK': 'pack',
    'O-CMD.DISCARD': 'discard',
}
DOC_MODELS = ('stock.picking', 'stock.picking.batch', 'mrp.production')
PASTE_LIMIT = 1000
PASTE_LINE = re.compile(r'^(.+?)\s*[;,\s]\s*(\d+(?:[.,]\d+)?|\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?)$')    # "kode<pemisah>jumlah"
LINE_EDITABLE = {'quantity', 'lot_name', 'lot_id', 'location_id', 'location_dest_id', 'result_package_id', 'picked'}
PRINT_KINDS = {
    'product': ('product.product', 'clickerp_barcode.action_report_barcode_product'),
    'location': ('stock.location', 'clickerp_barcode.action_report_barcode_location'),
    'lot': ('stock.lot', 'clickerp_barcode.action_report_barcode_lot'),
    'picking': ('stock.picking', 'clickerp_barcode.action_report_barcode_picking'),
}


class ClickerpBarcodeService(models.AbstractModel):
    _name = 'clickerp.barcode.service'
    _description = 'Layanan pemindaian barcode'

    # ------------------------------------------------------------------ dasar
    def _check_access(self, manager=False):
        group = 'clickerp_barcode.group_barcode_manager' if manager else 'clickerp_barcode.group_barcode_user'
        if not self.env.user.has_group(group):
            raise AccessError(self.env._('Anda tidak berhak memakai aplikasi Barcode.'))

    @api.model
    def _res(self, status='ok', message='', **extra):
        res = {'status': status, 'message': message, 'sound': {'ok': 'ok', 'warning': 'warn'}.get(status, 'error')}
        res.update(extra)
        return res

    @api.model
    def _ser_product(self, product):
        return {
            'id': product.id, 'name': product.display_name, 'code': product.default_code or '',
            'barcode': product.barcode or '', 'tracking': product.tracking or 'none', 'uom': product.uom_id.name,
        }

    @api.model
    def _ser_loc(self, loc):
        return {'id': loc.id, 'name': loc.display_name, 'barcode': loc.barcode or ''} if loc else False

    # ---------------------------------------------------------------- konfigurasi
    @api.model
    def get_config(self):
        self._check_access()
        company = self.env.company
        return {
            'gs1': company.clickerp_barcode_gs1,
            'sound': company.clickerp_barcode_sound,
            'manual': company.clickerp_barcode_manual,
            'overscan': company.clickerp_barcode_overscan,
            'manager': self.env.user.has_group('clickerp_barcode.group_barcode_manager'),
            'company': company.name,
            'multi_locations': self.env.user.has_group('stock.group_stock_multi_locations'),
        }

    # ------------------------------------------------------------------- GS1
    @api.model
    def parse_gs1(self, code):
        """Uraikan kode GS1 -> daftar item atau None (tanpa memeriksa opsi perusahaan)."""
        return gs1.parse(code)

    # ------------------------------------------------------------------ resolusi
    @api.model
    def _find_product(self, code):
        """Cari produk dari barcode produk atau barcode kemasan (product.uom). -> (product, qty_in_product_uom)."""
        Product = self.env['product.product']
        product = Product.search([('barcode', '=', code)], limit=1)
        if product:
            return product, 1.0
        pack = self.env['product.uom'].search([('barcode', '=', code)], limit=1)
        if pack:
            qty = pack.uom_id._compute_quantity(1.0, pack.product_id.uom_id)
            return pack.product_id, qty
        if gs1.is_gtin(code):
            # UPC-12 yang dibaca pemindai sebagai EAN-13 (atau sebaliknya): kode sama, beda nol di depan
            cands = [c for c in gs1.gtin_candidates(code) if len(c) in (8, 12, 13, 14) and c != code]
            product = Product.search([('barcode', 'in', cands)], limit=2)
            if len(product) == 1:
                return product, 1.0
            pack = self.env['product.uom'].search([('barcode', 'in', cands)], limit=2)
            if not product and len(pack) == 1:
                return pack.product_id, pack.uom_id._compute_quantity(1.0, pack.product_id.uom_id)
        return Product, 0.0

    @api.model
    def resolve(self, barcode, context=None):
        """Arti sebuah kode, dengan asal dan tingkat keyakinannya (kontrak SmartFill: source, confidence).
        Kode yang tidak dikenal membawa `can_link`: pengguna ini boleh menautkannya ke produk."""
        out = self._resolve(barcode, context)
        kind = out['type']
        if kind == 'unknown':
            out['can_link'] = bool(out['barcode']) and self.env['product.product'].has_access('write')
            return out
        sure = not (kind == 'gs1' and not out.get('product')) and len(out.get('lots') or [1]) == 1
        return {**out, 'source': 'rule' if kind in ('command', 'gs1') else 'lookup', 'confidence': 'high' if sure else 'medium'}

    @api.model
    def link_barcode(self, barcode, product_id):
        """Tautkan kode yang belum dikenal ke produk yang sudah ada. Barcode yang sudah terisi tidak pernah diganti."""
        self._check_access()
        code = (barcode or '').strip()
        product = self.env['product.product'].browse(int(product_id)).exists()
        if not product or not code:
            raise UserError(self.env._('Pilih produk dan pindai kodenya dulu.'))
        product.check_access('write')
        if self._resolve(code)['type'] != 'unknown':
            raise UserError(self.env._('Kode "%s" sudah dipakai.', code))
        if product.barcode:
            raise UserError(self.env._('%(product)s sudah punya barcode %(code)s. Ubah lewat form produk bila memang diganti.',
                                       product=product.display_name, code=product.barcode))
        product.barcode = code
        return self.resolve(code)

    @api.model
    def _barcode_registrar(self, purchase):
        """Orang yang bisa menindaklanjuti: harus boleh mengubah produk. Pembeli pesanannya didahulukan."""
        company = self.env.company.sudo()
        for user in (purchase.user_id if purchase else None, company.clickerp_barcode_contact_id):
            if user and user.active and user.has_group('product.group_product_manager'):
                return user
        users = self.env.ref('product.group_product_manager').sudo().all_user_ids
        return users.filtered(lambda u: u.active and not u.share and company in u.company_ids).sorted('id')[:1]

    @api.model
    def request_barcode(self, barcode, model=None, res_id=None):
        """Petugas yang tidak boleh mengubah produk meminta kodenya didaftarkan. Satu kode satu tugas, walau diminta berkali-kali."""
        self._check_access()
        code, _ = (barcode or '').strip(), self.env._
        if not code or self._resolve(code)['type'] != 'unknown':
            raise UserError(_('Kode ini sudah dikenal. Pindai lagi.'))
        doc = self._container(model, res_id) if model and res_id else None
        summary = _('Daftarkan barcode %s', code)
        Activity = self.env['mail.activity'].sudo()
        waiting = Activity.search([('summary', '=', summary)], limit=1)
        if waiting:
            return self._res('ok', _('Kode "%(code)s" sudah diminta ke %(name)s.', code=code, name=waiting.user_id.name))
        purchase = None
        if doc is not None and 'purchase_id' in self.env['stock.picking']._fields:
            purchase = self._pickings(doc).sudo().purchase_id[:1]
        user = self._barcode_registrar(purchase)
        if not user:
            return self._res('error', _('Belum ada pengguna yang boleh mendaftarkan barcode. Hubungi administrator.'))
        note = Markup('<p>%s</p>') % (_('%(user)s memindai kode %(code)s di %(place)s, tetapi belum ada produk yang memakainya. Isi kode itu di kolom Barcode produknya.',
                                        user=self.env.user.name, code=code, place=doc.display_name if doc is not None else _('aplikasi Barcode')))
        bare = self._moves(doc).product_id.filtered(lambda p: not p.barcode)[:10] if doc is not None else self.env['product.product']
        if bare:
            note += Markup('<p>%s</p><ul>%s</ul>') % (_('Produk di dokumen itu yang belum punya barcode:'), Markup().join(Markup('<li>%s</li>') % p.display_name for p in bare))
        kind = self.env.ref('mail.mail_activity_data_todo')
        for record in (purchase, doc):
            if record and hasattr(record, 'activity_schedule') and record.with_user(user).has_access('read'):
                record.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=summary, note=note)
                break
        else:
            Activity.create({'activity_type_id': kind.id, 'user_id': user.id, 'summary': summary, 'note': note})
        return self._res('ok', _('%(name)s diminta mendaftarkan kode "%(code)s".', name=user.name, code=code))

    @api.model
    def _resolve(self, barcode, context=None):
        """Resolusi dasar sebuah kode (tanpa mengubah apa pun). Urutan: perintah, GS1 (bila aktif), produk,
        kemasan, lokasi, paket, tipe paket, lot, tipe operasi, dokumen (operasi/batch/MO), tidak dikenal."""
        self._check_access()
        code = (barcode or '').strip()
        context = context or {}
        if not code:
            return {'type': 'unknown', 'barcode': code}
        if code in COMMANDS:
            return {'type': 'command', 'command': COMMANDS[code], 'barcode': code}
        env = self.env
        if env.company.clickerp_barcode_gs1 and gs1.looks_like_gs1(code):
            items = gs1.parse(code)
            if items:
                out = {'type': 'gs1', 'barcode': code, 'items': items}
                by = {}
                for it in items:
                    by.setdefault(it['name'] or it['ai'], it)
                gtin = by.get('gtin') or by.get('gtin_content')
                if gtin:
                    product, factor = False, 1.0
                    for cand in gs1.gtin_candidates(gtin['value']):
                        product, factor = self._find_product(cand)
                        if product:
                            break
                    out['product'] = self._ser_product(product) if product else False
                    out['product_factor'] = factor
                if by.get('sscc'):
                    out['sscc'] = by['sscc']['value']
                return out
        product, factor = self._find_product(code)
        if product:
            return {'type': 'product', 'barcode': code, 'product': self._ser_product(product), 'factor': factor,
                    'packaging': factor != 1.0}
        loc = env['stock.location'].search([('barcode', '=', code)], limit=1)
        if loc:
            return {'type': 'location', 'barcode': code, 'location': self._ser_loc(loc)}
        pack = env['stock.package'].search([('name', '=', code)], limit=1)
        if pack:
            return {'type': 'package', 'barcode': code, 'package': {'id': pack.id, 'name': pack.name,
                    'has_content': bool(pack.contained_quant_ids)}}
        ptype = env['stock.package.type'].search([('barcode', '=', code)], limit=1)
        if ptype:
            return {'type': 'package_type', 'barcode': code, 'package_type': {'id': ptype.id, 'name': ptype.name}}
        lots = env['stock.lot'].search([('name', '=', code)], limit=10)
        if lots:
            return {'type': 'lot', 'barcode': code,
                    'lots': [{'id': l.id, 'name': l.name, 'product': self._ser_product(l.product_id)} for l in lots]}
        op_type = env['stock.picking.type'].search([('barcode', '=', code)], limit=1)
        if op_type:
            return {'type': 'picking_type', 'barcode': code, 'picking_type': {'id': op_type.id, 'name': op_type.display_name}}
        picking = env['stock.picking'].search([('name', '=', code)], limit=1)
        if picking:
            return {'type': 'document', 'barcode': code, 'model': 'stock.picking', 'id': picking.id, 'name': picking.name}
        if 'stock.picking.batch' in env:
            batch = env['stock.picking.batch'].search([('name', '=', code)], limit=1)
            if batch:
                return {'type': 'document', 'barcode': code, 'model': 'stock.picking.batch', 'id': batch.id, 'name': batch.name}
        mo = env['mrp.production'].search([('name', '=', code)], limit=1)
        if mo:
            return {'type': 'document', 'barcode': code, 'model': 'mrp.production', 'id': mo.id, 'name': mo.name}
        return {'type': 'unknown', 'barcode': code}

    # ----------------------------------------------------------------- dokumen
    @api.model
    def _container(self, model, res_id):
        if model not in DOC_MODELS or (model == 'stock.picking.batch' and model not in self.env):
            raise UserError(self.env._('Jenis dokumen tidak didukung.'))
        rec = self.env[model].browse(int(res_id)).exists()
        if not rec:
            raise UserError(self.env._('Dokumen tidak ditemukan.'))
        rec.check_access('read')
        return rec

    @api.model
    def _moves(self, doc):
        if doc._name == 'stock.picking':
            return doc.move_ids
        if doc._name == 'stock.picking.batch':
            return doc.picking_ids.move_ids
        return doc.move_raw_ids

    @api.model
    def _pickings(self, doc):
        if doc._name == 'stock.picking':
            return doc
        if doc._name == 'stock.picking.batch':
            return doc.picking_ids
        return self.env['stock.picking']

    @api.model
    def _code(self, doc):
        """Kode tipe operasi dokumen: incoming/outgoing/internal; 'mrp' untuk MO."""
        if doc._name == 'mrp.production':
            return 'mrp'
        picks = self._pickings(doc)
        return picks[:1].picking_type_id.code or 'internal'

    @api.model
    def _editable(self, doc):
        if doc._name == 'mrp.production':
            return doc.state in ('confirmed', 'progress', 'to_close')
        if doc._name == 'stock.picking.batch':
            return doc.state in ('draft', 'in_progress')
        return doc.state not in ('done', 'cancel')

    @api.model
    def _ser_line(self, line):
        return {
            'id': line.id,
            'lot': line.lot_id.name or line.lot_name or '',
            'lot_id': line.lot_id.id or False,
            'quantity': line.quantity,
            'picked': line.picked,
            'uom': line.uom_id.name,
            'location': self._ser_loc(line.location_id),
            'location_dest': self._ser_loc(line.location_dest_id),
            'package': line.package_id.name or '',
            'result_package': line.result_package_id.name or '',
        }

    @api.model
    def _data(self, doc):
        """Keadaan dokumen untuk ditampilkan di layar operasi."""
        moves = []
        for move in self._moves(doc).filtered(lambda m: m.state != 'cancel'):
            lines = move.move_line_ids
            done = sum(l.quantity for l in lines if l.picked)
            moves.append({
                'id': move.id,
                'picking': move.picking_id.name or '',
                'product': self._ser_product(move.product_id),
                'demand': move.product_uom_qty,
                'uom': move.product_uom.name if 'product_uom' in move._fields else move.uom_id.name,
                'done': done,
                'state': move.state,
                'lines': [self._ser_line(l) for l in lines],
            })
        pickings = self._pickings(doc)
        base = {
            'model': doc._name, 'id': doc.id, 'name': doc.display_name, 'state': doc.state,
            'code': self._code(doc), 'editable': self._editable(doc), 'moves': moves,
            'partner': doc.partner_id.display_name if doc._name == 'stock.picking' and doc.partner_id else '',
            'origin': doc.origin if 'origin' in doc._fields and doc.origin else '',
            'type_id': pickings[:1].picking_type_id.id or False,
            'backorders': pickings.backorder_ids.mapped('name') if pickings else [],
        }
        if doc._name == 'stock.picking':
            base.update({
                'location': self._ser_loc(doc.location_id), 'location_dest': self._ser_loc(doc.location_dest_id),
                'use_create_lots': doc.picking_type_id.use_create_lots,
                'use_existing_lots': doc.picking_type_id.use_existing_lots,
            })
        elif doc._name == 'mrp.production':
            base.update({'product': self._ser_product(doc.product_id), 'qty': doc.product_qty,
                         'qty_producing': doc.qty_producing})
        return base

    @api.model
    def get_document(self, model, res_id):
        self._check_access()
        return self._data(self._container(model, res_id))

    # ---------------------------------------------------------------- layar utama
    @api.model
    def get_home(self):
        """Kartu per tipe operasi + batch + MO + hitung stok."""
        self._check_access()
        env = self.env
        types = env['stock.picking.type'].search([
            ('clickerp_barcode_show', '=', True), ('active', '=', True),
            ('code', 'in', ('incoming', 'outgoing', 'internal')),
            ('company_id', 'in', env.companies.ids),
        ])
        groups = env['stock.picking']._read_group(
            [('picking_type_id', 'in', types.ids), ('state', 'in', ('confirmed', 'waiting', 'assigned'))],
            ['picking_type_id', 'state'], ['__count'])
        counts = {}
        for ptype, state, cnt in groups:
            c = counts.setdefault(ptype.id, {'ready': 0, 'waiting': 0})
            c['ready' if state == 'assigned' else 'waiting'] += cnt
        cards = [{
            'id': t.id, 'name': t.display_name, 'code': t.code, 'barcode': t.barcode or '',
            'warehouse': t.warehouse_id.name or '', 'ready': counts.get(t.id, {}).get('ready', 0),
            'waiting': counts.get(t.id, {}).get('waiting', 0),
        } for t in types]
        batches = 0
        if 'stock.picking.batch' in env:
            batches = env['stock.picking.batch'].search_count([('state', 'in', ('draft', 'in_progress'))])
        mo_count = env['mrp.production'].search_count([('state', 'in', ('confirmed', 'progress'))])
        counted = env['stock.quant'].search_count([('inventory_quantity_set', '=', True),
                                                   ('company_id', 'in', env.companies.ids)])
        return {'types': cards, 'batches': batches, 'productions': mo_count, 'count_pending': counted,
                'config': self.get_config()}

    @api.model
    def list_documents(self, kind, type_id=False, search='', limit=60):
        """Daftar dokumen untuk satu kartu: kind = picking | batch | production."""
        self._check_access()
        env = self.env
        limit = min(int(limit or 60), 200)
        if kind == 'picking':
            domain = [('state', 'in', ('confirmed', 'waiting', 'assigned', 'draft'))]
            if type_id:
                domain.append(('picking_type_id', '=', int(type_id)))
            if search:
                domain += ['|', ('name', 'ilike', search), ('partner_id.name', 'ilike', search)]
            recs = env['stock.picking'].search(domain, order='priority desc, scheduled_date, id', limit=limit)
            return [{'model': 'stock.picking', 'id': r.id, 'name': r.name, 'state': r.state,
                     'partner': r.partner_id.display_name or '', 'origin': r.origin or '',
                     'date': fields.Datetime.to_string(r.scheduled_date) if r.scheduled_date else ''} for r in recs]
        if kind == 'batch':
            if 'stock.picking.batch' not in env:
                return []
            domain = [('state', 'in', ('draft', 'in_progress'))]
            if search:
                domain.append(('name', 'ilike', search))
            recs = env['stock.picking.batch'].search(domain, order='id desc', limit=limit)
            return [{'model': 'stock.picking.batch', 'id': r.id, 'name': r.name, 'state': r.state,
                     'partner': '', 'origin': '%d operasi' % len(r.picking_ids), 'date': ''} for r in recs]
        if kind == 'production':
            domain = [('state', 'in', ('confirmed', 'progress', 'to_close'))]
            if search:
                domain += ['|', ('name', 'ilike', search), ('product_id.name', 'ilike', search)]
            recs = env['mrp.production'].search(domain, order='date_start desc, id desc', limit=limit)
            return [{'model': 'mrp.production', 'id': r.id, 'name': r.name, 'state': r.state,
                     'partner': r.product_id.display_name, 'origin': '%s' % r.product_qty, 'date': ''} for r in recs]
        raise UserError(env._('Jenis daftar tidak dikenal.'))

    # ------------------------------------------------------------------ pindai
    @api.model
    def _log(self, code, kind, res, doc=None):
        try:
            self.env['clickerp.barcode.scan.log'].sudo().create({
                'barcode': (code or '')[:200], 'kind': kind, 'status': res.get('status'),
                'res_model': doc._name if doc else False, 'res_id': doc.id if doc else 0,
                'message': (res.get('message') or '')[:250], 'user_id': self.env.user.id,
                'company_id': self.env.company.id,
            })
        except Exception:  # log tidak boleh menggagalkan pindaian
            pass

    @api.model
    def scan(self, model, res_id, barcode, ctx=None):
        """Terapkan satu kode terpindai pada dokumen (operasi, batch, atau MO). Mengembalikan hasil + keadaan terbaru."""
        self._check_access()
        doc = self._container(model, res_id)
        ctx = dict(ctx or {})
        code = (barcode or '').strip()
        kind = 'unknown'
        try:
            if not code:
                raise UserError(self.env._('Kode kosong.'))
            if not self._editable(doc) and code not in COMMANDS:
                raise UserError(self.env._('Dokumen sudah selesai atau dibatalkan.'))
            with self.env.cr.savepoint():
                res, kind = self._scan(doc, code, ctx)
        except (UserError, ValidationError, AccessError) as exc:
            res = self._res('error', exc.args[0] if exc.args else str(exc), ctx=ctx)
        res.setdefault('ctx', ctx)
        res['kind'] = kind
        if res.get('status') != 'redirect':
            res['data'] = self._data(doc.exists()) if doc.exists() else False
        self._log(code, kind, res, doc if doc.exists() else None)
        return res

    @api.model
    def _scan(self, doc, code, ctx):
        env = self.env
        if code in COMMANDS:
            return self._command(doc, COMMANDS[code], ctx), 'command'
        rs = self.resolve(code)
        kind = rs['type']
        if kind == 'gs1':
            return self._scan_gs1(doc, rs, ctx), 'gs1'
        if kind == 'product':
            product = env['product.product'].browse(rs['product']['id'])
            return self._apply_product(doc, product, rs['factor'], ctx), 'product'
        if kind == 'location':
            return self._apply_location(doc, env['stock.location'].browse(rs['location']['id']), ctx), 'location'
        if kind == 'package':
            return self._apply_package(doc, env['stock.package'].browse(rs['package']['id']), ctx), 'package'
        if kind == 'package_type':
            ctx['package_type_id'] = rs['package_type']['id']
            return self._res('ok', env._('Tipe paket "%s" dipilih. Pindai O-CMD.PACK atau tekan "Masukkan ke paket".',
                                         rs['package_type']['name']), ctx=ctx), 'package_type'
        if kind == 'lot':
            return self._apply_lot_name(doc, code, ctx), 'lot'
        if kind == 'document':
            return self._res('redirect', env._('Membuka %s', rs['name']), redirect=rs, ctx=ctx), 'document'
        if kind == 'picking_type':
            return self._res('warning', env._('Ini barcode tipe operasi "%s", bukan barang.', rs['picking_type']['name']),
                             ctx=ctx), 'picking_type'
        # tidak dikenal: mungkin nomor lot/serial baru bila menunggu lot
        known = self._moves(doc).move_line_ids.filtered(lambda l: l.lot_name == code)
        if ctx.get('product_id') or known:
            return self._apply_lot_name(doc, code, ctx), 'lot'
        return self._res('unknown', env._('Kode "%s" tidak dikenal.', code), ctx=ctx), 'unknown'

    # -- perintah
    @api.model
    def _command(self, doc, cmd, ctx):
        env = self.env
        if cmd == 'menu':
            return self._res('redirect', '', redirect={'type': 'menu'}, ctx=ctx)
        if cmd == 'discard':
            return self._res('ok', env._('Pilihan lokasi/produk direset.'), ctx={})
        if cmd == 'pack':
            return self.put_in_pack(doc._name, doc.id, ctx)
        if cmd == 'cancel':
            return self.cancel(doc._name, doc.id)
        return self.validate(doc._name, doc.id)

    # -- lokasi
    @api.model
    def _loc_ok(self, loc, root):
        return loc == root or (root and loc.parent_path and loc.parent_path.startswith(root.parent_path or '#'))

    @api.model
    def _apply_location(self, doc, loc, ctx):
        env = self.env
        code = self._code(doc)
        picks = self._pickings(doc)
        if loc.usage == 'view':
            raise UserError(env._('Lokasi "%s" bertipe tampilan (view), tidak dapat dipakai.', loc.display_name))
        if picks:
            src_root = picks[:1].location_id
            dst_root = picks[:1].location_dest_id
            if code == 'incoming':
                role = 'dest'
            elif code == 'outgoing':
                role = 'src'
            else:
                role = 'dest' if ctx.get('location_id') else 'src'
                if role == 'src' and not self._loc_ok(loc, src_root) and self._loc_ok(loc, dst_root):
                    role = 'dest'
            root = dst_root if role == 'dest' else src_root
            if root and not self._loc_ok(loc, root):
                raise UserError(env._('Lokasi "%(loc)s" di luar jangkauan operasi (%(root)s).',
                                      loc=loc.display_name, root=root.display_name))
        else:
            role = 'src'
        ctx['location_dest_id' if role == 'dest' else 'location_id'] = loc.id
        label = env._('tujuan') if role == 'dest' else env._('sumber')
        # lokasi tujuan juga diterapkan pada baris yang sudah dipindai & belum diberi paket/tujuan khusus
        if role == 'dest':
            lines = self._moves(doc).move_line_ids.filtered(lambda l: l.picked and l.state not in ('done', 'cancel'))
            lines.write({'location_dest_id': loc.id})
        return self._res('ok', env._('Lokasi %(label)s: %(loc)s', label=label, loc=loc.display_name), ctx=ctx)

    # -- GS1
    @api.model
    def _scan_gs1(self, doc, rs, ctx):
        env = self.env
        items = {it['name'] or it['ai']: it for it in rs['items']}
        if rs.get('sscc') and not rs.get('product'):
            pack = env['stock.package'].search([('name', '=', rs['sscc'])], limit=1)
            if not pack:
                raise UserError(env._('SSCC %s tidak dikenal sebagai paket.', rs['sscc']))
            return self._apply_package(doc, pack, ctx)
        lot_name = (items.get('lot') or items.get('serial') or {}).get('value')
        qty_item = items.get('qty')
        if rs.get('product'):
            product = env['product.product'].browse(rs['product']['id'])
            factor = rs.get('product_factor', 1.0)
        elif lot_name and ctx.get('product_id'):
            product = env['product.product'].browse(int(ctx['product_id']))
            factor = 1.0
        else:
            raise UserError(env._('GS1: produk (AI 01) tidak ditemukan di data.'))
        qty = factor * (qty_item['value'] if qty_item else 1)
        if items.get('serial'):
            qty = 1
        res = self._apply_product(doc, product, qty, ctx, lot_name=lot_name)
        if items.get('expiry') and res['status'] in ('ok', 'warning'):
            res['message'] += ' ' + env._('(kedaluwarsa %s)', items['expiry']['value'])
        return res

    # -- lot
    @api.model
    def _tracked_candidates(self, doc, ctx):
        env = self.env
        if ctx.get('product_id'):
            return env['product.product'].browse(int(ctx['product_id']))
        return self._moves(doc).filtered(lambda m: m.state not in ('done', 'cancel')).product_id.filtered(
            lambda p: bool(p.tracking))

    @api.model
    def _asks_lot(self, doc, product):
        types = doc.picking_type_id if doc._name == 'mrp.production' else self._pickings(doc).picking_type_id
        return any(kind.use_create_lots or kind.use_existing_lots for kind in types)

    @api.model
    def _count_asks_lot(self, product, location):
        return bool(product.tracking)

    @api.model
    def _lot_creation_allowed(self, doc):
        picks = self._pickings(doc)
        return bool(picks) and all(p.picking_type_id.use_create_lots for p in picks)

    @api.model
    def _apply_lot_name(self, doc, code, ctx):
        env = self.env
        cands = self._tracked_candidates(doc, ctx)
        if not cands:
            raise UserError(env._('Tidak ada produk berlot/serial pada dokumen ini yang cocok dengan kode "%s".', code))
        # nomor yang sudah dipindai pada dokumen ini (lot baru yang belum jadi stock.lot)
        known = self._moves(doc).move_line_ids.filtered(
            lambda l: l.product_id in cands and (l.lot_name == code or l.lot_id.name == code))
        if known and len(known.product_id) == 1:
            return self._apply_product(doc, known.product_id, 1.0, ctx, lot=known[:1].lot_id or None,
                                       lot_name=None if known[:1].lot_id else code)
        lots = env['stock.lot'].search([('name', '=', code), ('product_id', 'in', cands.ids)])
        if len(lots) == 1:
            return self._apply_product(doc, lots.product_id, 1.0, ctx, lot=lots)
        if len(lots) > 1:
            raise UserError(env._('Nomor "%s" dipakai beberapa produk. Pindai produknya dulu.', code))
        if len(cands) > 1:
            raise UserError(env._('Lot "%s" baru, tetapi ada beberapa produk berlot. Pindai produknya dulu.', code))
        if not self._lot_creation_allowed(doc):
            raise UserError(env._('Lot/serial "%s" tidak dikenal dan tipe operasi ini tidak boleh membuat lot baru.', code))
        return self._apply_product(doc, cands, 1.0, ctx, lot_name=code)

    # -- produk (inti)
    @api.model
    def _qty_in(self, product, qty, uom):
        return product.uom_id._compute_quantity(qty, uom) if uom != product.uom_id else qty

    @api.model
    def _line_matches_loc(self, line, ctx):
        loc = ctx.get('location_id')
        if not loc:
            return True
        root = self.env['stock.location'].browse(int(loc))
        return self._loc_ok(line.location_id, root)

    @api.model
    def _choose_line(self, cand):
        """Pilih baris sasaran: dari move yang permintaannya belum terpenuhi (urut), baris belum dipindai dulu;
        bila semua terpenuhi, baris terakhir (kelebihan ditandai peringatan)."""
        by_move = {}
        for line in cand.sorted('id'):
            by_move.setdefault(line.move_id, []).append(line)
        for move, lns in by_move.items():
            picked = sum(l.quantity for l in move.move_line_ids if l.picked)
            if not move or move.uom_id.compare(picked, move.product_uom_qty) < 0:
                unpicked = [l for l in lns if not l.picked]
                return (unpicked or lns[-1:])[0]
        return cand.sorted('id')[-1]

    @api.model
    def _apply_product(self, doc, product, qty, ctx, lot=None, lot_name=None):
        """Tambahkan `qty` (satuan produk) ke dokumen. Mengembalikan hasil dengan line_id."""
        env = self.env
        qty = float(qty or 1.0)
        moves = self._moves(doc).filtered(lambda m: m.state not in ('done', 'cancel'))
        pmoves = moves.filtered(lambda m: m.product_id == product)
        lines = pmoves.move_line_ids
        code = self._code(doc)
        tracking = product.tracking or 'none'
        if not (lot or lot_name) and not self._asks_lot(doc, product):
            tracking = 'none'       # jenis operasinya tidak meminta nomor
        if doc._name == 'mrp.production' and not pmoves:
            raise UserError(env._('"%s" bukan komponen MO ini.', product.display_name))
        if tracking != 'none' and not (lot or lot_name):
            ctx['product_id'] = product.id
            return self._res('need_lot', env._('Pindai nomor %(kind)s untuk "%(p)s".',
                             kind='serial' if tracking == 'serial' else 'lot', p=product.display_name), ctx=ctx)
        if tracking == 'serial' and abs(qty - 1.0) > 1e-9:
            qty = 1.0
        ctx.pop('product_id', None)
        warn = []
        notin = not pmoves
        # produk belum ada di dokumen
        if not pmoves:
            warn.append(env._('Produk tidak ada pada permintaan.'))
            if not env.company.clickerp_barcode_overscan:
                raise UserError(env._('"%s" tidak ada pada permintaan dan penambahan di luar permintaan dinonaktifkan.',
                                      product.display_name))
        # --- tentukan baris sasaran
        target = env['stock.move.line']
        line_qty_uom = qty
        if tracking != 'none':
            same = lines.filtered(lambda l: (lot and l.lot_id == lot) or (lot_name and (l.lot_name == lot_name or l.lot_id.name == lot_name)))
            if same:
                target = same[0]
                if tracking == 'serial' and target.picked and target.quantity >= 1:
                    raise UserError(env._('Serial "%s" sudah dipindai pada dokumen ini.', lot.name if lot else lot_name))
            else:
                free = lines.filtered(lambda l: not l.lot_id and not l.lot_name and self._line_matches_loc(l, ctx))
                free = free.sorted(lambda l: (l.picked, l.id))
                if free:
                    target = free[0]
                    q = self._qty_in(product, qty, target.uom_id)
                    if not target.picked and target.quantity > q:
                        target.quantity = target.quantity - q
                        target = target.copy({'quantity': q, 'picked': True, 'lot_id': lot.id if lot else False,
                                              'lot_name': lot_name or False})
                        res_line = target
                        return self._finish(doc, res_line, ctx, warn, product, notin)
                    vals = {'lot_id': lot.id if lot else False, 'lot_name': False if lot else lot_name,
                            'quantity': q, 'picked': True}
                    target.write(vals)
                    return self._finish(doc, target, ctx, warn, product, notin)
        else:
            cand = lines.filtered(lambda l: self._line_matches_loc(l, ctx))
            if cand:
                target = self._choose_line(cand)
        if target:
            q = self._qty_in(product, qty, target.uom_id)
            if not target.picked:
                target.write({'quantity': q, 'picked': True})
            else:
                target.write({'quantity': target.quantity + q, 'picked': True})
            if ctx.get('location_dest_id') and doc._name != 'mrp.production':
                target.location_dest_id = int(ctx['location_dest_id'])
            return self._finish(doc, target, ctx, warn, product, notin)
        # --- buat baris baru
        if doc._name == 'mrp.production':
            move = pmoves[:1]
            vals = {'move_id': move.id, 'product_id': product.id, 'quantity': qty, 'picked': True,
                    'uom_id': product.uom_id.id, 'location_id': move.location_id.id,
                    'location_dest_id': move.location_dest_id.id}
        else:
            picks = self._pickings(doc)
            pick = (pmoves.picking_id or picks)[:1]
            src = int(ctx['location_id']) if ctx.get('location_id') else pick.location_id.id
            dst = int(ctx['location_dest_id']) if ctx.get('location_dest_id') else pick.location_dest_id.id
            vals = {'picking_id': pick.id, 'product_id': product.id, 'quantity': qty, 'picked': True,
                    'uom_id': product.uom_id.id, 'location_id': src, 'location_dest_id': dst,
                    'company_id': pick.company_id.id}
            if pmoves:
                vals['move_id'] = pmoves[:1].id
        if tracking != 'none':
            vals.update({'lot_id': lot.id if lot else False, 'lot_name': False if lot else lot_name})
        new_line = env['stock.move.line'].create(vals)
        return self._finish(doc, new_line, ctx, warn, product, notin)

    @api.model
    def _finish(self, doc, line, ctx, warn, product, notin=False):
        """Periksa kelebihan jumlah dan susun pesan hasil."""
        env = self.env
        move = line.move_id
        status = 'warning' if notin else 'ok'
        if move:
            picked = sum(l.quantity for l in move.move_line_ids if l.picked)
            if move.product_uom_qty and move.uom_id.compare(picked, move.product_uom_qty) > 0 and doc._name != 'mrp.production':
                if not env.company.clickerp_barcode_overscan:
                    raise UserError(env._('Jumlah "%(p)s" melebihi permintaan (%(d)s).',
                                          p=product.display_name, d=move.product_uom_qty))
                warn.append(env._('Melebihi permintaan (%(a)s dari %(b)s).', a=picked, b=move.product_uom_qty))
                status = 'warning'
            elif move.product_uom_qty:
                warn.append(env._('%(a)s / %(b)s', a=picked, b=move.product_uom_qty))
        lot_txt = (' [%s]' % (line.lot_id.name or line.lot_name)) if (line.lot_id or line.lot_name) else ''
        msg = '%s%s +%s' % (product.display_name, lot_txt, line.quantity if line.picked else 0)
        msg = env._('%(p)s%(l)s: %(w)s', p=product.display_name, l=lot_txt, w=' '.join(warn)) if warn else msg
        return self._res(status, msg, ctx=ctx, line_id=line.id)

    # -- paket
    @api.model
    def _apply_package(self, doc, pack, ctx):
        env = self.env
        quants = pack.contained_quant_ids if 'contained_quant_ids' in pack._fields else pack.quant_ids
        code = self._code(doc)
        if quants and code in ('outgoing', 'internal', 'mrp') and doc._name != 'mrp.production':
            added = 0
            for quant in quants:
                if quant.quantity <= 0:
                    continue
                res = self._apply_product(doc, quant.product_id, quant.quantity, ctx,
                                          lot=quant.lot_id or None)
                line = env['stock.move.line'].browse(res.get('line_id'))
                if line:
                    line.write({'package_id': pack.id, 'result_package_id': pack.id})
                added += 1
            ctx.pop('product_id', None)
            return self._res('ok', env._('Paket %(n)s: %(c)s baris ditambahkan.', n=pack.name, c=added), ctx=ctx)
        # paket kosong/baru -> jadi paket tujuan bagi baris terpindai yang belum berpaket
        lines = self._moves(doc).move_line_ids.filtered(
            lambda l: l.picked and not l.result_package_id and l.state not in ('done', 'cancel'))
        if not lines:
            raise UserError(env._('Belum ada barang terpindai untuk dimasukkan ke paket %s.', pack.name))
        lines.write({'result_package_id': pack.id})
        return self._res('ok', env._('%(c)s baris dimasukkan ke paket %(n)s.', c=len(lines), n=pack.name), ctx=ctx)

    @api.model
    def put_in_pack(self, model, res_id, ctx=None):
        """Masukkan semua baris terpindai ke satu paket baru ("Put in Pack")."""
        self._check_access()
        doc = self._container(model, res_id)
        ctx = dict(ctx or {})
        picks = self._pickings(doc)
        if len(picks) != 1:
            raise UserError(self.env._('Fitur paket tersedia untuk satu operasi.'))
        kwargs = {}
        if ctx.get('package_type_id'):
            kwargs['package_type_id'] = int(ctx['package_type_id'])
        with self.env.cr.savepoint():
            res = picks.action_put_in_pack(**kwargs)
        if isinstance(res, dict):
            return self._res('warning', self.env._('Perlu detail paket; selesaikan di form operasi.'),
                             redirect={'type': 'form', 'model': picks._name, 'id': picks.id}, ctx=ctx,
                             data=self._data(doc))
        ctx.pop('package_type_id', None)
        return self._res('ok', self.env._('Barang terpindai dimasukkan ke paket.'), ctx=ctx, data=self._data(doc))

    # ------------------------------------------------------------ edit baris
    @api.model
    def update_line(self, model, res_id, line_id, vals):
        self._check_access()
        doc = self._container(model, res_id)
        line = self.env['stock.move.line'].browse(int(line_id)).exists()
        if not line or line not in self._moves(doc).move_line_ids:
            raise UserError(self.env._('Baris bukan bagian dari dokumen ini.'))
        if not self._editable(doc):
            raise UserError(self.env._('Dokumen sudah selesai atau dibatalkan.'))
        clean = {k: v for k, v in (vals or {}).items() if k in LINE_EDITABLE}
        if 'quantity' in clean:
            q = float(clean['quantity'] or 0)
            if q < 0:
                raise UserError(self.env._('Jumlah tidak boleh negatif.'))
            if line.product_id.tracking == 'serial' and q > 1:
                raise UserError(self.env._('Nomor serial hanya boleh berjumlah 1.'))
            clean['quantity'] = q
            clean.setdefault('picked', q > 0)
        for key in ('location_id', 'location_dest_id', 'result_package_id', 'lot_id'):
            if key in clean:
                clean[key] = int(clean[key]) if clean[key] else False
        with self.env.cr.savepoint():
            line.write(clean)
        return self._res('ok', self.env._('Baris diperbarui.'), data=self._data(doc))

    @api.model
    def delete_line(self, model, res_id, line_id):
        self._check_access()
        doc = self._container(model, res_id)
        line = self.env['stock.move.line'].browse(int(line_id)).exists()
        if line and line in self._moves(doc).move_line_ids and self._editable(doc):
            line.unlink()
        return self._res('ok', self.env._('Baris dihapus.'), data=self._data(doc))

    @api.model
    def add_product(self, model, res_id, product_id, qty=1.0, lot_name=None, ctx=None):
        """Tambah produk tanpa pemindaian (pilih dari daftar)."""
        self._check_access()
        doc = self._container(model, res_id)
        product = self.env['product.product'].browse(int(product_id)).exists()
        if not product:
            raise UserError(self.env._('Produk tidak ditemukan.'))
        ctx = dict(ctx or {})
        try:
            with self.env.cr.savepoint():
                lot = self.env['stock.lot'].search([('name', '=', lot_name), ('product_id', '=', product.id)], limit=1) if lot_name else None
                res = self._apply_product(doc, product, qty, ctx, lot=lot or None,
                                          lot_name=None if lot else (lot_name or None))
        except (UserError, ValidationError) as exc:
            res = self._res('error', exc.args[0], ctx=ctx)
        res['data'] = self._data(doc)
        return res

    @api.model
    def search_products(self, query, limit=15):
        self._check_access()
        if not query:
            return []
        prods = self.env['product.product'].search(
            ['|', '|', ('name', 'ilike', query), ('default_code', 'ilike', query), ('barcode', 'ilike', query),
             ('type', '!=', 'service')], limit=int(limit))
        return [self._ser_product(p) for p in prods]

    # --------------------------------------------------------------- validasi
    @api.model
    def validate(self, model, res_id, backorder=None):
        """Validasi dokumen. `backorder`: None (tanya bila perlu) | 'create' | 'no'."""
        self._check_access()
        doc = self._container(model, res_id)
        env = self.env
        if doc._name == 'mrp.production':
            if doc.state == 'done':
                raise UserError(env._('MO sudah selesai.'))
            if not doc.qty_producing:
                doc.qty_producing = doc.product_qty
            return self._after_validate(doc, self.env['stock.picking'], doc.button_mark_done())
        picks = self._pickings(doc).filtered(lambda p: p.state not in ('done', 'cancel'))
        if not picks:
            raise UserError(env._('Tidak ada operasi yang dapat divalidasi.'))
        ctx = {}
        if backorder == 'create':
            ctx['skip_backorder'] = True
        elif backorder == 'no':
            ctx.update(skip_backorder=True, picking_ids_not_to_backorder=picks.ids)
        elif backorder not in (None, False):
            raise UserError(env._('Pilihan backorder tidak dikenal.'))
        with env.cr.savepoint():
            # batch: yang belum dipindai sama sekali tidak ikut tercatat diterima
            res = doc.with_context(**ctx).action_done() if doc._name == 'stock.picking.batch' else picks.with_context(**ctx).button_validate()
        done = picks.filtered(lambda p: p.state == 'done')
        return self._after_validate(doc, done or picks, res)

    @api.model
    def _after_validate(self, doc, picks, res):
        """Hasil validasi untuk layar pindai. Modul lain menambahkan jendelanya sendiri di sini supaya petugas tidak perlu pindah layar."""
        env = self.env
        if doc._name == 'mrp.production':
            if isinstance(res, dict):
                return self._res('warning', env._('MO butuh keputusan tambahan (mis. sisa/backorder); selesaikan di form MO.'),
                                 redirect={'type': 'form', 'model': doc._name, 'id': doc.id}, data=self._data(doc))
            return self._res('ok', env._('%s diselesaikan.', doc.name), done=True, data=self._data(doc))
        if isinstance(res, dict):
            wiz = res.get('res_model')
            if wiz == 'stock.backorder.confirmation':
                return self._res('backorder', env._('Sebagian barang belum lengkap. Buat backorder untuk sisanya?'),
                                 data=self._data(doc))
            if res.get('target') == 'new':
                # Jendela pertanyaan dibuka di atas layar pindai. Kalimatnya boleh dititipkan modul pemiliknya lewat `scan_message`.
                return self._res('warning', (res.get('context') or {}).get('scan_message') or env._('Jawab dulu pertanyaannya: %s.', res.get('name') or '?'),
                                 action=res, data=self._data(doc))
            return self._res('warning', env._('Validasi butuh langkah tambahan (%s); selesaikan di form operasi.', res.get('name') or '?'),
                             redirect={'type': 'form', 'model': picks[:1]._name, 'id': picks[:1].id}, data=self._data(doc))
        doc.invalidate_recordset()
        back = picks.backorder_ids
        msg = env._('%s divalidasi.', ', '.join(picks.mapped('name')))
        if back:
            msg += ' ' + env._('Backorder: %s.', ', '.join(back.mapped('name')))
        return self._res('ok', msg, done=True, backorders=back.mapped('name'), data=self._data(doc))

    @api.model
    def cancel(self, model, res_id):
        self._check_access()
        doc = self._container(model, res_id)
        picks = self._pickings(doc).filtered(lambda p: p.state not in ('done', 'cancel'))
        if not picks:
            raise UserError(self.env._('Tidak ada operasi yang dapat dibatalkan.'))
        picks.action_cancel()
        return self._res('ok', self.env._('Operasi dibatalkan.'), done=True, data=self._data(doc))

    # ------------------------------------------------------------- hitung stok
    @api.model
    def _count_rows(self, location=None):
        env = self.env
        domain = [('inventory_quantity_set', '=', True), ('company_id', 'in', env.companies.ids)]
        if location:
            domain.append(('location_id', '=', location.id))
        quants = env['stock.quant'].with_context(inventory_mode=True).search(domain, order='write_date desc, id desc', limit=200)
        return [{
            'id': q.id, 'product': self._ser_product(q.product_id), 'location': self._ser_loc(q.location_id),
            'lot': q.lot_id.name or '', 'package': q.package_id.name or '',
            'counted': q.inventory_quantity, 'expected': q.quantity, 'diff': q.inventory_diff_quantity,
            'by': self.env._('Anda') if q.counted_by_id == self.env.user else q.sudo().counted_by_id.name or '',
        } for q in quants]

    @api.model
    def count_get(self, location_id=False):
        self._check_access()
        loc = self.env['stock.location'].browse(int(location_id)).exists() if location_id else None
        return {'rows': self._count_rows(loc), 'location': self._ser_loc(loc) if loc else False}

    @api.model
    def _default_count_location(self):
        wh = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
        return wh.lot_stock_id

    @api.model
    def count_scan(self, barcode, ctx=None):
        """Satu pindaian pada hitung stok: lokasi -> set lokasi; produk (+lot) -> tambah hitungan."""
        self._check_access()
        env = self.env
        ctx = dict(ctx or {})
        code = (barcode or '').strip()
        try:
            if not code:
                raise UserError(env._('Kode kosong.'))
            with env.cr.savepoint():
                res = self._count_scan(code, ctx)
        except (UserError, ValidationError, AccessError) as exc:
            res = self._res('error', exc.args[0] if exc.args else str(exc), ctx=ctx)
        res.setdefault('ctx', ctx)
        loc = env['stock.location'].browse(int(res['ctx']['location_id'])) if res['ctx'].get('location_id') else None
        res['rows'] = self._count_rows(loc)
        self._log(code, res.get('kind', 'count'), res)
        return res

    @api.model
    def count_paste(self, text, ctx=None):
        """Daftar kode sekaligus: satu kode per baris, boleh diikuti jumlah (dipisah tab, titik koma, koma, atau spasi).
        Baris yang bermasalah dilewati dan dilaporkan; baris lain tetap dihitung."""
        self._check_access()
        env = self.env
        ctx = dict(ctx or {})
        counted, problems = 0, []
        lines = [ln.strip() for ln in (text or '').splitlines() if ln.strip()]
        if len(lines) > PASTE_LIMIT:
            raise UserError(env._('Maksimal %s baris sekali tempel.', PASTE_LIMIT))
        waiting = None      # produk berlot yang menunggu nomor lotnya
        retry = []          # baris asli yang gagal, didahului kode lokasinya, supaya bisa dikirim ulang
        Location = env['stock.location']

        def fail(line, code, message, location_id):
            problems.append({'code': code, 'message': message})
            place = Location.browse(location_id).barcode if location_id else False
            if place and (not retry or retry[-1][0] != place):
                retry.append((place, place))
            retry.append((place, line))
        for line in lines:
            m = PASTE_LINE.match(line)
            code, times = line, None
            if m and self.resolve(line)['type'] == 'unknown':
                code, times = m.group(1), to_number(m.group(2))
            # jumlah pada baris produk berlot hanya untuk nomor lot di bawahnya, bukan untuk barang lain
            inherited = waiting['times'] if waiting and self.resolve(code)['type'] in ('lot', 'unknown') else 1.0
            before = dict(ctx)
            try:
                with env.cr.savepoint():
                    res = self._count_scan(code, ctx, times if times is not None else inherited)
            except (UserError, ValidationError, AccessError) as exc:
                ctx = before
                res = self._res('error', exc.args[0] if exc.args else str(exc))
            # produk berlot yang barisnya tidak diikuti nomor lot tidak boleh hilang diam-diam
            if waiting and (res['status'] == 'need_lot' or ctx.get('product_id') != before.get('product_id')):
                if res.get('quant_id') and env['stock.quant'].browse(res['quant_id']).product_id.id == before.get('product_id'):
                    waiting = None
                else:
                    fail(waiting['line'], waiting['code'], waiting['message'], before.get('location_id'))
                    waiting = None
            if res['status'] == 'need_lot':
                waiting = {'line': line, 'code': code, 'message': res['message'], 'times': times if times is not None else 1.0}
            elif res['status'] != 'ok':
                if waiting:     # lot yang gagal dilaporkan bersama produknya
                    fail(waiting['line'], waiting['code'], waiting['message'], ctx.get('location_id'))
                    waiting = None
                    ctx.pop('product_id', None)
                fail(line, code, res['message'], ctx.get('location_id'))
            elif res.get('quant_id'):
                counted += 1
            self._log(code, res.get('kind', 'count'), res)
        if waiting:
            fail(waiting['line'], waiting['code'], waiting['message'], ctx.get('location_id'))
        ctx.pop('product_id', None)
        loc = env['stock.location'].browse(int(ctx['location_id'])) if ctx.get('location_id') else None
        return self._res('warning' if problems else 'ok', env._('%(ok)s baris dihitung, %(bad)s perlu dicek.', ok=counted, bad=len(problems)),
                         ctx=ctx, counted=counted, problems=problems, retry='\n'.join(ln for _place, ln in retry), rows=self._count_rows(loc))

    @api.model
    def _count_scan(self, code, ctx, times=1.0):
        env = self.env
        rs = self.resolve(code)
        kind = rs['type']
        if kind == 'command':
            return self._res('ok', env._('Gunakan tombol Terapkan/Batal pada layar.'), ctx=ctx, kind='command')
        lot_name = None
        qty = 1.0
        if kind == 'gs1':
            items = {it['name'] or it['ai']: it for it in rs['items']}
            lot_name = (items.get('lot') or items.get('serial') or {}).get('value')
            qty = rs.get('product_factor', 1.0) * (items['qty']['value'] if items.get('qty') else 1)
            if items.get('serial'):
                qty = 1.0
            if not rs.get('product'):
                raise UserError(env._('GS1: produk tidak ditemukan.'))
            product = env['product.product'].browse(rs['product']['id'])
        elif kind == 'product':
            product = env['product.product'].browse(rs['product']['id'])
            qty = rs['factor']
        elif kind == 'location':
            loc = env['stock.location'].browse(rs['location']['id'])
            if loc.usage == 'view':
                raise UserError(env._('Lokasi bertipe tampilan tidak dapat dihitung.'))
            ctx['location_id'] = loc.id
            ctx.pop('product_id', None)
            return self._res('ok', env._('Lokasi hitung: %s', loc.display_name), ctx=ctx, kind='location')
        elif kind == 'lot' or (kind == 'unknown' and ctx.get('product_id')):
            product = env['product.product'].browse(int(ctx['product_id'])) if ctx.get('product_id') else \
                env['product.product'].browse(rs['lots'][0]['product']['id'])
            if kind == 'lot' and ctx.get('product_id') is None and len(rs['lots']) > 1:
                raise UserError(env._('Nomor lot dipakai beberapa produk; pindai produknya dulu.'))
            lot_name = code
        else:
            return self._res('unknown', env._('Kode "%s" tidak dikenal.', code), ctx=ctx, kind=kind)
        if product.type != 'consu' or not product.is_storable:
            raise UserError(env._('"%s" bukan produk yang dilacak stoknya.', product.display_name))
        place = env['stock.location'].browse(int(ctx['location_id'])) if ctx.get('location_id') else self._default_count_location()
        if not lot_name and self._count_asks_lot(product, place):
            ctx['product_id'] = product.id
            return self._res('need_lot', env._('Pindai nomor %s untuk "%s".',
                             'serial' if product.tracking == 'serial' else 'lot', product.display_name), ctx=ctx, kind='product')
        ctx.pop('product_id', None)
        qty *= times
        if product.tracking == 'serial' and lot_name:
            if times != 1:
                raise UserError(env._('Serial "%s" hanya bisa dihitung satu kali.', lot_name))
            qty = 1.0
        loc = env['stock.location'].browse(int(ctx['location_id'])) if ctx.get('location_id') else self._default_count_location()
        if not loc:
            raise UserError(env._('Pindai lokasi terlebih dahulu.'))
        ctx['location_id'] = loc.id
        lot = env['stock.lot']
        if lot_name:
            lot = env['stock.lot'].search([('name', '=', lot_name), ('product_id', '=', product.id)], limit=1)
            if not lot:
                lot = env['stock.lot'].create({'name': lot_name, 'product_id': product.id,
                                               'company_id': env.company.id})
        Quant = env['stock.quant'].with_context(inventory_mode=True)
        quant = Quant.search([('product_id', '=', product.id), ('location_id', '=', loc.id), ('lot_id', '=', lot.id or False),
                              ('package_id', '=', False), ('company_id', '=', env.company.id)], limit=1)
        if quant:
            if product.tracking == 'serial' and lot and quant.inventory_quantity_set and quant.inventory_quantity >= 1:
                raise UserError(env._('Serial "%s" sudah dihitung.', lot.name))
            quant.inventory_quantity = (quant.inventory_quantity if quant.inventory_quantity_set else 0.0) + qty
            quant.inventory_quantity_set = True
        else:
            quant = Quant.create({'product_id': product.id, 'location_id': loc.id, 'lot_id': lot.id or False,
                                  'inventory_quantity': qty})
            quant.inventory_quantity_set = True
        return self._res('ok', env._('%(p)s: terhitung %(q)s', p=product.display_name, q=quant.inventory_quantity),
                         ctx=ctx, kind='product', quant_id=quant.id)

    @api.model
    def count_set(self, quant_id, qty):
        self._check_access()
        quant = self.env['stock.quant'].with_context(inventory_mode=True).browse(int(quant_id)).exists()
        if not quant:
            raise UserError(self.env._('Data hitungan tidak ditemukan.'))
        if float(qty) < 0:
            raise UserError(self.env._('Jumlah tidak boleh negatif.'))
        quant.inventory_quantity = float(qty)
        quant.inventory_quantity_set = True
        return self._res('ok', self.env._('Jumlah hitungan diperbarui.'), rows=self._count_rows())

    @api.model
    def count_discard(self, quant_ids):
        self._check_access()
        quants = self.env['stock.quant'].with_context(inventory_mode=True).browse([int(i) for i in quant_ids]).exists()
        others = quants._not_mine()
        (quants - others).action_clear_inventory_quantity()
        if others:
            names = ', '.join(others.sudo().counted_by_id.mapped('name'))
            return self._res('warning', self.env._('Hitungan Anda dibuang. %(n)s hitungan milik %(who)s tetap disimpan.', n=len(others), who=names) if quants - others else
                             self.env._('Tidak ada yang dibuang: semua hitungan ini milik %s.', names), rows=self._count_rows())
        return self._res('ok', self.env._('Hitungan dibuang.'), rows=self._count_rows())

    @api.model
    def count_apply(self, quant_ids):
        """Terapkan hitungan menjadi penyesuaian inventaris. Khusus manajer Barcode."""
        self._check_access(manager=True)
        env = self.env
        quants = env['stock.quant'].with_context(inventory_mode=True).browse([int(i) for i in quant_ids]).exists()
        quants = quants.filtered(lambda q: q.company_id in env.companies and q.inventory_quantity_set)
        if not quants:
            raise UserError(env._('Tidak ada hitungan yang dapat diterapkan.'))
        with env.cr.savepoint():
            res = quants.sudo().with_context(inventory_mode=True, inventory_name=env._('Hitung stok Barcode')).action_apply_inventory()
        if isinstance(res, dict):
            return self._res('warning', env._('Ada konflik jumlah (stok berubah sejak dihitung). Perbarui hitungan.'),
                             rows=self._count_rows())
        return self._res('ok', env._('%s hitungan diterapkan.', len(quants)), rows=self._count_rows())

    # ------------------------------------------------------------------- cetak
    @api.model
    def search_records(self, kind, query='', limit=20):
        self._check_access()
        if kind not in PRINT_KINDS:
            raise UserError(self.env._('Jenis cetak tidak dikenal.'))
        model = PRINT_KINDS[kind][0]
        domain = []
        if query:
            if kind == 'product':
                domain = ['|', '|', ('name', 'ilike', query), ('default_code', 'ilike', query), ('barcode', 'ilike', query)]
            elif kind == 'location':
                domain = ['|', ('complete_name', 'ilike', query), ('barcode', 'ilike', query)]
            elif kind == 'lot':
                domain = [('name', 'ilike', query)]
            else:
                domain = [('name', 'ilike', query)]
        if kind == 'location':
            domain.append(('usage', '!=', 'view'))
        recs = self.env[model].search(domain, limit=min(int(limit), 80))
        return [{'id': r.id, 'name': r.display_name,
                 'barcode': (r.barcode if 'barcode' in r._fields else r.name) or ''} for r in recs]

    @api.model
    def print_action(self, kind, ids):
        self._check_access()
        if kind not in PRINT_KINDS:
            raise UserError(self.env._('Jenis cetak tidak dikenal.'))
        model, xmlid = PRINT_KINDS[kind]
        recs = self.env[model].browse([int(i) for i in ids]).exists()
        recs.check_access('read')
        if not recs:
            raise UserError(self.env._('Pilih minimal satu rekaman.'))
        return self.env.ref(xmlid).with_context(discard_logo_check=True).report_action(recs)
