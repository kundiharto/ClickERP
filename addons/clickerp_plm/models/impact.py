"""Order yang masih terbuka saat resep berganti. Tiap order diputuskan dulu: lanjut dengan resep lama atau diperbarui.
Order yang sudah mulai dan pembelian tidak pernah diubah sendiri; pemegangnya mendapat tugas."""
from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools.misc import format_date

IMPACT_TODO = 'clickerp_plm.activity_eco_impact'
OPEN = ('draft', 'progress')
MANAGER = 'mrp.group_mrp_manager'


class EcoImpact(models.Model):
    _name = 'clickerp.eco.impact'
    _description = 'Order Terdampak ECO'
    _order = 'kind, started, id'

    eco_id = fields.Many2one('clickerp.eco', required=True, ondelete='cascade', index=True)
    kind = fields.Selection([('mrp.production', 'Produksi'), ('purchase.order.line', 'Pembelian')], 'Jenis', required=True, readonly=True)
    document_id = fields.Many2oneReference('Dokumen', model_field='kind', required=True, readonly=True)
    label = fields.Char('Order', readonly=True)
    product_id = fields.Many2one('product.product', 'Produk', readonly=True)
    quantity = fields.Float('Jumlah', digits='Product Unit', readonly=True)
    uom_id = fields.Many2one('uom.uom', 'Satuan', readonly=True)
    document_state = fields.Char('Status Order', readonly=True)
    started = fields.Boolean('Sudah Mulai', readonly=True)
    decision = fields.Selection([('keep', 'Lanjut resep lama'), ('update', 'Perbarui')], 'Keputusan')
    effect = fields.Char('Yang Terjadi', compute='_compute_effect')
    outcome = fields.Char('Hasil', readonly=True)
    user_id = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True)
    date = fields.Datetime('Diputuskan', readonly=True)

    _document_unique = models.Constraint('unique(eco_id, kind, document_id)', 'Order ini sudah tercatat pada ECO yang sama.')

    @api.depends('decision', 'kind', 'started', 'outcome')
    def _compute_effect(self):
        for row in self:
            if row.outcome or not row.decision:
                row.effect = row.outcome or ''
            elif row.decision == 'keep':
                row.effect = self.env._('Tidak diubah')
            elif row.kind != 'mrp.production':
                row.effect = self.env._('Pembelinya mendapat tugas')
            elif row.started:
                row.effect = self.env._('Sudah mulai: tidak diubah, pemegangnya mendapat tugas')
            else:
                row.effect = self.env._('Bahannya diganti saat ECO diterapkan')

    def write(self, vals):
        if not self.env.su:
            if set(vals) - {'decision'}:
                raise UserError(self.env._('Hanya keputusannya yang bisa diubah.'))
            if any(row.eco_id.state not in OPEN for row in self):
                raise UserError(self.env._('ECO sudah selesai, jadi keputusannya tidak bisa diubah.'))
        if 'decision' not in vals:
            return super().write(vals)
        changed = self.filtered(lambda row: (row.decision or False) != (vals['decision'] or False))
        result = super().write(vals)
        # sudo: pencatat keputusan diisi sistem, bukan oleh pengguna
        super(EcoImpact, changed.sudo()).write({'user_id': vals['decision'] and self.env.uid, 'date': vals['decision'] and fields.Datetime.now()})
        words = dict(self._fields['decision']._description_selection(self.env))
        for eco, rows in changed.grouped('eco_id').items():
            eco.message_post(body=self.env._('%(orders)s: %(choice)s.', orders=', '.join(rows.mapped('label')),
                                             choice=words.get(vals['decision']) or self.env._('keputusan dikosongkan')))
            eco._sync_impact_activity()
        return result

    def _document(self):
        self.ensure_one()
        return self.env[self.kind].sudo().browse(self.document_id).exists()

    def action_open_document(self):
        self.ensure_one()
        record = self._document()
        record = record.order_id if self.kind == 'purchase.order.line' else record
        if not record:
            raise UserError(self.env._('Order ini sudah dihapus.'))
        if not record.sudo(False).has_access('read'):
            raise UserError(self.env._('Anda tidak berhak membuka %s. Hubungi bagian pembelian.', self.label))
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}

    def _carry_out(self):
        """Jalankan keputusannya. Dipanggil sekali, sesudah resep barunya berlaku."""
        for row in self.sudo():
            record, eco = row._document(), row.eco_id
            if not record:
                row.outcome = self.env._('Order sudah tidak ada')
            elif row.decision == 'keep':
                row.outcome = self.env._('Tetap resep lama') if row.kind == 'mrp.production' else self.env._('Tetap dibeli')
                if row.kind == 'mrp.production':
                    record.message_post(body=self.env._('Tetap memakai resep lama walau %(eco)s sudah diterapkan, diputuskan %(user)s.', eco=eco.display_name, user=row.user_id.name))
            elif row.kind == 'mrp.production' and not eco._production_started(record):
                eco._update_production(record)
                record.message_post(body=self.env._('Bahan dan operasinya diganti mengikuti %(eco)s, diputuskan %(user)s.', eco=eco.display_name, user=row.user_id.name))
                row.outcome = self.env._('Sudah diperbarui')
            else:
                row._assign_task(record)
                row.outcome = self.env._('Tugas dibuat')

    def _assign_task(self, record):
        self.ensure_one()
        eco = self.eco_id
        if self.kind == 'mrp.production':
            target, summary = record, self.env._('Resep berubah: sesuaikan bahan yang belum dipakai')
        else:
            target, summary = record.order_id, self.env._('Resep berubah: tinjau pembelian %s', record.product_id.display_name)
        changes = '; '.join(f"{c.name}: {c.old_value or '-'} → {c.new_value or '-'}" for c in eco.change_ids if c.object_type == 'component')
        target.activity_schedule('mail.mail_activity_data_todo', user_id=(target.user_id or eco.user_id or self.env.user).id, summary=summary,
                                 note=self.env._('%(eco)s sudah diterapkan. %(changes)s', eco=eco.display_name, changes=changes))


