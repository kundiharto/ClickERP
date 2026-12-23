from odoo import api, fields, models
from odoo.exceptions import UserError


class EcoType(models.Model):
    _name = 'clickerp.eco.type'
    _description = 'Tipe ECO'

    name = fields.Char('Tipe', required=True)
    sequence = fields.Integer(default=10)


class EcoStage(models.Model):
    _name = 'clickerp.eco.stage'
    _description = 'Tahap ECO'
    _order = 'sequence, id'

    name = fields.Char('Tahap', required=True)
    sequence = fields.Integer('Urutan', default=10)
    final = fields.Boolean('Tahap Akhir (boleh diterapkan)', help='ECO pada tahap ini dapat diterapkan ke BoM.')
    fold = fields.Boolean('Lipat di Kanban')
    approval_template_ids = fields.One2many('clickerp.eco.approval.template', 'stage_id', 'Persetujuan')


class EcoApprovalTemplate(models.Model):
    _name = 'clickerp.eco.approval.template'
    _description = 'Templat Persetujuan ECO'
    _order = 'sequence, id'

    name = fields.Char('Nama', required=True)
    sequence = fields.Integer(default=10)
    stage_id = fields.Many2one('clickerp.eco.stage', required=True, ondelete='cascade')
    approval_type = fields.Selection([
        ('mandatory', 'Wajib'), ('optional', 'Opsional'), ('comment', 'Hanya Komentar'),
    ], 'Jenis', default='mandatory', required=True)
    user_ids = fields.Many2many('res.users', string='Penyetuju',
                                help='Kosong = siapa pun bergrup Manajer Manufaktur boleh menyetujui.')


class EcoApproval(models.Model):
    _name = 'clickerp.eco.approval'
    _description = 'Persetujuan ECO'
    _order = 'id'

    eco_id = fields.Many2one('clickerp.eco', required=True, ondelete='cascade', index=True)
    template_id = fields.Many2one('clickerp.eco.approval.template', 'Templat', ondelete='set null')
    name = fields.Char('Persetujuan', required=True)
    approval_type = fields.Selection(related='template_id.approval_type', store=True)
    status = fields.Selection([('none', 'Menunggu'), ('approved', 'Disetujui'), ('rejected', 'Ditolak')],
                              'Status', default='none', required=True)
    user_id = fields.Many2one('res.users', 'Diputuskan Oleh')
    date = fields.Datetime('Tanggal')

    def _check_allowed(self):
        for ap in self:
            allowed = ap.template_id.user_ids
            user = self.env.user
            if allowed and user not in allowed:
                raise UserError(self.env._('Anda tidak termasuk penyetuju untuk "%s".', ap.name))
            if not allowed and not user.has_group('mrp.group_mrp_manager'):
                raise UserError(self.env._('Hanya Manajer Manufaktur yang boleh menyetujui "%s".', ap.name))

    def action_approve(self):
        self._check_allowed()
        self.write({'status': 'approved', 'user_id': self.env.user.id, 'date': fields.Datetime.now()})
        for ap in self:
            ap.eco_id.message_post(body=self.env._('%(u)s menyetujui "%(n)s".', u=self.env.user.name, n=ap.name))

    def action_reject(self):
        self._check_allowed()
        self.write({'status': 'rejected', 'user_id': self.env.user.id, 'date': fields.Datetime.now()})
        for ap in self:
            ap.eco_id.message_post(body=self.env._('%(u)s menolak "%(n)s".', u=self.env.user.name, n=ap.name))


class EcoChange(models.Model):
    _name = 'clickerp.eco.change'
    _description = 'Perubahan BoM pada ECO'
    _order = 'id'

    eco_id = fields.Many2one('clickerp.eco', required=True, ondelete='cascade', index=True)
    kind = fields.Selection([('added', 'Ditambah'), ('removed', 'Dihapus'), ('changed', 'Diubah')], 'Perubahan', required=True)
    object_type = fields.Selection([('component', 'Komponen'), ('operation', 'Operasi')], 'Objek', default='component')
    name = fields.Char('Nama', required=True)
    old_value = fields.Char('Lama')
    new_value = fields.Char('Baru')


