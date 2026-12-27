from odoo import api, fields, models
from odoo.exceptions import UserError


class QualityIntegrationMixin(models.AbstractModel):
    _name = 'clickerp.quality.mixin'
    _description = 'Bantuan pembuatan pemeriksaan'

    @api.model
    def _quality_check_vals(self, point, product, **extra):
        return {
            'point_id': point.id, 'title': point.title, 'product_id': product.id,
            'test_type': point.test_type, 'required': point.required,
            'norm': point.norm, 'tolerance_min': point.tolerance_min, 'tolerance_max': point.tolerance_max,
            'unit': point.unit, 'team_id': point.team_id.id, 'user_id': point.user_id.id,
            'company_id': point.company_id.id or self.env.company.id, **extra,
        }


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    quality_check_ids = fields.One2many('clickerp.quality.check', 'picking_id', 'Pemeriksaan Mutu')
    quality_check_count = fields.Integer(compute='_compute_quality_counts')
    quality_pending_count = fields.Integer(compute='_compute_quality_counts')

    @api.depends('quality_check_ids.quality_state')
    def _compute_quality_counts(self):
        for p in self:
            p.quality_check_count = len(p.quality_check_ids)
            p.quality_pending_count = len(p.quality_check_ids.filtered(lambda c: c.quality_state == 'none' and c.required))

    def _create_quality_checks(self):
        # sudo: pembuatan pemeriksaan adalah efek samping otomatis dari konfirmasi transfer/pesanan; pengguna yang
        # mengonfirmasi (mis. Staf Penjualan) belum tentu berhak membaca titik kontrol mutu.
        Mixin = self.env['clickerp.quality.mixin'].sudo()
        Point = self.env['clickerp.quality.point'].sudo()
        for picking in self.sudo():
            if picking.state in ('done', 'cancel'):
                continue
            existing = picking.quality_check_ids.mapped(lambda c: (c.point_id.id, c.product_id.id))
            points = Point.search([('picking_type_ids', 'in', picking.picking_type_id.id)])
            vals = []
            for point in points:
                for product in picking.move_ids.product_id:
                    if not point._matches_product(product):
                        continue
                    if point._per_unit(product):
                        vals += picking._quality_unit_vals(point, product)
                    elif (point.id, product.id) not in existing:
                        vals.append(Mixin._quality_check_vals(point, product, picking_id=picking.id))
            if vals:
                self.env['clickerp.quality.check'].sudo().create(vals)

    def action_confirm(self):
        res = super().action_confirm()
        self._create_quality_checks()
        return res

    def button_validate(self):
        self._create_quality_checks()
        for picking in self:
            pending = picking.quality_check_ids.filtered(lambda c: c.required and c.quality_state == 'none')._due_now()
            if pending:
                raise UserError(self.env._(
                    'Transfer %(p)s belum bisa divalidasi. Pemeriksaan mutu wajib yang belum dilakukan: %(c)s',
                    p=picking.name, c=pending._titles()))
        return super().button_validate()

    def _pre_action_done_hook(self):
        res = super()._pre_action_done_hook()
        failed = self.quality_check_ids._fail_unsettled() if res is True else False
        if not failed:
            return res
        sending = failed.filtered(lambda c: 'customer' in c._fail_lines().location_dest_id.mapped('usage'))
        if sending and not self.env.user.has_group('clickerp_quality.group_quality_manager'):
            raise UserError(self.env._(
                'Pengiriman %(p)s ditahan karena gagal pemeriksaan mutu: %(c)s. Ganti barangnya lalu klik “Periksa Ulang”, atau minta Manajer Mutu melepasnya.',
                p=', '.join(sending.picking_id.mapped('name')), c=sending._titles()))
        return failed._fail_window()

    quality_fail_note = fields.Char(compute='_compute_quality_fail_note', string='Barang Gagal Pemeriksaan')

    @api.depends('state', 'quality_check_ids.quality_state', 'quality_check_ids.required', 'quality_check_ids.fail_action')
    def _compute_quality_fail_note(self):
        for p in self:
            failed = p.quality_check_ids.filtered(lambda c: c.required and c.quality_state == 'fail' and not c.fail_action)
            p.quality_fail_note = False
            if failed and p.state not in ('done', 'cancel'):
                titles = failed._titles()
                p.quality_fail_note = self.env._(
                    'Gagal pemeriksaan: %s. Pengiriman ditahan sampai barangnya diganti dan diperiksa ulang, atau dilepas Manajer Mutu.', titles
                ) if p.location_dest_id.usage == 'customer' else self.env._(
                    'Gagal pemeriksaan: %s. Klik “Validasi”, lalu isi jumlah yang gagal; jumlah itu masuk karantina dan sisanya masuk stok.', titles)

    def action_open_quality_checks(self):
        self.ensure_one()
        self._create_quality_checks()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pemeriksaan Mutu'), 'res_model': 'clickerp.quality.check',
                'view_mode': 'list,form', 'domain': [('picking_id', '=', self.id)]}


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    quality_check_ids = fields.One2many('clickerp.quality.check', 'production_id', 'Pemeriksaan Mutu')
    quality_check_count = fields.Integer(compute='_compute_quality_counts')
    quality_pending_count = fields.Integer(compute='_compute_quality_counts')

    @api.depends('quality_check_ids.quality_state')
    def _compute_quality_counts(self):
        for mo in self:
            mo.quality_check_count = len(mo.quality_check_ids)
            mo.quality_pending_count = len(mo.quality_check_ids.filtered(lambda c: c.quality_state == 'none' and c.required))

    def _quality_hold_checks(self):
        return self.workorder_ids._quality_hold_checks()

    quality_fail_note = fields.Char(compute='_compute_quality_fail_note', string='Barang Gagal Pemeriksaan')

    @api.depends('state', 'quality_check_ids.quality_state', 'quality_check_ids.required', 'quality_check_ids.fail_action')
    def _compute_quality_fail_note(self):
        for mo in self:
            failed = mo.quality_check_ids.filtered(lambda c: c.required and c.quality_state == 'fail' and not c.fail_action)
            mo.quality_fail_note = bool(failed) and mo.state not in ('done', 'cancel') and self.env._(
                'Gagal pemeriksaan: %s. Saat order diselesaikan, isi jumlah yang gagal; jumlah itu masuk karantina dan sisanya masuk stok.',
                ', '.join(failed.mapped('title')))

    def pre_button_mark_done(self):
        res = super().pre_button_mark_done()
        failed = self.workorder_ids.sudo().filtered(lambda w: w.state != 'cancel').quality_check_ids.filtered(
            lambda c: c.required and c.quality_state == 'fail') if res is True else False
        if not failed:
            return res
        for mo in failed.production_id.with_env(self.env):   # jumlah jadi belum tentu sudah tertulis di baris barangnya, mis. dari pemindai
            moves = mo.move_finished_ids.filtered(lambda m: m.product_id == mo.product_id and m.state not in ('done', 'cancel'))
            if len(moves) == 1 and mo.uom_id.compare(moves.quantity, mo.qty_producing - mo.qty_produced):
                moves._set_quantity_done(mo.qty_producing - mo.qty_produced)
        failed = failed.with_env(self.env)._fail_unsettled()
        return failed._fail_window() if failed else res

    def _button_mark_done_sanity_checks(self):
        # Diperiksa di awal, sebelum jendela konsumsi/backorder; work order yang sudah selesai pun tetap harus diperiksa.
        for mo in self:
            pending = mo._quality_hold_checks()
            if pending:
                raise UserError(self.env._(
                    'Order produksi %(p)s belum bisa diselesaikan. Pemeriksaan mutu wajib yang belum dilakukan: %(c)s. '
                    'Buka lewat tombol "Mutu Tertunda" di bagian atas order.',
                    p=mo.name, c=', '.join(f'{c.title} ({c.workorder_id.name})' for c in pending)))
        return super()._button_mark_done_sanity_checks()

    def action_open_quality_checks(self):
        self.ensure_one()
        self.workorder_ids._create_quality_checks()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pemeriksaan Mutu'), 'res_model': 'clickerp.quality.check',
                'view_mode': 'list,form', 'domain': [('production_id', '=', self.id)]}