class Eco(models.Model):
    _inherit = 'clickerp.eco'

    impact_ids = fields.One2many('clickerp.eco.impact', 'eco_id', 'Order Terdampak')
    impact_undecided = fields.Integer('Belum Diputuskan', compute='_compute_impact_undecided')
    can_decide = fields.Boolean(compute='_compute_can_decide')

    @api.depends('impact_ids.decision', 'state')
    def _compute_impact_undecided(self):
        for eco in self:
            eco.impact_undecided = len(eco.impact_ids.filtered(lambda row: not row.decision)) if eco.state in OPEN else 0

    @api.depends('state')
    @api.depends_context('uid')
    def _compute_can_decide(self):
        manager = self.env.user.has_group(MANAGER)
        for eco in self:
            eco.can_decide = manager and eco.state in OPEN

    # ---------- mencari yang terdampak ----------
    @api.model
    def _production_started(self, production):
        return production.state in ('progress', 'to_close') or production.qty_producing > 0 \
            or any(move.picked or move.state == 'done' for move in production.move_raw_ids) \
            or any(order.state in ('progress', 'done') for order in production.workorder_ids)

    def _dropped_components(self):
        """Komponen yang hilang atau berkurang per satu produk jadi pada resep baru."""
        self.ensure_one()

        def need(bom):
            size, found = bom.uom_id._compute_quantity(bom.product_qty, bom.product_tmpl_id.uom_id, round=False) or 1.0, {}
            for line in bom.bom_line_ids:
                qty = line.uom_id._compute_quantity(line.product_qty, line.product_id.uom_id, round=False) / size
                found[line.product_id] = found.get(line.product_id, 0.0) + qty
            return found
        old, new = need(self.bom_id.sudo()), need(self.new_bom_id.sudo())
        return self.env['product.product'].union(*(product for product, qty in old.items() if new.get(product, 0.0) < qty - 1e-9))

    def _impact_values(self):
        self.ensure_one()
        # sudo: order di luar hak pengguna tetap terdampak. Yang dicatat hanya nomor, produk, jumlah, dan status.
        Production = self.env['mrp.production'].sudo()
        rows = []
        for order in Production.search(Domain('state', 'not in', ('done', 'cancel')) & (
                Domain('bom_id', '=', self.bom_id.id) | Domain('move_raw_ids.bom_line_id.bom_id', '=', self.bom_id.id))):
            rows.append({'kind': order._name, 'document_id': order.id, 'label': order.name, 'product_id': order.product_id.id,
                         'quantity': order.product_qty, 'uom_id': order.uom_id.id, 'started': self._production_started(order),
                         'document_state': dict(order._fields['state']._description_selection(self.env))[order.state]})
        dropped = self._dropped_components()
        if dropped and 'purchase.order.line' in self.env:
            domain = Domain('product_id', 'in', dropped.ids) & Domain('order_id.state', '!=', 'cancel')
            if self.company_id:
                domain &= Domain('company_id', '=', self.company_id.id)
            for line in self.env['purchase.order.line'].sudo().search(domain):
                left = line.product_qty - line.qty_received
                if line.uom_id.compare(left, 0) > 0:
                    order = line.order_id
                    rows.append({'kind': line._name, 'document_id': line.id, 'label': order.name, 'product_id': line.product_id.id,
                                 'quantity': left, 'uom_id': line.uom_id.id, 'started': order.state == 'purchase',
                                 'document_state': dict(order._fields['state']._description_selection(self.env))[order.state]})
        return rows

    def _sync_impacts(self):
        """Cocokkan daftarnya dengan keadaan sekarang. Keputusan yang sudah ada tetap."""
        for eco in self:
            if eco.state not in OPEN:
                continue
            values = {(row['kind'], row['document_id']): row for row in eco._impact_values()} if eco.new_bom_id else {}
            current = {(row.kind, row.document_id): row for row in eco.sudo().impact_ids}
            for key, row in current.items():
                fresh = values.pop(key, None)
                if fresh is None:
                    row.unlink()
                else:
                    row.write(fresh)
            self.env['clickerp.eco.impact'].sudo().create([{**row, 'eco_id': eco.id} for row in values.values()])
            eco._sync_impact_activity()

    def _sync_impact_activity(self):
        """Tugasnya hilang begitu semua order diputuskan."""
        kind = self.env.ref(IMPACT_TODO)
        for eco in self.sudo().filtered(lambda e: not e.impact_undecided):
            eco.activity_ids.filtered(lambda a: a.activity_type_id == kind).unlink()

    def _ask_for_decision(self, problem=''):
        """Penerapan terjadwal berhenti di sini: satu tugas untuk orang yang bisa memutuskan."""
        self.ensure_one()
        eco, kind = self.sudo(), self.env.ref(IMPACT_TODO)
        if eco.activity_ids.filtered(lambda a: a.activity_type_id == kind):
            return
        managers = self.env.ref(MANAGER).sudo().all_user_ids.filtered(lambda u: u.active and not u.share and not u._is_superuser() and (not eco.company_id or eco.company_id in u.company_ids))
        owner = (eco.user_id & managers) or (eco.approval_ids.user_id & managers)[:1] or managers[:1] or eco.user_id
        summary = problem or self.env._('Putuskan %s order terdampak', eco.impact_undecided)
        eco.activity_schedule(IMPACT_TODO, user_id=owner.id or self.env.uid, summary=summary)
        eco.message_post(body=self.env._('Belum diterapkan sesuai jadwal. %s.', summary))

    # ---------- memutuskan ----------
    def _impact_window(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Order Terdampak'), 'res_model': 'clickerp.eco', 'res_id': self.id,
                'view_mode': 'form', 'views': [(self.env.ref('clickerp_plm.view_eco_impact_form').id, 'form')], 'target': 'new', 'context': {'impact_window': True, 'dialog_size': 'extra-large'}}

    def _decide_rest(self, decision):
        self.ensure_one()
        self.impact_ids.filtered(lambda row: not row.decision).write({'decision': decision})
        return self._impact_window() if self.env.context.get('impact_window') else True

    def action_impact_keep(self):
        return self._decide_rest('keep')

    def action_impact_update(self):
        return self._decide_rest('update')

    def action_check_impact(self):
        self.ensure_one()
        if not self.new_bom_id:
            raise UserError(self.env._('Buat revisi BoM terlebih dahulu.'))
        self._sync_impacts()
        return True

    # ---------- menerapkan ----------
    @api.model
    def _update_production(self, production):
        """Ganti bahan dan operasi order yang belum mulai, dengan cara yang sama seperti tombol pembaruan BoM bawaan."""
        self.ensure_one()
        production = production.with_company(production.company_id)
        planned = production.is_planned
        # Order yang memakai resep ini lewat kit di dalamnya cukup dihitung ulang dari resepnya sendiri.
        production._link_bom(self.new_bom_id.sudo() if production.bom_id == self.bom_id else production.bom_id)
        if planned:
            production._plan_workorders()
        production.is_outdated_bom = False
