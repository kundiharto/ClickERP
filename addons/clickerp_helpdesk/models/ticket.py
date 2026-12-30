import re
import secrets
from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL, html_escape
from odoo.tools.sql import escape_psql

from odoo.addons.clickerp_ai.models.ai_core import NOT_CONFIGURED
from odoo.addons.clickerp_guide.navigation import guide_error

PRIORITIES = [('0', 'Rendah'), ('1', 'Penting'), ('2', 'Tinggi'), ('3', 'Mendesak')]
URGENT = re.compile(r'\b(?:urgent|mendesak|darurat|emergency)\b', re.I)
# Yang boleh dibaca pelanggan portal dari tiketnya, lewat pintu mana pun. Selain ini (hasil pencarian nomor seri, garansi, langkah klaim) bisa memuat
# data orang lain atau catatan internal; yang perlu ditampilkan disusun di halaman portalnya. `access_token` milik tiketnya sendiri, dipakai tombol di email dan balasannya.
CUSTOMER_FIELDS = {'id', 'display_name', 'create_date', 'write_date', 'code', 'name', 'description', 'active', 'team_id', 'stage_id', 'partner_id', 'partner_email', 'priority', 'ticket_type_id', 'company_id',
                   'closed', 'close_date', 'can_customer_close', 'rating_score', 'rating_comment', 'rating_date', 'access_url', 'access_token', 'access_warning', 'message_ids', 'message_is_follower', 'message_partner_ids'}
RATINGS = [('5', 'Puas'), ('3', 'Biasa Saja'), ('1', 'Tidak Puas')]