class MrpWorkorder(models.Model):
    _inherit = 'mrp.workorder'

    quality_check_ids = fields.One2many('clickerp.quality.check', 'workorder_id', 'Pemeriksaan Mutu')
    quality_check_count = fields.Integer(compute='_compute_quality_check_count')

    @api.depends('quality_check_ids')
    def _compute_quality_check_count(self):
        for wo in self:
            wo.quality_check_count = len(wo.quality_check_ids)

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        orders._create_quality_checks()
        return orders

    def _create_quality_checks(self):
        # sudo: sama seperti transfer, efek samping otomatis; yang membuat/menyelesaikan order belum tentu berhak membaca titik kontrol
        Mixin = self.env['clickerp.quality.mixin'].sudo()
        Point = self.env['clickerp.quality.point'].sudo()
        vals = []
        for wo in self.sudo():
            if not wo.operation_id or wo.state in ('done', 'cancel'):
                continue
            have = wo.quality_check_ids.point_id
            for point in Point.search([('operation_ids', 'in', wo.operation_id.id)]) - have:
                if point._matches_product(wo.product_id):
                    vals.append(Mixin._quality_check_vals(point, wo.product_id, workorder_id=wo.id))
        if vals:
            self.env['clickerp.quality.check'].sudo().create(vals)

    def _quality_hold_checks(self):
        """Pemeriksaan wajib yang belum dilakukan. Hasil Gagal ditahan belakangan, saat barangnya akan masuk stok."""
        self._create_quality_checks()
        return self.sudo().filtered(lambda w: w.state != 'cancel').quality_check_ids.filtered(lambda c: c.required and c.quality_state == 'none')

    def button_finish(self):
        pending = self.filtered(lambda w: w.state not in ('done', 'cancel'))._quality_hold_checks()
        if pending:
            raise UserError(self.env._(
                'Work order %(w)s belum bisa diselesaikan. Pemeriksaan mutu wajib yang belum dilakukan: %(c)s',
                w=', '.join(pending.workorder_id.mapped('name')), c=', '.join(pending.mapped('title'))))
        return super().button_finish()

    def action_open_quality_checks(self):
        self.ensure_one()
        self._create_quality_checks()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pemeriksaan Mutu'), 'res_model': 'clickerp.quality.check',
                'view_mode': 'list,form', 'domain': [('workorder_id', '=', self.id)]}

    # --- Shop Floor ---
    def _sf_ensure_steps(self):
        super()._sf_ensure_steps()
        self._create_quality_checks()
        for wo in self:
            have = wo.step_result_ids.check_id
            missing = wo.quality_check_ids - have
            if missing:
                self.env['clickerp.mrp.step.result'].create(
                    [{'workorder_id': wo.id, 'check_id': c.id, 'sequence': 900} for c in missing])

    @api.model
    def sf_capabilities(self):
        res = super().sf_capabilities()
        res['quality'] = True
        return res

    def sf_create_alert(self, note=''):
        """Buat peringatan mutu dari layar Shop Floor."""
        self.ensure_one()
        stage = self.env['clickerp.quality.alert.stage'].search([], limit=1)
        alert = self.env['clickerp.quality.alert'].create({
            'title': self.env._('Masalah di %(wo)s (%(mo)s)', wo=self.name, mo=self.production_id.name),
            'description': note or '', 'product_id': self.product_id.id, 'workorder_id': self.id,
            'stage_id': stage.id, 'user_id': self.env.user.id,
        })
        return alert.id

    def _sf_pending_required(self):
        pending = super()._sf_pending_required()
        # langkah yang gagal boleh ditutup (peringatan sudah dibuat, barangnya ditahan saat order diselesaikan); yang belum diperiksa menghalangi
        return pending.filtered(lambda r: not (r.check_id and r.state == 'fail'))