class Eco(models.Model):
    _name = 'clickerp.eco'
    _description = 'Engineering Change Order'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Nomor', default='Baru', copy=False, readonly=True)
    title = fields.Char('Judul', required=True, tracking=True)
    type_id = fields.Many2one('clickerp.eco.type', 'Tipe', default=lambda s: s.env['clickerp.eco.type'].search([], limit=1))
    stage_id = fields.Many2one('clickerp.eco.stage', 'Tahap', tracking=True, group_expand='_read_group_stage_ids',
                               default=lambda s: s.env['clickerp.eco.stage'].search([], limit=1), required=True)
    stage_final = fields.Boolean(related='stage_id.final')      # untuk tampilan: peramban hanya memegang id tahap
    state = fields.Selection([('draft', 'Draf'), ('progress', 'Berjalan'), ('done', 'Diterapkan'), ('cancel', 'Dibatalkan')],
                             default='draft', tracking=True, index=True)
    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, tracking=True)
    bom_id = fields.Many2one('mrp.bom', 'BoM Saat Ini', required=True, domain="[('product_tmpl_id', '=', product_tmpl_id)]", tracking=True)
    new_bom_id = fields.Many2one('mrp.bom', 'BoM Revisi', copy=False, readonly=True)
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', default=lambda s: s.env.user, tracking=True)
    note = fields.Html('Alasan & Deskripsi')
    effectivity = fields.Selection([('asap', 'Segera setelah disetujui'), ('date', 'Pada tanggal')], 'Berlaku', default='asap', required=True)
    effectivity_date = fields.Datetime('Tanggal Berlaku')
    date_applied = fields.Datetime('Tanggal Diterapkan', readonly=True)
    approval_ids = fields.One2many('clickerp.eco.approval', 'eco_id')
    change_ids = fields.One2many('clickerp.eco.change', 'eco_id')
    approvals_pending = fields.Integer(compute='_compute_approvals', string='Persetujuan Wajib Tertunda')
    approvals_rejected = fields.Integer(compute='_compute_approvals')
    can_apply = fields.Boolean(compute='_compute_approvals')
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    color = fields.Integer()

    @api.onchange('product_tmpl_id')
    def _onchange_product_tmpl_id(self):
        if self.product_tmpl_id and self.bom_id.product_tmpl_id != self.product_tmpl_id:
            self.bom_id = self.env['mrp.bom'].search([('product_tmpl_id', '=', self.product_tmpl_id.id)], limit=1)

    @api.onchange('bom_id')
    def _onchange_bom_id(self):
        if not self.bom_id:
            return None
        self.product_tmpl_id = self.bom_id.product_tmpl_id
        others = self.search([('bom_id', '=', self.bom_id.id), ('state', 'in', ('draft', 'progress')), ('id', '!=', self._origin.id)])
        if others:
            return {'warning': {'title': self.env._('BoM sedang diubah'),
                                'message': self.env._('Masih ada ECO terbuka untuk BoM ini: %s.', ', '.join(others.mapped('title')))}}
        return None

    @api.model
    def _read_group_stage_ids(self, stages, domain):
        return stages.search([], order=stages._order)

    @api.depends('approval_ids.status', 'approval_ids.approval_type', 'stage_id.final', 'state', 'new_bom_id')
    def _compute_approvals(self):
        for eco in self:
            mand = eco.approval_ids.filtered(lambda a: a.approval_type == 'mandatory')
            eco.approvals_pending = len(mand.filtered(lambda a: a.status == 'none'))
            eco.approvals_rejected = len(eco.approval_ids.filtered(lambda a: a.status == 'rejected'))
            eco.can_apply = bool(eco.stage_id.final and eco.state in ('draft', 'progress') and eco.new_bom_id
                                 and not eco.approvals_pending and not eco.approvals_rejected)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Baru') == 'Baru':
                vals['name'] = self.env['ir.sequence'].next_by_code('clickerp.eco') or 'Baru'
        ecos = super().create(vals_list)
        ecos._create_approvals()
        return ecos

    def write(self, vals):
        res = super().write(vals)
        if 'stage_id' in vals:
            self._create_approvals()
        return res

    def _create_approvals(self):
        for eco in self:
            existing = eco.approval_ids.template_id
            vals = [{'eco_id': eco.id, 'template_id': t.id, 'name': t.name}
                    for t in eco.stage_id.approval_template_ids if t not in existing]
            if vals:
                self.env['clickerp.eco.approval'].create(vals)

    def _clickerp_guide(self):
        """Pengusul yang tidak berhak mengubah BoM diberi langkah miliknya sendiri, bukan tombol revisi."""
        self.ensure_one()
        if self.state != 'draft' or self.env['mrp.bom'].has_access('create'):
            return []
        return [{'code': 'guide_eco_draft_proposer', 'level': 'info', 'title': self.env._('Usulan perubahan tercatat'),
                 'body': self.env._('BoM asli tidak berubah sampai ECO diterapkan. Revisi BoM dibuat oleh Manajer Manufaktur.'),
                 'steps': [self.env._('Tulis alasan perubahan di tab “Deskripsi”.'), self.env._('Beri tahu Manajer Manufaktur untuk membuat revisinya.')]}]

    # ---------- revisi ----------
    def action_new_revision(self):
        """Buat salinan BoM sebagai revisi (nonaktif sampai ECO diterapkan) lalu buka untuk diedit."""
        self.ensure_one()
        if self.new_bom_id:
            return self.action_open_new_bom()
        if not self.env['mrp.bom'].has_access('create'):
            raise UserError(self.env._('Revisi BoM dibuat oleh Manajer Manufaktur. Isi judul dan alasan perubahan, lalu minta Manajer membuka ECO ini.'))
        old = self.bom_id
        new = old.copy({'active': False, 'code': old.code, 'previous_bom_id': old.id, 'version': (old.version or 1) + 1})
        self.write({'new_bom_id': new.id, 'state': 'progress'})
        self.message_post(body=self.env._('BoM revisi v%s dibuat dari v%s.', new.version, old.version or 1))
        return self.action_open_new_bom()

    def action_open_new_bom(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mrp.bom', 'res_id': self.new_bom_id.id,
                'view_mode': 'form', 'target': 'current', 'context': {'active_test': False}}

    def action_compute_changes(self):
        for eco in self:
            if not eco.new_bom_id:
                raise UserError(self.env._('Buat revisi BoM terlebih dahulu.'))
            old, new = eco.bom_id, eco.new_bom_id
            eco.change_ids.unlink()
            vals = []

            def lines(bom):
                data = {}
                for l in bom.bom_line_ids:
                    data[l.product_id.id] = data.get(l.product_id.id, 0.0) + l.product_qty
                return data
            lo, ln = lines(old), lines(new)
            Product = self.env['product.product']
            for pid in sorted(set(lo) | set(ln)):
                name = Product.browse(pid).display_name
                if pid not in lo:
                    vals.append({'kind': 'added', 'name': name, 'new_value': str(ln[pid])})
                elif pid not in ln:
                    vals.append({'kind': 'removed', 'name': name, 'old_value': str(lo[pid])})
                elif abs(lo[pid] - ln[pid]) > 1e-9:
                    vals.append({'kind': 'changed', 'name': name, 'old_value': str(lo[pid]), 'new_value': str(ln[pid])})

            def ops(bom):
                return {o.name: f'{o.workcenter_id.name}, {o.time_cycle_manual:g} mnt' for o in bom.operation_ids}
            oo, on = ops(old), ops(new)
            for n in sorted(set(oo) | set(on)):
                if n not in oo:
                    vals.append({'kind': 'added', 'object_type': 'operation', 'name': n, 'new_value': on[n]})
                elif n not in on:
                    vals.append({'kind': 'removed', 'object_type': 'operation', 'name': n, 'old_value': oo[n]})
                elif oo[n] != on[n]:
                    vals.append({'kind': 'changed', 'object_type': 'operation', 'name': n, 'old_value': oo[n], 'new_value': on[n]})
            self.env['clickerp.eco.change'].create([{**v, 'eco_id': eco.id} for v in vals])
        return True

    # ---------- alur tahap ----------
    def action_next_stage(self):
        for eco in self:
            if eco.state in ('done', 'cancel'):
                raise UserError(self.env._('ECO sudah selesai.'))
            if eco.approvals_pending:
                raise UserError(self.env._('Masih ada persetujuan wajib yang tertunda pada tahap "%s".', eco.stage_id.name))
            if eco.approvals_rejected:
                raise UserError(self.env._('Ada persetujuan yang ditolak pada tahap "%s".', eco.stage_id.name))
            nxt = self.env['clickerp.eco.stage'].search([('sequence', '>', eco.stage_id.sequence)], limit=1) \
                or self.env['clickerp.eco.stage'].search([('sequence', '=', eco.stage_id.sequence), ('id', '>', eco.stage_id.id)], limit=1)
            if not nxt:
                raise UserError(self.env._('Sudah di tahap terakhir.'))
            eco.write({'stage_id': nxt.id, 'state': 'progress'})
            if eco.new_bom_id:
                eco.action_compute_changes()
        return True

    def action_apply(self):
        for eco in self:
            if not eco.can_apply:
                raise UserError(self.env._('ECO belum dapat diterapkan: pastikan di tahap akhir, revisi BoM ada, dan semua persetujuan wajib selesai.'))
            if eco.effectivity == 'date' and eco.effectivity_date and eco.effectivity_date > fields.Datetime.now() \
                    and not self.env.context.get('force_apply'):
                eco.message_post(body=self.env._('Disetujui; akan diterapkan otomatis pada %s.', eco.effectivity_date))
                continue
            eco._do_apply()
        return True

    def _do_apply(self):
        self.ensure_one()
        old, new = self.bom_id, self.new_bom_id
        old.write({'active': False})
        new.write({'active': True})
        self.write({'state': 'done', 'date_applied': fields.Datetime.now()})
        self.message_post(body=self.env._('Diterapkan: BoM v%(n)s menggantikan v%(o)s.', n=new.version, o=old.version or 1))

    @api.model
    def _cron_apply_scheduled(self):
        due = self.search([('state', 'in', ('draft', 'progress')), ('effectivity', '=', 'date'),
                           ('effectivity_date', '<=', fields.Datetime.now())]).filtered('can_apply')
        for eco in due:
            eco.with_context(force_apply=True)._do_apply()

    def action_cancel(self):
        for eco in self:
            # sudo: supervisor boleh membatalkan ECO tetapi hanya membaca BoM. Yang disentuh hanya revisi milik ECO ini yang belum berlaku.
            revision = eco.new_bom_id.sudo()
            eco.write({'state': 'cancel', 'new_bom_id': False})
            if revision and not revision.active and not self.env['mrp.production'].sudo().search_count([('bom_id', '=', revision.id)], limit=1):
                revision.unlink()

    def action_reset(self):
        self.write({'state': 'draft'})
