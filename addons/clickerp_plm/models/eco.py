from odoo import api, fields, models
from odoo.exceptions import UserError

TODO = 'clickerp_plm.activity_eco_approval'
ACCESS = 'mrp.group_mrp_user'   # tanpa hak ini ECO tidak bisa dibuka, jadi tidak bisa diputuskan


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

    def _is_gate(self):
        self.ensure_one()
        return 'mandatory' in self.approval_template_ids.mapped('approval_type')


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

    def _others(self):
        """Penyetuju selain pengusulnya yang benar-benar bisa membuka ECO ini."""
        self.ensure_one()
        return self._able_approvers() - self._proposers()

    def _able_approvers(self):
        return self._approvers().filtered(lambda u: u.has_group(ACCESS))

    def _proposers(self):
        eco = self.eco_id.sudo()
        return eco.create_uid | eco.user_id

    def _check_not_own(self):
        """Pengusul tidak menyetujui usulannya sendiri selama ada orang lain yang bisa. Bila ia satu-satunya, tetap boleh supaya tidak buntu."""
        if self.env.su:
            return
        for ap in self.filtered(lambda a: a.approval_type != 'comment' and self.env.user in a._proposers()):
            others = ap._others()
            if others:
                raise UserError(self.env._('Anda yang mengusulkan perubahan ini, jadi "%(n)s" diputuskan orang lain: %(u)s.',
                                           n=ap.name, u=', '.join(others[:3].mapped('name'))))

    def _decide(self, status):
        """Satu-satunya jalan mengubah keputusan: pengguna hanya boleh membaca baris persetujuan."""
        self._check_allowed()
        if status == 'approved':
            self._check_not_own()
        self.sudo().write({'status': status, 'user_id': self.env.user.id, 'date': fields.Datetime.now()})
        self.eco_id._sync_approval_activities()

    def _approvers(self):
        self.ensure_one()
        users = self.template_id.sudo().user_ids or self.env.ref('mrp.group_mrp_manager').sudo().all_user_ids
        company = self.eco_id.company_id
        return users.filtered(lambda u: u.active and not u.share and not u._is_superuser() and (not company or company in u.company_ids))

    def action_approve(self):
        self._decide('approved')
        for ap in self:
            ap.eco_id.message_post(body=self.env._('%(u)s menyetujui "%(n)s".', u=self.env.user.name, n=ap.name))

    def action_reject(self):
        self._decide('rejected')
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
    _description = 'Perubahan Teknik (ECO)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Nomor', default='Baru', copy=False, readonly=True)
    title = fields.Char('Judul', required=True, tracking=True)
    type_id = fields.Many2one('clickerp.eco.type', 'Tipe', default=lambda s: s.env['clickerp.eco.type'].search([], limit=1))
    stage_id = fields.Many2one('clickerp.eco.stage', 'Tahap', tracking=True, copy=False, group_expand='_read_group_stage_ids',
                               default=lambda s: s.env['clickerp.eco.stage'].search([], limit=1), required=True)
    stage_final = fields.Boolean(related='stage_id.final')      # untuk tampilan: peramban hanya memegang id tahap
    state = fields.Selection([('draft', 'Draf'), ('progress', 'Berjalan'), ('done', 'Diterapkan'), ('cancel', 'Dibatalkan')],
                             default='draft', tracking=True, index=True, copy=False)
    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, tracking=True)
    bom_id = fields.Many2one('mrp.bom', 'BoM Saat Ini', required=True, domain="[('product_tmpl_id', '=', product_tmpl_id)]", tracking=True)
    new_bom_id = fields.Many2one('mrp.bom', 'BoM Revisi', copy=False, readonly=True)
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', default=lambda s: s.env.user, tracking=True)
    note = fields.Html('Alasan & Deskripsi')
    effectivity = fields.Selection([('asap', 'Segera setelah disetujui'), ('date', 'Pada tanggal')], 'Berlaku', default='asap', required=True)
    effectivity_date = fields.Datetime('Tanggal Berlaku')
    date_applied = fields.Datetime('Tanggal Diterapkan', readonly=True, copy=False)
    approval_ids = fields.One2many('clickerp.eco.approval', 'eco_id')
    change_ids = fields.One2many('clickerp.eco.change', 'eco_id')
    approvals_pending = fields.Integer(compute='_compute_approvals', string='Persetujuan Wajib Tertunda')
    approvals_rejected = fields.Integer(compute='_compute_approvals')
    can_apply = fields.Boolean(compute='_compute_approvals')
    approver_note = fields.Text(compute='_compute_approver_note', compute_sudo=True)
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

    @api.depends('stage_id', 'state', 'company_id', 'approval_ids.status')
    def _compute_approver_note(self):
        """Persetujuan wajib di tahap ini dan sesudahnya yang penyetujunya tidak ada yang bisa membuka ECO. Tampil sejak draf, supaya diurus sebelum macet."""
        stages = self._all_stages()
        for eco in self:
            notes = []
            if eco.state in ('draft', 'progress') and eco.stage_id:
                done = eco.approval_ids.filtered(lambda a: a.status != 'none').template_id
                for template in stages[stages.ids.index(eco.stage_id.id):].approval_template_ids - done:
                    users = template.user_ids
                    if template.approval_type != 'mandatory' or not users:
                        continue
                    able = users.filtered(lambda u: u.active and not u.share and u.has_group(ACCESS) and (not eco.company_id or eco.company_id in u.company_ids))
                    if not able:
                        notes.append(self.env._('“%(name)s” di tahap “%(stage)s” belum bisa diputuskan: %(users)s tidak punya hak Manufaktur untuk membuka ECO ini.',
                                                name=template.name, stage=template.stage_id.name, users=', '.join(users.mapped('name'))))
            eco.approver_note = '\n'.join(notes) or False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Baru') == 'Baru':
                vals['name'] = self.env['ir.sequence'].next_by_code('clickerp.eco') or 'Baru'
            if vals.get('stage_id'):        # dibuat dari kolom papan: berhenti di tahap persetujuan pertama yang dilaluinya
                stages = self._all_stages()
                before = stages[:stages.ids.index(vals['stage_id'])]
                vals['stage_id'] = before.filtered(lambda s: s._is_gate())[:1].id or vals['stage_id']
        ecos = super().create(vals_list)
        ecos._create_approvals()
        ecos._sync_approval_activities()
        return ecos

    def write(self, vals):
        if vals.get('stage_id'):
            stage = self.env['clickerp.eco.stage'].browse(vals['stage_id'])
            for eco in self:
                eco._check_stage_move(stage, vals.get('state', eco.state))
        res = super().write(vals)
        if 'stage_id' in vals:
            self._create_approvals()
        if {'stage_id', 'state'} & set(vals):
            self._sync_approval_activities()
        return res

    # ---------- penjaga tahap: berlaku untuk tombol, kartu yang digeser, dan API ----------
    def _all_stages(self):
        return self.env['clickerp.eco.stage'].search([])

    def _check_stage_move(self, stage, state):
        """Maju hanya bila persetujuan tahap ini beres dan tidak ada tahap persetujuan yang dilewati. Mundur boleh, tetapi keputusannya diminta ulang."""
        self.ensure_one()
        if stage == self.stage_id:
            return
        if state in ('done', 'cancel'):
            raise UserError(self.env._('ECO sudah selesai.'))
        stages = self._all_stages()
        here, there = stages.ids.index(self.stage_id.id), stages.ids.index(stage.id)
        if there < here:
            self._forget_approvals(stages[there:])
            return
        if self.approvals_pending:
            raise UserError(self.env._('Masih ada persetujuan wajib yang tertunda pada tahap "%s".', self.stage_id.name))
        if self.approvals_rejected:
            raise UserError(self.env._('Ada persetujuan yang ditolak pada tahap "%s".', self.stage_id.name))
        skipped = stages[here + 1:there].filtered(lambda s: s._is_gate())[:1]
        if skipped:
            raise UserError(self.env._('Tahap "%s" memerlukan persetujuan, jadi tidak bisa dilewati. Pindahkan ECO ke tahap itu dulu.', skipped.name))

    def _forget_approvals(self, stages):
        self.sudo().approval_ids.filtered(lambda a: not a.template_id or a.template_id.stage_id in stages).unlink()

    def _sync_approval_activities(self):
        """Setiap penyetuju tahap ini punya satu aktivitas selama keputusannya ditunggu, dan aktivitas itu hilang begitu tidak diperlukan."""
        kind = self.env.ref(TODO)
        for eco in self:
            waiting = self.env['res.users']
            if eco.state in ('draft', 'progress'):
                for approval in eco.approval_ids:
                    if approval.status == 'none' and approval.approval_type != 'comment' and approval.template_id.stage_id == eco.stage_id:
                        waiting |= approval._others() or approval._able_approvers()
            current = eco.sudo().activity_ids.filtered(lambda a: a.activity_type_id == kind)
            told = current.user_id
            current.filtered(lambda a: a.user_id not in waiting).unlink()
            for user in waiting - told:
                eco.sudo().activity_schedule(TODO, user_id=user.id, summary=self.env._('Tinjau perubahan produk: %s', eco.title))

    def _create_approvals(self):
        for eco in self:
            existing = eco.approval_ids.template_id
            vals = [{'eco_id': eco.id, 'template_id': t.id, 'name': t.name}
                    for t in eco.stage_id.approval_template_ids if t not in existing]
            if vals:
                self.env['clickerp.eco.approval'].sudo().create(vals)

    def _clickerp_guide(self):
        """Pengusul yang tidak berhak mengubah BoM diberi langkah miliknya sendiri, bukan tombol revisi."""
        self.ensure_one()
        if self.impact_undecided and self.can_decide:
            return [{'code': 'guide_eco_impact', 'level': 'action', 'title': self.env._('%s order terdampak belum diputuskan', self.impact_undecided),
                     'body': self.env._('Order ini masih memakai resep lama. ECO baru bisa diterapkan setelah semuanya diputuskan.'),
                     'steps': [self.env._('Buka tab “Order Terdampak”.'), self.env._('Pilih “Lanjut resep lama” atau “Perbarui” untuk tiap order.')]}]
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
        self._sync_impacts()
        return True

    # ---------- alur tahap ----------
    def action_next_stage(self):
        for eco in self:
            if eco.state in ('done', 'cancel'):
                raise UserError(self.env._('ECO sudah selesai.'))
            stages = self._all_stages()
            nxt = stages[stages.ids.index(eco.stage_id.id) + 1:][:1]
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
            eco._sync_impacts()
            if eco.impact_undecided:
                if len(self) > 1:
                    raise UserError(self.env._('Putuskan dulu order yang terdampak pada %s.', eco.display_name))
                return eco._impact_window()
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
        self.impact_ids._carry_out()

    @api.model
    def _cron_apply_scheduled(self):
        due = self.search([('state', 'in', ('draft', 'progress')), ('effectivity', '=', 'date'),
                           ('effectivity_date', '<=', fields.Datetime.now())]).filtered('can_apply')
        for eco in due:
            eco._sync_impacts()
            if eco.impact_undecided:
                eco._ask_for_decision()
                continue
            try:
                with self.env.cr.savepoint():
                    eco.with_context(force_apply=True)._do_apply()
            except UserError as error:
                eco._ask_for_decision(str(error).rstrip('.'))

    def action_cancel(self):
        for eco in self:
            # sudo: supervisor boleh membatalkan ECO tetapi hanya membaca BoM. Yang disentuh hanya revisi milik ECO ini yang belum berlaku.
            revision = eco.new_bom_id.sudo()
            eco.write({'state': 'cancel', 'new_bom_id': False})
            eco.sudo().impact_ids.unlink()
            eco._sync_impact_activity()
            if revision and not revision.active and not self.env['mrp.production'].sudo().search_count([('bom_id', '=', revision.id)], limit=1):
                revision.unlink()

    def action_reset(self):
        """Mulai lagi dari awal: revisinya sudah dihapus saat dibatalkan, jadi keputusan lama tidak berlaku untuk revisi berikutnya."""
        for eco in self:
            eco._forget_approvals(self._all_stages())
            eco.write({'state': 'draft', 'stage_id': self._all_stages()[:1].id})
