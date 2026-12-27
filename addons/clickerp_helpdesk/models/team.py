from odoo import api, fields, models


class HelpdeskStage(models.Model):
    _name = 'clickerp.helpdesk.stage'
    _description = 'Tahap Tiket'
    _order = 'sequence, id'

    name = fields.Char('Tahap', required=True, translate=True)
    sequence = fields.Integer(default=10)
    fold = fields.Boolean('Terlipat di Kanban (Tiket Dianggap Tertutup)',
                          help='Tiket yang mencapai tahap ini dianggap tertutup.')
    is_cancel = fields.Boolean('Tahap Pembatalan', help='Tiket di tahap ini dihitung batal, bukan selesai, sehingga tidak menambah target layanan yang berhasil.')
    team_ids = fields.Many2many('clickerp.helpdesk.team', 'clickerp_hd_stage_team_rel', 'stage_id', 'team_id', string='Tim')
    template_id = fields.Many2one('mail.template', 'Templat Email', domain=[('model', '=', 'clickerp.helpdesk.ticket')],
                                  help='Dikirim ke pelanggan saat tiket mencapai tahap ini.')
    rating_request = fields.Boolean('Minta Rating', help='Kirim permintaan rating saat tiket mencapai tahap ini (tahap penutup).')
    description = fields.Text('Deskripsi')


class HelpdeskTag(models.Model):
    _name = 'clickerp.helpdesk.tag'
    _description = 'Label Tiket'

    name = fields.Char(required=True)
    color = fields.Integer()

    _unique_name = models.Constraint('unique(name)', 'Nama label harus unik.')


class HelpdeskType(models.Model):
    _name = 'clickerp.helpdesk.type'
    _description = 'Tipe Tiket'

    name = fields.Char(required=True, translate=True)

    _unique_name = models.Constraint('unique(name)', 'Nama tipe harus unik.')


class HelpdeskExpertise(models.Model):
    _name = 'clickerp.helpdesk.expertise'
    _description = 'Keahlian Anggota Tim'

    team_id = fields.Many2one('clickerp.helpdesk.team', required=True, ondelete='cascade')
    user_id = fields.Many2one('res.users', 'Anggota', required=True, domain=[('share', '=', False)])
    tag_ids = fields.Many2many('clickerp.helpdesk.tag', 'clickerp_hd_exp_tag_rel', 'expertise_id', 'tag_id', string='Label Keahlian')