class StepResult(models.Model):
    _inherit = 'clickerp.mrp.step.result'

    check_id = fields.Many2one('clickerp.quality.check', 'Pemeriksaan Mutu', ondelete='cascade')

    def _fill_info(self):
        if not self.check_id:
            return super()._fill_info()
        c = self.check_id
        self.name = c.title
        self.kind = {'passfail': 'checklist', 'measure': 'measure', 'picture': 'photo', 'text': 'checklist'}[c.test_type]
        self.required = c.required

    @api.depends('step_id', 'check_id')
    def _compute_info(self):
        super()._compute_info()

    def _sf_payload(self):
        if not self.check_id:
            return super()._sf_payload()
        c = self.check_id
        return {
            'id': self.id, 'name': c.title, 'kind': self.kind, 'required': c.required,
            'state': self.state, 'value': c.measure, 'note': self.note or '', 'unit': c.unit or '',
            'norm': c.norm, 'min': c.tolerance_min, 'max': c.tolerance_max,
            'instruction': c.point_id.note or '', 'has_image': False, 'step_id': 0,
            'has_photo': bool(c.picture), 'source': 'quality',
        }

    def _apply(self, action, value=None, note=None, employee_id=False, photo=None):
        if not self.check_id:
            return super()._apply(action, value=value, note=note, employee_id=employee_id, photo=photo)
        self.ensure_one()
        c = self.check_id
        if action == 'reset':
            c.do_reset()
            self.write({'state': 'todo', 'done_date': False})
        elif action == 'skip':
            raise UserError(self.env._('Pemeriksaan mutu tidak bisa dilewati.'))
        else:
            if note:
                c.note = note
            if photo:
                c.picture = photo
            if c.test_type == 'measure':
                c.do_measure(value or 0.0)
            else:
                c.do_pass()
            self.write({'state': {'pass': 'done', 'fail': 'fail'}[c.quality_state], 'value': c.measure,
                        'done_date': fields.Datetime.now(), 'done_by_id': employee_id or False, 'note': note or self.note})
        return self.state
