import base64

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError, AccessError


class MrpWorkcenterProductivity(models.Model):
    _inherit = 'mrp.workcenter.productivity'

    employee_id = fields.Many2one('hr.employee', 'Operator', index='btree_not_null')


class MrpRoutingWorkcenter(models.Model):
    _inherit = 'mrp.routing.workcenter'

    step_ids = fields.One2many('clickerp.mrp.step', 'operation_id', 'Instruksi Kerja', copy=True)
    step_count = fields.Integer(compute='_compute_step_count')

    @api.depends('step_ids')
    def _compute_step_count(self):
        for op in self:
            op.step_count = len(op.step_ids)


class MrpWorkorder(models.Model):
    _inherit = 'mrp.workorder'

    step_result_ids = fields.One2many('clickerp.mrp.step.result', 'workorder_id', 'Hasil Langkah')
    steps_total = fields.Integer(compute='_compute_steps_progress')
    steps_done = fields.Integer(compute='_compute_steps_progress')
    blocked_reason = fields.Char('Alasan Hambatan', copy=False)

    @api.depends('step_result_ids.state', 'operation_id.step_ids')
    def _compute_steps_progress(self):
        for wo in self:
            steps = wo.operation_id.step_ids
            results = wo.step_result_ids
            wo.steps_total = len(steps) if not results else len(results)
            wo.steps_done = len(results.filtered(lambda r: r.state in ('done', 'skipped')))

    # ---------- dukungan layar Shop Floor ----------
    def _sf_ensure_steps(self):
        for wo in self:
            have = wo.step_result_ids.step_id
            missing = wo.operation_id.step_ids - have
            if missing:
                self.env['clickerp.mrp.step.result'].create(
                    [{'workorder_id': wo.id, 'step_id': s.id, 'sequence': s.sequence} for s in missing])

    def _sf_open_entry(self):
        self.ensure_one()
        return self.time_ids.filtered(lambda t: not t.date_end)

    def _sf_card(self):
        self.ensure_one()
        open_entries = self._sf_open_entry()
        working = open_entries.filtered(lambda t: t.loss_id.loss_type == 'productive')
        return {
            'id': self.id,
            'name': self.name,
            'mo': self.production_id.name,
            'mo_id': self.production_id.id,
            'operation_id': self.operation_id.id,
            'product': self.product_id.display_name,
            'uom': self.uom_id.name,
            'qty_production': self.qty_production,
            'qty_produced': self.qty_produced,
            'qty_producing': self.qty_producing,
            'qty_remaining': self.qty_remaining,
            'state': self.state,
            'workcenter_id': self.workcenter_id.id,
            'workcenter': self.workcenter_id.name,
            'date_start': fields.Datetime.to_string(self.date_start) if self.date_start else False,
            'duration_expected': self.duration_expected,
            'duration': self.duration,
            'is_working': bool(working),
            'timer_start': fields.Datetime.to_string(working[0].date_start) if working else False,
            'operators': working.employee_id.mapped('name'),
            'steps_total': self.steps_total or len(self.operation_id.step_ids),
            'steps_done': self.steps_done,
            'availability': self.production_availability,
            'priority': self.priority,
            'blocked_reason': self.blocked_reason or '',
            'blocked_by': self.blocked_by_workorder_ids.filtered(lambda w: w.state not in ('done', 'cancel')).mapped('name'),
        }

    @api.model
    def sf_load(self, workcenter_ids=None):
        domain = [('state', 'in', ('ready', 'progress', 'blocked')), ('production_state', 'in', ('confirmed', 'progress', 'to_close'))]
        if workcenter_ids:
            domain.append(('workcenter_id', 'in', workcenter_ids))
        orders = self.search(domain, order='priority desc, date_start, id', limit=300)
        wcs = self.env['mrp.workcenter'].search([])
        return {
            'workcenters': [{
                'id': w.id, 'name': w.name, 'state': w.working_state,
                'count': w.workorder_ready_count + w.workorder_progress_count,
            } for w in wcs],
            'cards': [o._sf_card() for o in orders],
        }

    @api.model
    def sf_capabilities(self):
        return {'maintenance': True, 'quality': False}

    @api.model
    def sf_board(self, employee_id=False, search='', only_ready=False):
        """Satu panggilan untuk seluruh layar: work center, kartu WO (lengkap dengan langkah), dan ringkasan MO."""
        MO = self.env['mrp.production']
        mo_domain = [('state', 'in', ('confirmed', 'progress', 'to_close')), ('workorder_ids', '!=', False)]
        if only_ready:
            mo_domain.append(('reservation_state', '=', 'assigned'))
        if search:
            mo_domain += ['|', '|', '|', ('name', 'ilike', search), ('product_id.display_name', 'ilike', search),
                          ('product_id.barcode', '=', search), ('workorder_ids.barcode', '=', search)]
        mos = MO.search(mo_domain, order='priority desc, date_start, id', limit=100)
        orders = self.search([('production_id', 'in', mos.ids), ('state', 'in', ('ready', 'progress', 'blocked'))],
                             order='priority desc, date_start, id')
        mine = self.browse()
        if employee_id:
            mine = self.search([('state', 'in', ('ready', 'progress', 'blocked')),
                                ('time_ids.employee_id', '=', employee_id)])
        for wo in orders | mine:
            if wo.state in ('ready', 'progress'):
                wo._sf_ensure_steps()
        cards = []
        for wo in orders | mine:
            c = wo._sf_card()
            c['steps'] = [r._sf_payload() for r in wo.step_result_ids.sorted('sequence')]
            c['mine'] = wo in mine
            c['board'] = wo in orders
            c['components'] = wo._sf_components()
            cards.append(c)
        overview = []
        for mo in mos:
            wos = mo.workorder_ids.sorted(lambda w: (w.sequence, w.id))
            overview.append({
                'id': mo.id, 'name': mo.name, 'product': mo.product_id.display_name,
                'qty': mo.product_qty, 'uom': mo.uom_id.name, 'state': mo.state,
                'availability': mo.reservation_state, 'priority': mo.priority,
                'workorders': [{'id': w.id, 'name': w.name, 'state': w.state,
                                'workcenter_id': w.workcenter_id.id, 'workcenter': w.workcenter_id.name} for w in wos],
                'can_close': all(w.state in ('done', 'cancel') for w in wos) and mo.state in ('progress', 'to_close'),
                'tracking': mo.product_id.tracking or '',
                'lots': mo.lot_producing_ids.mapped('name'),
                'qty_producing': mo.qty_producing,
                'workcenter_default': wos[:1].workcenter_id.id,
            })
        wcs = self.env['mrp.workcenter'].search([])
        return {
            'workcenters': [{
                'id': w.id, 'name': w.name, 'state': w.working_state, 'barcode': w.barcode or '',
                'count': w.workorder_ready_count,
            } for w in wcs],
            'cards': cards,
            'overview': overview,
            'capabilities': self.sf_capabilities(),
        }

    def _sf_components(self):
        self.ensure_one()
        moves = self.move_raw_ids or self.production_id.move_raw_ids
        return [{
            'id': m.id, 'product': m.product_id.display_name, 'qty': m.product_uom_qty, 'uom': m.uom_id.name,
            'picked': m.quantity if m.picked else 0.0, 'tracking': m.has_tracking or '',
            'lots': m.move_line_ids.lot_id.mapped('name'),
            'recorded': [{'lot': lot.name, 'qty': m._sf_sum(lines)} for lot, lines in m._sf_recorded_lines().grouped('lot_id').items()],
            'reserved': (m.move_line_ids - m._sf_recorded_lines()).lot_id.mapped('name'),
            'need': m._sf_need(), 'open': max(m._sf_need() - m._sf_sum(m._sf_recorded_lines()), 0),
        } for m in moves.filtered(lambda m: m.state != 'cancel')]

    @api.model
    def sf_products(self, query='', limit=15):
        domain = [('type', '=', 'consu')]
        if query:
            domain += ['|', ('display_name', 'ilike', query), ('barcode', '=', query)]
        return [{'id': p.id, 'name': p.display_name, 'uom': p.uom_id.name}
                for p in self.env['product.product'].search(domain, limit=limit)]

    @api.model
    def sf_workcenters(self):
        return [{'id': w.id, 'name': w.name} for w in self.env['mrp.workcenter'].search([])]

    def _sf_check_open(self):
        self.ensure_one()
        if self.production_id.state in ('done', 'cancel'):
            raise UserError(self.env._('Pesanan produksi %s sudah selesai/dibatalkan.', self.production_id.name))

    def sf_add_component(self, product_id, qty):
        self.ensure_one()
        self._sf_check_open()
        product = self.env['product.product'].browse(product_id).exists()
        if not product or qty <= 0:
            raise UserError(self.env._('Pilih produk dan isi jumlah lebih dari nol.'))
        mo = self.production_id
        vals = mo._get_move_raw_values(product, qty, product.uom_id, operation_id=self.operation_id.id or False)
        vals['workorder_id'] = self.id
        move = self.env['stock.move'].create(vals)
        move._action_confirm()
        mo.message_post(body=self.env._('Komponen ditambahkan dari Shop Floor: %(p)s × %(q)s', p=product.display_name, q=qty))
        return move.id

    def sf_add_byproduct(self, product_id, qty):
        self.ensure_one()
        self._sf_check_open()
        product = self.env['product.product'].browse(product_id).exists()
        if not product or qty <= 0:
            raise UserError(self.env._('Pilih produk dan isi jumlah lebih dari nol.'))
        if product == self.product_id:
            raise UserError(self.env._('By-product tidak boleh sama dengan produk jadi.'))
        mo = self.production_id
        vals = mo._get_move_finished_values(product.id, qty, product.uom_id.id, operation_id=self.operation_id.id or False)
        move = self.env['stock.move'].create(vals)
        move._action_confirm()
        mo.message_post(body=self.env._('By-product ditambahkan dari Shop Floor: %(p)s × %(q)s', p=product.display_name, q=qty))
        return move.id

    def sf_modify_routing(self, workcenter_id=False, duration_expected=0.0):
        """Ubah rute work order: pindah work center dan/atau durasi yang diharapkan (menit)."""
        self.ensure_one()
        if self.state not in ('ready', 'blocked'):
            raise UserError(self.env._('Rute hanya bisa diubah untuk work order yang belum dimulai.'))
        wc = self.env['mrp.workcenter'].browse(workcenter_id).exists() if workcenter_id else self.workcenter_id
        new_duration = duration_expected if duration_expected and duration_expected > 0 else False
        if wc == self.workcenter_id and not new_duration:
            return self.id
        old = self.workcenter_id.name
        if wc != self.workcenter_id:
            if self.leave_id:
                self.leave_id.write({'calendar_id': wc.resource_calendar_id.id, 'resource_id': wc.resource_id.id})
            self.write({'workcenter_id': wc.id})   # menghitung ulang durasi bawaan
        if new_duration:
            self.write({'duration_expected': new_duration})   # durasi pilihan operator menang
        if self.date_start:
            self.write({'date_finished': self._calculate_date_finished(self.date_start)})
        self.production_id.message_post(body=self.env._(
            'Rute %(wo)s diubah dari Shop Floor: %(old)s → %(new)s', wo=self.name, old=old, new=wc.name))
        return self.id

    def _sf_tracked_move(self, move_id):
        self.ensure_one()
        self._sf_check_open()
        move = self.env['stock.move'].browse(move_id).exists()
        if not move or move.raw_material_production_id != self.production_id:
            raise UserError(self.env._('Komponen bukan bagian dari pesanan produksi ini.'))
        if move.has_tracking not in ('lot', 'serial'):
            raise UserError(self.env._('Komponen ini tidak dilacak per lot/serial.'))
        return move

    def _sf_may_create_number(self):
        """Nomor komponen baru: Manajer Produksi, atau siapa pun bila tipe operasinya mengizinkan nomor baru untuk komponen."""
        return self.env.user.has_group('mrp.group_mrp_manager') or self.production_id.picking_type_id.use_create_components_lots

    def sf_register_component(self, move_id, lot_name, qty, reason=''):
        """Catat nomor yang benar-benar dipasang. Nomor itu menggantikan yang dipesankan, dan jumlahnya ditetapkan, bukan ditambahkan.

        Nomor yang tidak ada di stok tidak dicatat: hasilnya memuat `rejected`, nomor tersedia yang mirip, dan apakah pengguna ini boleh membuatnya
        dengan menulis `reason`.
        """
        move = self._sf_tracked_move(move_id)
        name, reason = (lot_name or '').strip(), (reason or '').strip()
        if not name:
            raise UserError(self.env._('Nomor lot/serial kosong.'))
        if move.has_tracking == 'serial' and qty != 1:
            raise UserError(self.env._('Nomor serial hanya boleh berjumlah 1.'))
        if qty <= 0:
            raise UserError(self.env._('Jumlah harus lebih dari nol.'))
        lot = self.env['stock.lot'].search([('name', '=', name), ('product_id', '=', move.product_id.id), ('company_id', 'in', (self.company_id.id, False))], limit=1)
        recorded = move._sf_recorded_lines()
        own = recorded.filtered(lambda l: lot and l.lot_id == lot)
        others = move._sf_sum(recorded - own)
        need = move._sf_need()
        if move.uom_id.compare(others + qty, need) > 0:
            raise UserError(self.env._(
                '%(p)s hanya perlu %(need)g %(uom)s dan sudah tercatat %(have)g: %(lots)s. Bila ada yang keliru, lepas dulu nomornya. '
                'Bila memang memakai lebih banyak, pakai Tambah Komponen.',
                p=move.product_id.display_name, need=need, uom=move.uom_id.name, have=others, lots=', '.join((recorded - own).lot_id.mapped('name')) or '-'))
        if own and not move.uom_id.compare(move._sf_sum(own), qty):
            return {'warning': ''}    # sudah tercatat persis begini
        objection, creatable = move._sf_objection(name, lot, qty)
        may = creatable and self._sf_may_create_number()
        if objection and not (may and reason):
            return {'rejected': objection, 'similar': move._sf_similar(name), 'can_create': bool(may), 'ask_manager': creatable and not may}
        unnumbered = not objection and move.product_id.is_storable and not (lot and move._sf_quants(lot))
        before = move.move_line_ids.lot_id
        lot = lot or lot.create({'name': name, 'product_id': move.product_id.id, 'company_id': self.company_id.id})
        move._sf_record(lot, qty)
        move._sf_align()
        gone = ', '.join((before - move.move_line_ids.lot_id).mapped('name'))
        body = self.env._('%(p)s: nomor %(lot)s dicatat, menggantikan %(old)s.', p=move.product_id.display_name, lot=name, old=gone) if gone \
            else self.env._('%(p)s: nomor %(lot)s dicatat.', p=move.product_id.display_name, lot=name)
        if objection:
            body += ' ' + self.env._('%(why)s Tetap dicatat dengan alasan: %(reason)s', why=objection, reason=reason)
        self.production_id.message_post(body=body)
        warning = self.env._('Nomor %s baru pertama kali tercatat dan diambil dari stok yang belum bernomor. Cocokkan sekali lagi dengan labelnya.', name) if unnumbered else ''
        return {'warning': warning}

    def sf_release_component(self, move_id, lot_name):
        """Lepas nomor yang keliru dicatat; tempatnya kembali diisi nomor yang dipesankan dari stok."""
        move = self._sf_tracked_move(move_id)
        lines = move._sf_recorded_lines().filtered(lambda l: l.lot_id.name == lot_name)
        if not lines:
            raise UserError(self.env._('Nomor %s belum dicatat di komponen ini.', lot_name))
        lines.unlink()
        move._sf_align()
        self.production_id.message_post(body=self.env._('%(p)s: nomor %(lot)s dilepas.', p=move.product_id.display_name, lot=lot_name))
        return True

    def _sf_align_components(self):
        """Sesuaikan komponen bernomor setelah jumlah dikerjakan berubah."""
        moves = self.production_id.move_raw_ids.filtered(lambda m: m._sf_recorded_lines())
        for move in moves:
            have, need = move._sf_sum(move._sf_recorded_lines()), move._sf_need()
            if move.uom_id.compare(have, need) > 0:
                raise UserError(self.env._('%(p)s sudah tercatat %(have)g, padahal hanya perlu %(need)g untuk jumlah yang dikerjakan. Lepas dulu nomor yang tidak dipasang: %(lots)s.',
                                           p=move.product_id.display_name, have=have, need=need, lots=', '.join(move._sf_recorded_lines().lot_id.mapped('name'))))
        moves._sf_align()

    def sf_log_note(self, note):
        self.ensure_one()
        if not (note or '').strip():
            raise UserError(self.env._('Catatan kosong.'))
        self.production_id.message_post(body=self.env._('[%(wo)s] %(note)s', wo=self.name, note=note))
        return True

    def _sf_equipment(self):
        """Alat di pusat kerja ini yang masih dipakai."""
        self.ensure_one()
        return self.env['maintenance.equipment'].search([('workcenter_id', '=', self.workcenter_id.id), ('company_id', 'in', (False, self.company_id.id))])

    def _sf_open_request(self, equipment):
        """Permintaan yang masih terbuka untuk alat ini; tanpa alat, untuk pusat kerjanya. Dibaca sebagai sistem, karena pembuatnya bisa orang lain."""
        target = [('equipment_id', '=', equipment.id)] if equipment else [('equipment_id', '=', False), ('workcenter_id', '=', self.workcenter_id.id)]
        return self.env['maintenance.request'].sudo().search(target + [
            ('maintenance_type', '=', 'corrective'),
            ('state', 'not in', ('done', 'cancelled')), ('company_id', '=', self.company_id.id)], limit=1)

    def sf_maintenance_options(self):
        """Isi jendela Minta Perawatan: alat di pusat kerja ini, beserta permintaan yang masih terbuka."""
        self.ensure_one()
        return {'equipment': [{'id': e.id, 'name': e.display_name, 'open': self._sf_open_request(e).name or ''} for e in self._sf_equipment()],
                'open': self._sf_open_request(self.env['maintenance.equipment']).name or '', 'blocked': self.workcenter_id.working_state == 'blocked'}

    def sf_request_maintenance(self, note='', equipment_id=False, block=False, photo=None, photo_name=''):
        """Satu simpan: permintaan perawatan, hambatan bila alatnya tidak dapat dipakai, dan riwayat di pesanan produksi.
        Bila permintaan untuk alat yang sama masih terbuka, keterangannya ditambahkan ke sana."""
        self.ensure_one()
        note = (note or '').strip()
        equipment = self._sf_equipment().filtered(lambda e: e.id == equipment_id)
        if equipment_id and not equipment:
            raise UserError(self.env._('Alat ini tidak terdaftar di pusat kerja %s.', self.workcenter_id.name))
        request = self._sf_open_request(equipment)
        existing = bool(request)
        if not existing:
            # Lewat sudo: pemiliknya dihitung ulang dari karyawan pemegang alat, sehingga aturan "permintaan milik sendiri" menolak operator.
            request = self.env['maintenance.request'].sudo().create({
                'name': self.env._('Perawatan %(what)s (%(mo)s)', what=equipment.name or self.workcenter_id.name, mo=self.production_id.name),
                'description': Markup('<p>%s</p>') % (note or self.env._('Diminta dari Shop Floor.')),
                'equipment_id': equipment.id, 'workcenter_id': self.workcenter_id.id, 'company_id': self.company_id.id,
                'priority': '3' if block else False})
            request.owner_user_id = self.env.uid
        elif block:
            request.priority = '3'
        request.message_subscribe(partner_ids=self.env.user.partner_id.ids)
        files = [(photo_name or self.env._('Foto.jpg'), base64.b64decode(photo))] if photo else []
        if existing:
            request.message_post(body=self.env._('Dari Shop Floor, %(mo)s: %(note)s', mo=self.production_id.name, note=note or self.env._('masih bermasalah.')),
                                 attachments=files)
        elif files:
            request.message_post(body=self.env._('Foto dari Shop Floor.'), attachments=files)
        blocked = bool(block) and self.workcenter_id.working_state != 'blocked'
        if blocked:
            self.sf_block(self._sf_breakdown_loss().id, ' · '.join(x for x in (note, request.name) if x))
        self.production_id.message_post(body=Markup('%s %s %s') % (
            self.env._('Keterangan ditambahkan ke permintaan perawatan yang masih terbuka:') if existing else self.env._('Permintaan perawatan dibuat:'),
            request._get_html_link(), self.env._('Pusat kerja %s diblokir.', self.workcenter_id.name) if blocked else ''))
        return {'id': request.id, 'name': request.name, 'existing': existing, 'blocked': blocked}

    def _sf_breakdown_loss(self):
        """Alasan hambatan "kerusakan alat"; bila sudah dihapus, alasan ketersediaan yang pertama."""
        Loss = self.env['mrp.workcenter.productivity.loss']
        loss = self.env.ref('mrp.block_reason1', raise_if_not_found=False) or Loss.search([('loss_type', '=', 'availability')], limit=1)
        if not loss:
            raise UserError(self.env._('Belum ada alasan hambatan jenis ketersediaan. Minta Manajer Produksi menambahkannya.'))
        return loss

    def sf_detail(self):
        self.ensure_one()
        self._sf_ensure_steps()
        card = self._sf_card()
        card['steps'] = [r._sf_payload() for r in self.step_result_ids.sorted('sequence')]
        card['components'] = [{
            'id': m.id, 'product': m.product_id.display_name, 'qty': m.product_uom_qty,
            'picked': m.quantity if m.picked else 0.0, 'uom': m.uom_id.name,
            'tracking': bool(m.has_tracking),
        } for m in (self.move_raw_ids or self.production_id.move_raw_ids)]
        card['can_close_mo'] = all(w.state in ('done', 'cancel') for w in self.production_id.workorder_ids) \
            and self.production_id.state in ('progress', 'to_close')
        card['mo_id'] = self.production_id.id
        return card

    def _sf_check_employee(self, employee_id, pin):
        if not employee_id:
            return self.env['hr.employee']
        emp = self.env['hr.employee'].sudo().browse(employee_id).exists()
        if emp and emp.pin and emp.pin != (pin or ''):
            raise UserError(self.env._('PIN operator salah.'))
        return emp

    @api.model
    def sf_employees(self):
        emps = self.env['hr.employee'].sudo().search([('active', '=', True)], limit=300, order='name')
        return [{'id': e.id, 'name': e.name, 'has_pin': bool(e.pin)} for e in emps]

    @api.model
    def sf_check_pin(self, employee_id, pin=''):
        self._sf_check_employee(employee_id, pin)
        return True

    def sf_start(self, employee_id=False, pin=''):
        self.ensure_one()
        emp = self._sf_check_employee(employee_id, pin)
        if self.state == 'blocked':
            raise UserError(self.env._('Work order masih terblokir oleh: %s', ', '.join(
                self.blocked_by_workorder_ids.filtered(lambda w: w.state not in ('done', 'cancel')).mapped('name')) or self.blocked_reason or '-'))
        self.blocked_reason = False
        self.button_start()
        self._sf_align_components()
        entry = self.time_ids.filtered(lambda t: not t.date_end and t.user_id == self.env.user and not t.employee_id)
        if emp and entry:
            entry.write({'employee_id': emp.id, 'description': self.env._('Waktu kerja: %s', emp.name)})
        return self.sf_detail()

    def sf_pause(self):
        self.ensure_one()
        self.button_pending()
        return self.sf_detail()

    def sf_set_qty(self, qty):
        self.ensure_one()
        if qty < 0:
            raise UserError(self.env._('Jumlah tidak boleh negatif.'))
        self.qty_producing = qty
        self._sf_align_components()
        return self.sf_detail()

    def sf_step(self, result_id, action, value=None, note=None, employee_id=False, pin='', photo=None):
        self.ensure_one()
        emp = self._sf_check_employee(employee_id, pin)
        result = self.step_result_ids.filtered(lambda r: r.id == result_id)
        if not result:
            raise AccessError(self.env._('Langkah bukan milik work order ini.'))
        result._apply(action, value=value, note=note, employee_id=emp.id, photo=photo)
        return self.sf_detail()

    def _sf_pending_required(self):
        self.ensure_one()
        self._sf_ensure_steps()
        return self.step_result_ids.filtered(lambda r: r.required and r.state != 'done')

    def sf_finish(self, employee_id=False, pin=''):
        self.ensure_one()
        self._sf_check_employee(employee_id, pin)
        pending = self._sf_pending_required()
        if pending:
            raise UserError(self.env._('Masih ada langkah wajib yang belum selesai/sesuai: %s', ', '.join(pending.mapped('name'))))
        self.button_finish()
        return self.sf_detail()

    def sf_block(self, loss_id, note=''):
        """Tandai work center terhambat (mesin rusak, tunggu bahan, dll.)."""
        self.ensure_one()
        loss = self.env['mrp.workcenter.productivity.loss'].browse(loss_id)
        if loss.loss_type == 'productive':
            raise UserError(self.env._('Pilih alasan hambatan, bukan alasan produktif.'))
        self.end_previous(doall=True)
        self.env['mrp.workcenter.productivity'].create({
            'workorder_id': self.id, 'workcenter_id': self.workcenter_id.id,
            'loss_id': loss.id, 'description': note or loss.name,
            'date_start': fields.Datetime.now(), 'company_id': self.company_id.id,
        })
        self.blocked_reason = loss.name + (': ' + note if note else '')
        return self.sf_detail()

    def sf_unblock(self):
        self.ensure_one()
        self.workcenter_id.unblock()
        self.blocked_reason = False
        return self.sf_detail()

    @api.model
    def sf_losses(self):
        return [{'id': l.id, 'name': l.name} for l in
                self.env['mrp.workcenter.productivity.loss'].search([('loss_type', '!=', 'productive')])]

    def sf_close_mo(self):
        self.ensure_one()
        mo = self.production_id
        # Komponen bernomor yang jumlahnya berbeda dari kebutuhan, misalnya ditambah di Perincian karena yang pertama rusak: tanyakan, jangan diubah diam-diam.
        odd = mo.move_raw_ids.filtered(lambda m: m._sf_recorded_lines() and m.uom_id.compare(m._sf_sum(m.move_line_ids), m._sf_need()))
        res = mo.with_context(skip_consumption=not odd).button_mark_done()
        return res if isinstance(res, dict) else True

    def sf_step_image(self, step_id):
        self.ensure_one()
        step = self.env['clickerp.mrp.step'].browse(step_id)
        return step.image.decode() if step.image else False


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    def sf_add_workorder(self, name, workcenter_id, duration_expected=60.0):
        """Tambah work order ke pesanan produksi dari layar Shop Floor."""
        self.ensure_one()
        if self.state in ('done', 'cancel'):
            raise UserError(self.env._('Pesanan produksi sudah selesai/dibatalkan.'))
        name = (name or '').strip()
        if not name or not workcenter_id:
            raise UserError(self.env._('Isi nama dan pilih work center.'))
        wo = self.env['mrp.workorder'].create({
            'name': name, 'production_id': self.id, 'workcenter_id': workcenter_id,
            'duration_expected': duration_expected or 60.0,
        })
        self.message_post(body=self.env._('Work order "%s" ditambahkan dari Shop Floor.', name))
        return wo.id

    def sf_register_lots(self, lot_names):
        """Registrasi Produksi: nomor lot/serial produk jadi."""
        self.ensure_one()
        tracking = self.product_id.tracking
        if not tracking:
            raise UserError(self.env._('Produk ini tidak dilacak per lot/serial.'))
        names = [n.strip() for n in (lot_names or []) if n and n.strip()]
        if not names:
            raise UserError(self.env._('Isi nomor lot/serial.'))
        if tracking == 'lot' and len(names) != 1:
            raise UserError(self.env._('Produk berlot hanya boleh memiliki satu nomor lot per pesanan.'))
        Lot = self.env['stock.lot']
        lots = Lot
        for n in dict.fromkeys(names):
            lot = Lot.search([('name', '=', n), ('product_id', '=', self.product_id.id),
                              ('company_id', 'in', (self.company_id.id, False))], limit=1)
            lots |= lot or Lot.create({'name': n, 'product_id': self.product_id.id, 'company_id': self.company_id.id})
        self.lot_producing_ids = [(6, 0, lots.ids)]
        if tracking == 'serial':
            self.qty_producing = len(lots)
            self.workorder_ids[:1]._sf_align_components()
        return lots.mapped('name')