class HelpdeskTeam(models.Model):
    _name = 'clickerp.helpdesk.team'
    _description = 'Tim Helpdesk'
    _inherit = ['mail.alias.mixin.optional', 'mail.thread']
    _order = 'sequence, id'

    name = fields.Char('Tim', required=True, tracking=True)
    description = fields.Text('Deskripsi', help='Tampil di formulir web publik; jangan berisi informasi internal.')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    visibility = fields.Selection([('invited', 'Pengguna internal yang diundang (privat)'),
                                   ('internal', 'Semua pengguna internal'),
                                   ('portal', 'Pengguna portal dan semua pengguna internal')],
                                  'Visibilitas', default='internal', required=True)
    member_ids = fields.Many2many('res.users', 'clickerp_hd_team_member_rel', 'team_id', 'user_id', string='Anggota',
                                  domain=[('share', '=', False)])
    follower_user_ids = fields.Many2many('res.users', 'clickerp_hd_team_follow_rel', 'team_id', 'user_id',
                                         string='Ikuti Semua Tiket Tim', domain=[('share', '=', False)])
    stage_ids = fields.Many2many('clickerp.helpdesk.stage', 'clickerp_hd_stage_team_rel', 'team_id', 'stage_id', string='Tahap')

    assign_method = fields.Selection([('manual', 'Manual'), ('random', 'Bergiliran (Round-robin)'),
                                      ('balanced', 'Seimbang (tiket terbuka paling sedikit)'),
                                      ('expertise', 'Berdasarkan Keahlian (label)')],
                                     'Penugasan Otomatis', default='manual', required=True)
    expertise_ids = fields.One2many('clickerp.helpdesk.expertise', 'team_id', 'Keahlian')
    last_assigned_id = fields.Many2one('res.users', copy=False)

    use_sla = fields.Boolean('Kebijakan SLA', default=True)
    resource_calendar_id = fields.Many2one('resource.calendar', 'Jam Kerja SLA')
    sla_ids = fields.One2many('clickerp.helpdesk.sla', 'team_id', 'Daftar Kebijakan SLA')
    use_rating = fields.Boolean('Rating Pelanggan', default=True)
    use_website_form = fields.Boolean('Formulir Web', default=True)
    use_auto_close = fields.Boolean('Tutup Otomatis Tiket Tidak Aktif')
    auto_close_days = fields.Integer('Setelah (hari tanpa aktivitas)', default=7)
    auto_close_stage_id = fields.Many2one('clickerp.helpdesk.stage', 'Pindahkan ke Tahap')
    allow_customer_close = fields.Boolean('Pelanggan Boleh Menutup Tiket Sendiri')

    ticket_count = fields.Integer(compute='_compute_ticket_count')
    open_count = fields.Integer(compute='_compute_ticket_count')
    form_url = fields.Char(compute='_compute_form_url')

    def _compute_ticket_count(self):
        data = self.env['clickerp.helpdesk.ticket']._read_group([('team_id', 'in', self.ids)], ['team_id', 'closed'], ['__count'])
        total, opened = {}, {}
        for team, closed, count in data:
            total[team.id] = total.get(team.id, 0) + count
            if not closed:
                opened[team.id] = opened.get(team.id, 0) + count
        for rec in self:
            rec.ticket_count, rec.open_count = total.get(rec.id, 0), opened.get(rec.id, 0)

    def _compute_form_url(self):
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url')
        for rec in self:
            rec.form_url = '%s/helpdesk/%s' % (base, rec.id) if rec.use_website_form and rec.id else False

    @api.model_create_multi
    def create(self, vals_list):
        teams = super().create(vals_list)
        for team in teams:
            if not team.stage_ids:
                team.stage_ids = self.env['clickerp.helpdesk.stage'].search([('team_ids', '=', False)])
            if team.follower_user_ids:
                team.message_subscribe(partner_ids=team.follower_user_ids.partner_id.ids)
        return teams

    def write(self, vals):
        res = super().write(vals)
        if 'follower_user_ids' in vals:
            for team in self:
                team.message_subscribe(partner_ids=team.follower_user_ids.partner_id.ids)
        return res

    def _alias_get_creation_values(self):
        values = super()._alias_get_creation_values()
        values['alias_model_id'] = self.env['ir.model']._get_id('clickerp.helpdesk.ticket')
        if self.id:
            values['alias_defaults'] = repr({'team_id': self.id})
            values['alias_contact'] = 'everyone'
        return values

    def _lock_public_form(self):
        """Kiriman formulir publik ke satu tim diproses satu per satu. Kiriman ganda (tombol diklik dua kali) gagal serialisasi, diulang otomatis
        oleh Odoo, lalu masuk ke tiket pertama."""
        self.env.cr.execute('UPDATE clickerp_helpdesk_team SET write_date = write_date WHERE id = %s', [self.id], log_exceptions=False)

    def _first_stage(self):
        self.ensure_one()
        return self.stage_ids.sorted(lambda s: (s.sequence, s.id))[:1]

    def _close_stage(self):
        self.ensure_one()
        return self.auto_close_stage_id or self.stage_ids.filtered('fold').sorted('sequence')[:1]

    def action_open_tickets(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.name, 'res_model': 'clickerp.helpdesk.ticket',
                'view_mode': 'kanban,list,form,pivot,graph', 'domain': [('team_id', '=', self.id)],
                'context': {'default_team_id': self.id, 'search_default_open': 1}}

    # ------------------------------------------------------------------ penugasan
    def _pick_assignee(self, ticket):
        self.ensure_one()
        members = self.member_ids
        if not members or self.assign_method == 'manual':
            return self.env['res.users']
        if self.assign_method == 'expertise':
            tags = ticket.tag_ids
            if not tags:
                return self.env['res.users']
            members = self.expertise_ids.filtered(lambda e: e.tag_ids & tags).user_id & members
            if not members:
                return self.env['res.users']
        if self.assign_method == 'balanced' or self.assign_method == 'expertise':
            counts = dict(self.env['clickerp.helpdesk.ticket']._read_group(
                [('team_id', '=', self.id), ('closed', '=', False), ('user_id', 'in', members.ids)], ['user_id'], ['__count']))
            return min(members.sorted('id'), key=lambda u: counts.get(u, 0))
        # round-robin
        ordered = members.sorted('id')
        if self.last_assigned_id in ordered:
            idx = (list(ordered.ids).index(self.last_assigned_id.id) + 1) % len(ordered)
        else:
            idx = 0
        user = ordered[idx]
        self.sudo().last_assigned_id = user
        return user

    @api.model
    def _cron_auto_close(self):
        now = fields.Datetime.now()
        for team in self.search([('use_auto_close', '=', True)]):
            stage = team._close_stage()
            if not stage:
                continue
            limit = fields.Datetime.subtract(now, days=team.auto_close_days)
            tickets = self.env['clickerp.helpdesk.ticket'].search([('team_id', '=', team.id), ('closed', '=', False), ('write_date', '<', limit)])
            for ticket in tickets:
                ticket.stage_id = stage
                ticket.message_post(body=self.env._('Ditutup otomatis karena tidak ada aktivitas selama %s hari.', team.auto_close_days))