class HelpdeskTicket(models.Model):
    _name = 'clickerp.helpdesk.ticket'
    _description = 'Tiket Helpdesk'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'portal.mixin', 'clickerp.smartfill.mixin']
    _order = 'priority desc, id desc'
    _primary_email = 'partner_email'

    _zf_ui_tier = {'name': 'primary', 'partner_id': 'primary', 'description': 'primary', 'team_id': 'primary', 'user_id': 'secondary',
                   'ticket_type_id': 'secondary', 'priority': 'secondary', 'tag_ids': 'secondary', 'partner_email': 'secondary', 'company_id': 'advanced'}
    _zf_derived = {'stage_id': 'tim', 'partner_email': 'pelanggan', 'company_id': 'tim'}
    _zf_preset_fields = ['ticket_type_id', 'priority', 'user_id']

    def _zf_preset_scope(self):
        return {'partner_id': self.partner_id.id}

    code = fields.Char('Nomor', readonly=True, copy=False, index=True)
    name = fields.Char('Subjek', required=True, tracking=True)
    description = fields.Html('Deskripsi')
    active = fields.Boolean(default=True)
    team_id = fields.Many2one('clickerp.helpdesk.team', 'Tim', required=True, index=True, tracking=True,
                              default=lambda s: s.env['clickerp.helpdesk.team'].search([], limit=1))
    stage_id = fields.Many2one('clickerp.helpdesk.stage', 'Tahap', tracking=True, index=True, group_expand='_read_group_stage_ids',
                               domain="[('team_ids', 'in', team_id)]", compute='_compute_stage_id', store=True, readonly=False, copy=False)
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', tracking=True, domain=[('share', '=', False)])
    partner_id = fields.Many2one('res.partner', 'Pelanggan', tracking=True)
    partner_email = fields.Char('Email Pelanggan', compute='_compute_partner_email', store=True, readonly=False)
    priority = fields.Selection(PRIORITIES, 'Prioritas', default='0', tracking=True)
    tag_ids = fields.Many2many('clickerp.helpdesk.tag', 'clickerp_hd_ticket_tag_rel', 'ticket_id', 'tag_id', string='Label')
    ticket_type_id = fields.Many2one('clickerp.helpdesk.type', 'Tipe Tiket')
    company_id = fields.Many2one(related='team_id.company_id', store=True)

    closed = fields.Boolean('Tertutup', compute='_compute_closed', store=True)
    close_date = fields.Datetime('Ditutup Pada', copy=False)
    assign_date = fields.Datetime('Ditugaskan Pada', copy=False)
    first_response_date = fields.Datetime('Respons Pertama', copy=False)
    hours_to_close = fields.Float('Jam hingga Ditutup', compute='_compute_hours', store=True, aggregator='avg')
    hours_to_first_response = fields.Float('Jam hingga Respons Pertama', compute='_compute_hours', store=True, aggregator='avg')

    sla_ids = fields.One2many('clickerp.helpdesk.ticket.sla', 'ticket_id', 'SLA')
    sla_deadline = fields.Datetime('Tenggat SLA', compute='_compute_sla', store=True)
    sla_failed = fields.Boolean('SLA Gagal', compute='_compute_sla', store=True)
    sla_failed_rate = fields.Float('SLA Gagal (%)', compute='_compute_sla_failed_rate', compute_sql='_compute_sql_sla_failed_rate', compute_sudo=True, aggregator='avg', digits=(5, 1),
                                   help='Bagian tiket yang melewati target, dihitung dari tiket yang punya target SLA. Tiket tanpa target tidak ikut dihitung.')

    rating_token = fields.Char(copy=False, default=lambda s: secrets.token_urlsafe(16), index=True)
    rating_score = fields.Selection(RATINGS, 'Rating', copy=False, tracking=True)
    rating_comment = fields.Text('Komentar Rating', copy=False)
    rating_date = fields.Datetime(copy=False)
    rating_value = fields.Integer(compute='_compute_rating_value', store=True)
    merged_into_id = fields.Many2one('clickerp.helpdesk.ticket', 'Digabung ke', copy=False)
    can_customer_close = fields.Boolean(related='team_id.allow_customer_close')

    # ------------------------------------------------------------------ compute
    @api.model
    def _read_group_stage_ids(self, stages, domain):
        team_id = self.env.context.get('default_team_id')
        if team_id:
            return self.env['clickerp.helpdesk.team'].browse(team_id).stage_ids
        return stages.search([])

    @api.depends('team_id')
    def _compute_stage_id(self):
        for rec in self:
            if not rec.stage_id or rec.stage_id not in rec.team_id.stage_ids:
                rec.stage_id = rec.team_id._first_stage()

    @api.depends('partner_id')
    def _compute_partner_email(self):
        for rec in self:
            if rec.partner_id and not rec.partner_email:
                rec.partner_email = rec.partner_id.email

    @api.depends('stage_id.fold')
    def _compute_closed(self):
        for rec in self:
            rec.closed = rec.stage_id.fold

    @api.depends('close_date', 'first_response_date', 'create_date')
    def _compute_hours(self):
        for rec in self:
            start = rec.create_date or fields.Datetime.now()
            rec.hours_to_close = (rec.close_date - start).total_seconds() / 3600 if rec.close_date else 0.0
            rec.hours_to_first_response = (rec.first_response_date - start).total_seconds() / 3600 if rec.first_response_date else 0.0

    @api.depends('sla_ids.status', 'sla_ids.deadline')
    def _compute_sla(self):
        for rec in self:
            ongoing = rec.sla_ids.filtered(lambda s: s.status == 'ongoing' and s.deadline)
            rec.sla_deadline = min(ongoing.mapped('deadline')) if ongoing else False
            rec.sla_failed = any(s.status == 'failed' for s in rec.sla_ids)

    @api.depends('sla_failed')
    def _compute_sla_failed_rate(self):
        for rec in self:
            rec.sla_failed_rate = 100.0 if rec.sla_failed else 0.0

    def _compute_sql_sla_failed_rate(self, table):
        """Kosong bagi tiket tanpa target atau yang dibatalkan, supaya rata-ratanya menjadi persentase dari tiket yang memang diukur."""
        return SQL('(CASE WHEN %s THEN 100.0 WHEN EXISTS (SELECT 1 FROM clickerp_helpdesk_ticket_sla target WHERE target.ticket_id = %s AND target.status != %s) THEN 0.0 END)',
                   table.sla_failed, table.id, 'cancelled')

    def _read_group_select(self, table, aggregate_spec):
        """Tiket yang belum ditutup atau belum direspons tidak ikut rata-rata; nol di sana berarti belum ada waktunya."""
        dates = {'hours_to_close:avg': 'close_date', 'hours_to_first_response:avg': 'first_response_date'}
        if aggregate_spec in dates:
            return SQL('AVG(%s) FILTER (WHERE %s IS NOT NULL)', table[aggregate_spec.split(':')[0]], table[dates[aggregate_spec]])
        return super()._read_group_select(table, aggregate_spec)

    @api.depends('rating_score')
    def _compute_rating_value(self):
        for rec in self:
            rec.rating_value = int(rec.rating_score) if rec.rating_score else 0

    @api.model
    def _has_field_access(self, field, operation):
        return super()._has_field_access(field, operation) and (self.env.su or not self.env.user.share or field.name in CUSTOMER_FIELDS)

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals.setdefault('code', self.env['ir.sequence'].next_by_code('clickerp.helpdesk.ticket') or '/')
        tickets = super().create(vals_list)
        for ticket in tickets:
            if not ticket.user_id:
                user = ticket.team_id._pick_assignee(ticket)
                if user:
                    ticket.user_id = user
            if ticket.partner_id:
                ticket.message_subscribe(partner_ids=ticket.partner_id.ids)
            ticket._sla_sync()
            ticket._on_stage_entered()
        return tickets

    def write(self, vals):
        stage_changed = 'stage_id' in vals
        before = {t.id: t.stage_id for t in self} if stage_changed else {}
        if 'user_id' in vals and vals['user_id']:
            vals = dict(vals, assign_date=fields.Datetime.now())
        res = super().write(vals)
        if stage_changed:
            for ticket in self:
                if before.get(ticket.id) != ticket.stage_id:
                    ticket._on_stage_entered()
        if {'priority', 'tag_ids', 'partner_id', 'team_id'} & set(vals):
            self._sla_sync()
        return res

    # ------------------------------------------------------------------ SLA
    def _sla_sync(self):
        for ticket in self:
            slas = ticket.team_id.sla_ids if ticket.team_id.use_sla else ticket.env['clickerp.helpdesk.sla']
            matching = slas.filtered(lambda s: s._matches(ticket))
            existing = ticket.sla_ids.sudo()   # hasil target hanya ditulis sistem
            # hapus yang tidak lagi cocok dan belum selesai/gagal
            stale = existing.filtered(lambda l: l.sla_id not in matching and l.status == 'ongoing')
            kept_slas = (existing - stale).sla_id
            stale.unlink()
            for sla in matching - kept_slas:
                start = fields.Datetime.now()
                reached = ticket.stage_id.sequence >= sla.stage_id.sequence and ticket.stage_id in ticket.team_id.stage_ids and ticket.closed
                self.env['clickerp.helpdesk.ticket.sla'].sudo().create({
                    'ticket_id': ticket.id, 'sla_id': sla.id, 'deadline': sla._deadline_from(start),
                    'status': 'cancelled' if ticket.stage_id.is_cancel else 'success' if reached else 'ongoing',
                    'reached_on': start if reached and not ticket.stage_id.is_cancel else False})

    def _on_stage_entered(self):
        self.ensure_one()
        now = fields.Datetime.now()
        stage = self.stage_id
        if stage.fold and not self.close_date:
            self.close_date = now
        elif not stage.fold and self.close_date:
            self.close_date = False
        self.sla_ids.sudo()._on_ticket_stage(stage, now)
        if stage.template_id and self.partner_email:
            stage.template_id.send_mail(self.id, force_send=False)
        if stage.rating_request and self.team_id.use_rating and self.partner_email:
            self._send_rating_request()

    # ------------------------------------------------------------------ respons pertama
    def message_post(self, **kwargs):
        message = super().message_post(**kwargs)
        # Catatan internal tidak pernah sampai ke pelanggan, jadi bukan respons.
        if message.message_type == 'comment' and not message.is_internal and not message.subtype_id.internal and message.subtype_id and not self.env.user.share:
            for rec in self.sudo().filtered(lambda t: not t.first_response_date):
                rec.first_response_date = fields.Datetime.now()
        return message

    # ------------------------------------------------------------------ email masuk
    @api.model
    def message_new(self, msg_dict, custom_values=None):
        values = dict(custom_values or {})
        values.setdefault('name', msg_dict.get('subject') or self.env._('Tiket Tanpa Subjek'))
        values.setdefault('description', msg_dict.get('body') or '')
        if msg_dict.get('author_id'):
            values.setdefault('partner_id', msg_dict['author_id'])
        values.setdefault('partner_email', msg_dict.get('email_from') or False)
        return super().message_new(msg_dict, custom_values=values)

    # ------------------------------------------------------------------ rating
    def get_rating_url(self, score):
        """Tautan rating (publik, bertoken); dipakai templat email."""
        self.ensure_one()
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url')
        return '%s/helpdesk/rate/%s/%s' % (base, self.rating_token, score)

    def _send_rating_request(self):
        self.ensure_one()
        self.env.ref('clickerp_helpdesk.mail_template_rating_request').clickerp_send(self, self.partner_email)

    def submit_rating(self, score, comment=''):
        self.ensure_one()
        if score not in dict(RATINGS):
            raise UserError(self.env._('Nilai rating tidak valid.'))
        if not self.team_id.use_rating:
            raise UserError(self.env._('Rating tidak aktif untuk tim ini.'))
        self.sudo().write({'rating_score': score, 'rating_comment': (comment or '')[:2000], 'rating_date': fields.Datetime.now()})
        self.sudo().message_post(body=self.env._('Rating pelanggan: %(score)s. %(comment)s',
                                                 score=dict(RATINGS)[score], comment=(comment or '')[:500]))
        return True

    # ------------------------------------------------------------------ AI (klasifikasi & draf balasan)
    def _knowledge_suggestions(self):
        """Hook: daftar artikel bantu [{'name','url','snippet'}]. Diisi modul jembatan (Knowledge); bawaan kosong."""
        return []

    def _ai_ticket_text(self):
        self.ensure_one()
        from odoo.tools import html2plaintext
        return 'Subjek: %s\nDeskripsi: %s' % (self.name, html2plaintext(self.description or '')[:3000])

    def _rule_classify(self, tags, types):
        """Tanpa AI: tipe/label yang namanya disebut utuh di tiket, dan prioritas dari kata mendesak."""
        self.ensure_one()
        text = self._ai_ticket_text()

        def named(records):
            return [r.name for r in records if re.search(r'(?<!\w)%s(?!\w)' % re.escape(r.name), text, re.I)]
        type_names = named(types)
        return {'tags': named(tags), 'type': type_names[0] if len(type_names) == 1 else None,
                'priority': '3' if URGENT.search(text) else None, 'reason': self.env._('Berdasarkan kata yang tertulis di tiket.')}

    def action_ai_classify(self):
        """AI mengusulkan label, tipe, dan prioritas dari isi tiket; hanya nilai yang sudah ada yang diterapkan."""
        self.ensure_one()
        tags = self.env['clickerp.helpdesk.tag'].search([])
        types = self.env['clickerp.helpdesk.type'].search([])
        system = ('Klasifikasikan tiket dukungan pelanggan. Jawab HANYA JSON: {"tags": ["nama label"], "type": "nama tipe atau null", '
                  '"priority": "0|1|2|3", "reason": "singkat"}. Pilih label/tipe HANYA dari daftar berikut. '
                  'Label: %s. Tipe: %s. Prioritas 0 rendah, 3 mendesak.') % (', '.join(tags.mapped('name')) or '-', ', '.join(types.mapped('name')) or '-')
        by_rule = False
        try:
            spec = self.env['clickerp.ai.service'].ask_json('helpdesk.classify', system, self._ai_ticket_text(), max_tokens=500)
        except UserError as exc:
            if exc.args[0] != NOT_CONFIGURED:
                raise
            spec, by_rule = self._rule_classify(tags, types), True
        by_tag = {t.name.lower(): t for t in tags}
        by_type = {t.name.lower(): t for t in types}
        vals = {}
        picked = [by_tag[str(n).lower()].id for n in spec.get('tags') or [] if str(n).lower() in by_tag]
        if picked:
            vals['tag_ids'] = [(4, i) for i in picked]
        ttype = by_type.get(str(spec.get('type') or '').lower())
        kept = []      # pilihan agen tidak ditimpa; hasil AI yang berbeda hanya disarankan
        if ttype and not self.ticket_type_id:
            vals['ticket_type_id'] = ttype.id
        elif ttype and ttype != self.ticket_type_id:
            kept.append(self.env._('tipe "%s"', ttype.name))
        priority = str(spec.get('priority'))
        if priority in dict(PRIORITIES):
            if self.priority in (False, '0'):
                vals['priority'] = priority
            elif priority != self.priority:
                kept.append(self.env._('prioritas "%s"', dict(PRIORITIES)[priority]))
        if vals:
            self.write(vals)
        reason = html_escape(str(spec.get('reason') or ''))[:500]
        if by_rule:
            body = self.env._('Klasifikasi tanpa AI diterapkan. %s', reason) if vals or kept else self.env._('Tidak ada tipe, label, atau kata mendesak yang dikenali di tiket ini.')
        else:
            body = self.env._('Klasifikasi AI diterapkan. %s', reason)
        if kept:
            body += ' ' + self.env._('Saran yang tidak diterapkan (sudah Anda isi): %s.', html_escape(', '.join(kept)))
        self.message_post(body=body)
        return vals

    def action_ai_draft_reply(self):
        """AI menulis DRAF balasan sebagai catatan internal; agen menyunting lalu mengirim sendiri."""
        self.ensure_one()
        articles = self._knowledge_suggestions()
        context = '\n'.join('- %s: %s' % (a['name'], a.get('snippet', '')) for a in articles[:3])
        system = ('Anda agen dukungan pelanggan yang sopan. Tulis draf balasan singkat dalam Bahasa Indonesia untuk tiket berikut. '
                  'Jangan menjanjikan hal yang tidak pasti. Gunakan artikel bantuan bila relevan.')
        text = self.env['clickerp.ai.service'].ask_text('helpdesk.reply', system, '%s\n\nArtikel bantuan:\n%s' % (self._ai_ticket_text(), context or '-'), max_tokens=800)
        self.message_post(body=self.env._('<b>Draf balasan AI (belum dikirim ke pelanggan):</b><br/>%s', html_escape(text).replace('\n', '<br/>')),
                          message_type='comment', subtype_xmlid='mail.mt_note')
        return text

    # ------------------------------------------------------------------ formulir publik
    @api.model
    def _clickerp_public_ticket(self, team, partner, email, subject, description, same=None, **extra):
        """Tiket dari formulir publik. Kiriman ulang (email + subjek sama, masih terbuka, 7 hari terakhir) masuk ke tiket yang ada.
        `same`: isian yang membedakan keluhannya, seperti nomor seri; alat yang berbeda berarti tiket yang berbeda. `extra`: isian tambahan biasa."""
        same = same or {}
        subject = (subject or '').strip()
        body = '<p>%s</p>' % str(html_escape(description or '')).replace('\n', '<br/>')
        recent = self.sudo().search([
            ('team_id', '=', team.id), ('partner_email', '=ilike', escape_psql(email)), ('name', '=ilike', escape_psql(subject)),
            '|', ('stage_id', '=', False), ('stage_id.fold', '=', False),
            ('create_date', '>=', fields.Datetime.now() - timedelta(days=7)), *((name, '=', value) for name, value in same.items())], limit=1)
        if recent:
            recent.message_post(body=Markup('<p>%s</p>%s') % (self.env._('Pelanggan mengirim ulang formulir:'), Markup(body)))
            return recent
        return self.sudo().create({'name': subject, 'description': body, 'team_id': team.id, 'partner_id': partner.id, 'partner_email': email, **extra, **same})

    # ------------------------------------------------------------------ aksi
    def action_close(self):
        for rec in self:
            stage = rec.team_id._close_stage()
            if not stage:
                raise guide_error(self.env, self.env._('Tim "%s" belum punya tahap penutup. Tandai satu tahap sebagai terlipat di Helpdesk ▸ Konfigurasi ▸ Tahap.', rec.team_id.name),
                                  'clickerp_helpdesk.action_stage', self.env._('Buka Tahap'), {'default_team_ids': rec.team_id.ids}, record=rec)
            rec.stage_id = stage
        return True

    def action_customer_close(self):
        """Dipanggil dari portal: pelanggan menutup tiketnya sendiri bila diizinkan tim."""
        self.ensure_one()
        if not self.team_id.allow_customer_close:
            raise AccessError(self.env._('Tim ini tidak mengizinkan pelanggan menutup tiket.'))
        stage = self.team_id._close_stage()
        if not stage:
            raise UserError(self.env._('Tidak ada tahap penutup.'))
        self.sudo().stage_id = stage
        self.sudo().message_post(body=self.env._('Tiket ditutup oleh pelanggan.'))
        return True

    def action_convert_to_lead(self):
        """Ubah menjadi peluang CRM (bila CRM terpasang); tiket diarsipkan dan tertaut di chatter."""
        self.ensure_one()
        if 'crm.lead' not in self.env:
            raise UserError(self.env._('Aplikasi CRM belum terpasang.'))
        lead = self.env['crm.lead'].create({
            'name': self.name, 'partner_id': self.partner_id.id, 'email_from': self.partner_email,
            'description': self.description})
        lead.message_post(body=self.env._('Dibuat dari tiket helpdesk %s.', self.code))
        self.message_post(body=self.env._('Diubah menjadi peluang: %s', lead.name))
        self.active = False
        return {'type': 'ir.actions.act_window', 'res_model': 'crm.lead', 'res_id': lead.id, 'view_mode': 'form'}

    def action_open_merge(self):
        wiz = self.env['clickerp.helpdesk.merge.wizard'].create({
            'ticket_ids': [(6, 0, self.ids)], 'target_id': self[:1].id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Gabungkan Tiket'), 'res_model': wiz._name, 'res_id': wiz.id, 'view_mode': 'form', 'target': 'new'}

    def _compute_access_url(self):
        super()._compute_access_url()
        for rec in self:
            rec.access_url = '/my/tickets/%s' % rec.id

    @api.model
    def _cron_sla(self):
        return self.env['clickerp.helpdesk.ticket.sla']._cron_fail_overdue()
