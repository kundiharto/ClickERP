"""Pengganti penyetuju untuk rentang tanggal: siapa memutuskan atas nama siapa selama yang bersangkutan berhalangan.

Pengganti hanya mengisi baris penyetuju pada permintaan yang memang menunggu orang yang digantikan. Ia tidak mendapat peran atau hak lain,
dan keputusan yang sudah dibuat tidak pernah berpindah nama.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import format_date

STATES = [('scheduled', 'Terjadwal'), ('active', 'Berlaku'), ('ended', 'Selesai'), ('cancelled', 'Dibatalkan')]


class ApprovalDelegation(models.Model):
    _name = 'clickerp.approval.delegation'
    _description = 'Pengganti Penyetuju'
    _inherit = ['mail.thread']
    _order = 'date_from desc, id desc'

    user_id = fields.Many2one('res.users', 'Yang Digantikan', required=True, index=True, ondelete='cascade', default=lambda s: s.env.user, domain="[('share', '=', False)]", tracking=True)
    substitute_id = fields.Many2one('res.users', 'Pengganti', required=True, index=True, ondelete='restrict', domain="[('share', '=', False), ('id', '!=', user_id)]", tracking=True)
    date_from = fields.Date('Mulai', required=True, default=fields.Date.context_today, tracking=True)
    date_to = fields.Date('Sampai', required=True, tracking=True)
    reason = fields.Char('Alasan', required=True, default=lambda s: s.env._('Cuti'), tracking=True)
    cancelled = fields.Boolean('Dibatalkan', readonly=True, copy=False)
    state = fields.Selection(STATES, 'Status', compute='_compute_state', search='_search_state')
    origin_model = fields.Char(readonly=True, copy=False)
    origin_id = fields.Many2oneReference('Sumber', model_field='origin_model', readonly=True, copy=False, index=True)
    line_ids = fields.One2many('clickerp.approval.approver', 'delegation_id', 'Permintaan yang Dialihkan', readonly=True)
    line_count = fields.Integer('Permintaan Dialihkan', compute='_compute_line_count')

    _dates = models.Constraint('CHECK(date_to >= date_from)', 'Tanggal selesai tidak boleh sebelum tanggal mulai.')
    _not_self = models.Constraint('CHECK(user_id <> substitute_id)', 'Penggantinya harus orang lain.')

    @api.model
    def _today(self):
        return fields.Date.context_today(self if self.env.context.get('tz') or self.env.user.tz else self.with_context(tz='Asia/Jakarta'))

    @api.depends('date_from', 'date_to', 'cancelled')
    def _compute_state(self):
        today = self._today()
        for rec in self:
            rec.state = 'cancelled' if rec.cancelled else 'scheduled' if rec.date_from and rec.date_from > today else 'ended' if rec.date_to and rec.date_to < today else 'active'

    def _search_state(self, operator, value):
        if operator != 'in':
            return NotImplemented
        today, live = self._today(), [('cancelled', '=', False)]
        options = {'cancelled': [('cancelled', '=', True)], 'scheduled': live + [('date_from', '>', today)], 'ended': live + [('date_to', '<', today)],
                   'active': live + [('date_from', '<=', today), ('date_to', '>=', today)]}
        return fields.Domain.OR(options[v] for v in value if v in options)

    @api.depends('line_ids')
    def _compute_line_count(self):
        for rec in self:
            rec.line_count = len(rec.line_ids)

    @api.depends('user_id', 'substitute_id', 'date_from')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('%(sub)s menggantikan %(user)s', sub=rec.substitute_id.name or '', user=rec.user_id.name or '')

    # ------------------------------------------------------------------ pemeriksaan
    @api.constrains('user_id', 'substitute_id', 'date_from', 'date_to', 'cancelled')
    def _check_delegation(self):
        for rec in self.filtered(lambda r: not r.cancelled).sudo():
            if rec.substitute_id.share or not rec.substitute_id.active:
                raise ValidationError(self.env._('Pilih pengguna internal yang masih aktif sebagai pengganti.'))
            if not rec.user_id.company_ids & rec.substitute_id.company_ids:
                raise ValidationError(self.env._('%s tidak punya akses ke perusahaan yang sama.', rec.substitute_id.name))
            others = self.sudo().search([('id', '!=', rec.id), ('cancelled', '=', False), ('date_from', '<=', rec.date_to), ('date_to', '>=', rec.date_from)])
            same = others.filtered(lambda o: o.user_id == rec.user_id)[:1]
            if same:
                raise ValidationError(self.env._('%(user)s sudah punya pengganti (%(sub)s) sampai %(date)s. Ubah atau batalkan yang itu dulu.',
                                                 user=rec.user_id.name, sub=same.substitute_id.name, date=format_date(self.env, same.date_to)))
            seen, person = rec.user_id, rec.substitute_id
            while person:       # A→B→C boleh, asal tidak kembali ke A
                if person in seen:
                    raise ValidationError(self.env._('Penggantiannya melingkar: %s juga sedang digantikan dan kembali ke orang yang sama. Pilih pengganti lain.', rec.substitute_id.name))
                seen |= person
                person = others.filtered(lambda o, p=person: o.user_id == p)[:1].substitute_id

    def _check_may_manage(self, vals_list):
        if self.env.su or self.env.user.has_group('clickerp_approvals.group_approval_manager'):
            return
        if any(vals.get('user_id', self.env.uid) != self.env.uid for vals in vals_list) or any(rec.user_id != self.env.user for rec in self):
            raise AccessError(self.env._('Anda hanya bisa menunjuk pengganti untuk diri sendiri. Untuk orang lain, minta Manajer Persetujuan.'))

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        self._check_may_manage(vals_list)
        if not self.env.su:
            for vals in vals_list:
                for name in ('cancelled', 'origin_model', 'origin_id'):
                    vals.pop(name, None)
        records = super().create(vals_list)
        records.sudo()._sync_lines()
        return records

    def write(self, vals):
        self._check_may_manage([vals])
        if not self.env.su and {'cancelled', 'origin_model', 'origin_id', 'line_ids'} & set(vals):
            raise UserError(self.env._('Klik “Batalkan” untuk menghentikan penggantian ini.'))
        if not self.env.su and self.filtered(lambda r: r.state in ('ended', 'cancelled')):
            raise UserError(self.env._('Penggantian yang sudah selesai disimpan sebagai riwayat. Buat yang baru.'))
        res = super().write(vals)
        if {'user_id', 'substitute_id', 'date_from', 'date_to', 'cancelled'} & set(vals):
            self.sudo()._sync_lines()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_only_unused(self):
        if self.sudo().filtered('line_ids'):
            raise UserError(self.env._('Penggantian ini sudah dipakai, jadi disimpan sebagai riwayat. Klik “Batalkan” untuk menghentikannya.'))

    def action_cancel(self):
        self._check_may_manage([])
        self.check_access('write')
        self.filtered(lambda r: r.state in ('scheduled', 'active')).sudo().write({'cancelled': True})
        return True

    # ------------------------------------------------------------------ siapa yang memutuskan
    @api.model
    def _active_for(self, user):
        return self.sudo().search([('user_id', '=', user.id), ('state', 'in', ['active'])], limit=1)

    @api.model
    def _resolve(self, user):
        """(pengganti terakhir, penggantian yang berlaku untuk `user`). Tanpa penggantian: (user, kosong)."""
        first, person, seen = self._active_for(user), user, user
        step = first
        while step and step.substitute_id not in seen and step.substitute_id.active:
            person = step.substitute_id
            seen |= person
            step = self._active_for(person)
        return person, first if person != user else first.browse()

    @api.model
    def _acting_for(self, user):
        """Pengguna yang hari ini digantikan `user`, langsung atau berantai."""
        found, frontier = self.env['res.users'].sudo(), user
        while frontier:
            frontier = self.sudo().search([('substitute_id', 'in', frontier.ids), ('state', 'in', ['active'])]).user_id - found - user
            found |= frontier
        return found.filtered(lambda u: self._resolve(u)[0] == user)

    # ------------------------------------------------------------------ permintaan yang sedang menunggu
    def _sync_lines(self):
        """Samakan permintaan yang masih menunggu dengan penggantian hari ini. Boleh dijalankan berulang; yang sudah diputuskan tidak disentuh."""
        Line = self.env['clickerp.approval.approver'].sudo()
        back = self.line_ids.filtered(lambda l: l.status == 'pending' and l.request_id.state == 'pending')
        for line in back:
            if self._resolve(line.delegated_by_id)[0] != line.user_id:
                line._assign(line.delegated_by_id, Line.delegation_id)
                line._substitute()
        for rec in self.filtered(lambda r: r.state == 'active'):
            for line in Line.search([('user_id', '=', rec.user_id.id), ('status', '=', 'pending'), ('request_id.state', '=', 'pending')]):
                line._substitute()

    @api.model
    def _cron_sync(self):
        """Tiap dini hari: penggantian yang mulai atau berakhir hari ini."""
        today = self._today()
        records = self.sudo().search(['|', ('state', 'in', ['active']), '&', ('date_to', '<', today), ('line_ids.status', '=', 'pending')])
        records.sorted(lambda r: r.state == 'active')._sync_lines()


class ApprovalApprover(models.Model):
    _inherit = 'clickerp.approval.approver'

    _system_fields = {'status': 'new', 'delegated_by_id': False, 'delegation_id': False, 'asked_at': False}

    delegation_id = fields.Many2one('clickerp.approval.delegation', 'Penggantian', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    def _substitute(self):
        """Alihkan baris ini ke pengganti bila penyetujunya sedang berhalangan. Kosong artinya tetap menunggu orangnya."""
        Delegation, Category = self.env['clickerp.approval.delegation'], self.env['clickerp.approval.category']
        for line in self.sudo().filtered(lambda l: l.status in ('new', 'pending')):
            request = line.request_id
            if not request.category_id.substitute_absent:
                continue
            person, delegation = Delegation._resolve(line.user_id)
            if not delegation:
                continue
            taken = (request.approver_ids - line).user_id | request._applicants()
            # Pengganti yang mengajukan sendiri atau sudah ikut memutuskan dilewati ke atasan yang digantikan.
            candidates = person | Category._superiors(line.user_id, request.company_id)
            person = next((u for u in candidates if u not in taken and request.company_id in u.company_ids and Delegation._resolve(u)[0] == u), None)
            if person:
                line._assign(person, delegation)

    def _hand_over(self, candidates, reason):
        """Serahkan ke orang pertama yang boleh memutuskan permintaan ini. False: tidak ada yang bisa, jadi barisnya tidak berubah."""
        self.ensure_one()
        request = self.request_id
        taken = request.approver_ids.user_id | request._applicants()
        person = next((u for u in candidates if u.active and not u.share and u not in taken and request.company_id in u.company_ids), None)
        if person:
            self._assign(person, self.env['clickerp.approval.delegation'], reason)
        return bool(person)

    def _assign(self, user, delegation, reason=None):
        self.ensure_one()
        request, before = self.request_id, self.user_id
        if user == before or user in (request.approver_ids - self).user_id:
            return
        original = self.delegated_by_id or before
        self.write({'user_id': user.id, 'delegation_id': delegation.id or False, 'delegated_by_id': original.id if user != original else False})
        if self.status == 'pending':
            todo = self.env.ref('clickerp_approvals.mail_activity_data_approval')
            request.activity_ids.filtered(lambda a: a.activity_type_id == todo and a.user_id == before).unlink()
            request.activity_schedule('clickerp_approvals.mail_activity_data_approval', user_id=user.id, summary=self.env._('Tinjau persetujuan: %s', request.name or request.category_id.name))
        if delegation:
            request.message_post(body=self.env._('%(user)s memutuskan mewakili %(original)s sampai %(date)s. Alasan: %(reason)s', user=user.name, original=original.name,
                                                 date=format_date(self.env, delegation.date_to), reason=delegation.reason))
        else:
            request.message_post(body=reason or self.env._('Persetujuan kembali ke %s.', user.name))


class ApprovalCategory(models.Model):
    _inherit = 'clickerp.approval.category'

    substitute_absent = fields.Boolean('Diganti Saat Berhalangan', default=True, tracking=True,
                                       help='Selama penyetujunya punya pengganti (menu Pengganti Penyetuju), permintaan diteruskan ke penggantinya. Matikan bila harus menunggu orangnya.')


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    def action_draft(self):
        res = super().action_draft()
        for line in self.sudo().approver_ids.filtered(lambda l: l.delegation_id and l.delegated_by_id):     # diajukan lagi nanti: penggantinya dilihat saat itu
            line.write({'user_id': line.delegated_by_id.id, 'delegated_by_id': False, 'delegation_id': False})
        return res

    def _ask_next(self):
        self.approver_ids.filtered(lambda a: a.status == 'new')._substitute()
        return super()._ask_next()
