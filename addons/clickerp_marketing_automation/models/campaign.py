import ast
import secrets
from datetime import datetime, timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.safe_eval import safe_eval

TRIGGER_TYPES = [
    ('filter', 'Filter'),
    ('date', 'Tanggal'),
    ('anniversary', 'Hari Jadi'),
    ('event', 'Peristiwa'),
    ('manual', 'Manual'),
    ('webhook', 'Webhook'),
]

EVENT_TYPES = [
    ('subscribe', 'Berlangganan ke Daftar'),
    ('cart', 'Produk di Keranjang'),
    ('purchase', 'Produk Dibeli'),
]


def eval_domain(text, env):
    """Ubah string domain (hasil widget domain) menjadi daftar. Aman terhadap `context_today()` dll."""
    text = (text or '[]').strip() or '[]'
    try:
        return ast.literal_eval(text)
    except (ValueError, SyntaxError):
        import datetime as dt
        from dateutil.relativedelta import relativedelta
        ctx = {'uid': env.uid, 'datetime': dt, 'relativedelta': relativedelta, 'time': __import__('time'),
               'context_today': lambda: fields.Date.context_today(env['res.users'])}
        return safe_eval(text, ctx)


class MarketingCampaign(models.Model):
    _name = 'marketing.campaign'
    _description = 'Kampanye Otomasi Pemasaran'
    _inherit = ['mail.thread']
    _order = 'id desc'

    name = fields.Char('Nama', required=True, tracking=True)
    state = fields.Selection([('draft', 'Baru'), ('running', 'Berjalan'), ('stopped', 'Dihentikan')],
                             'Status', default='draft', required=True, tracking=True, index=True, copy=False)
    model_id = fields.Many2one('ir.model', 'Target', required=True, ondelete='cascade',
                               domain="[('is_mail_thread', '=', True), ('transient', '=', False)]",
                               default=lambda s: s.env['ir.model']._get('res.partner'), tracking=True)
    model_name = fields.Char(related='model_id.model', string='Nama Model', store=True)
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', default=lambda s: s.env.user)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    # ---- pendaftaran (pemicu)
    trigger_type = fields.Selection(TRIGGER_TYPES, 'Tipe Pemicu', default='filter', required=True, tracking=True)
    domain = fields.Char('Filter', default='[]', help='Hanya record yang cocok yang didaftarkan.')
    filter_id = fields.Many2one('ir.filters', 'Daftar Dinamis', domain="[('model_id', '=', model_name)]",
                                help='Filter favorit yang dipakai bersama (menggantikan filter di atas).')
    date_field_id = fields.Many2one('ir.model.fields', 'Kolom Tanggal',
                                    domain="[('model_id', '=', model_id), ('ttype', 'in', ('date', 'datetime'))]")
    date_offset_days = fields.Integer('Jeda (hari)', help='Pemicu dihitung dari tanggal record + jeda ini (boleh negatif).')
    event_type = fields.Selection(EVENT_TYPES, 'Peristiwa', help='Hanya untuk target Kontak (res.partner).')
    event_list_ids = fields.Many2many('mailing.list', 'marketing_campaign_event_list_rel', 'campaign_id', 'list_id',
                                      string='Daftar Mailing', help='Kosong = daftar mana pun.')
    event_product_ids = fields.Many2many('product.product', 'marketing_campaign_event_product_rel', 'campaign_id', 'product_id',
                                         string='Produk', help='Kosong = produk apa pun.')
    use_calendar = fields.Boolean('Gunakan Kalender', help='Aktivitas hanya dijalankan pada jam kerja kalender di bawah.')
    calendar_id = fields.Many2one('resource.calendar', 'Kalender Kerja', default=lambda s: s.env.company.resource_calendar_id)
    re_enroll = fields.Boolean('Peserta dapat mendaftar ulang')
    unique_field_id = fields.Many2one('ir.model.fields', 'Deduplikasi via',
                                      domain="[('model_id', '=', model_id), ('ttype', 'in', ('char', 'integer'))]",
                                      help='Record dengan nilai kolom ini yang sama dengan peserta lain tidak didaftarkan lagi.')
    webhook_token = fields.Char('Token Webhook', default=lambda s: secrets.token_urlsafe(16), copy=False, readonly=True)
    webhook_url = fields.Char(compute='_compute_webhook_url')
    last_sync_date = fields.Datetime('Sinkron Terakhir', copy=False, readonly=True)
    activity_ids = fields.One2many('marketing.activity', 'campaign_id', 'Aktivitas', copy=False)
    participant_ids = fields.One2many('marketing.participant', 'campaign_id', 'Peserta')
    trace_ids = fields.One2many('marketing.trace', 'campaign_id', 'Jejak')
    running_count = fields.Integer('Berjalan', compute='_compute_counts')
    completed_count = fields.Integer('Selesai', compute='_compute_counts')
    total_count = fields.Integer('Total', compute='_compute_counts')
    test_count = fields.Integer('Peserta Uji', compute='_compute_counts')
    mailing_count = fields.Integer('Mailing', compute='_compute_mail_counts')
    sms_count = fields.Integer('SMS', compute='_compute_mail_counts')
    click_count = fields.Integer('Klik', compute='_compute_mail_counts')

    # ---------- satu alamat email = satu peserta (bawaan) ----------
    @api.model
    def _default_unique_field(self, model_name):
        if model_name in self.env and 'email_normalized' in self.env[model_name]._fields and self.env[model_name]._fields['email_normalized'].store:
            return self.env['ir.model.fields']._get(model_name, 'email_normalized')
        return self.env['ir.model.fields']

    @api.onchange('model_id')
    def _onchange_model_unique_field(self):
        if self.unique_field_id.model_id != self.model_id:
            self.unique_field_id = self._default_unique_field(self.model_id.model)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'unique_field_id' not in vals:
                model = self.env['ir.model'].browse(vals['model_id']) if vals.get('model_id') else self.env['ir.model']._get('res.partner')
                vals['unique_field_id'] = self._default_unique_field(model.model).id
        return super().create(vals_list)

    # ---------- komputasi ----------
    def _compute_webhook_url(self):
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url') or ''
        for c in self:
            c.webhook_url = f'{base}/marketing_automation/webhook/{c.webhook_token}' if c.trigger_type == 'webhook' else False

    @api.depends('participant_ids.state', 'participant_ids.is_test')
    def _compute_counts(self):
        data = self.env['marketing.participant']._read_group(
            [('campaign_id', 'in', self.ids)], ['campaign_id', 'state', 'is_test'], ['__count'])
        counts = {c.id: {'running': 0, 'completed': 0, 'test': 0} for c in self}
        for campaign, state, is_test, n in data:
            if is_test:
                counts[campaign.id]['test'] += n
            elif state == 'running':
                counts[campaign.id]['running'] += n
            elif state == 'completed':
                counts[campaign.id]['completed'] += n
        for c in self:
            d = counts[c.id]
            c.running_count, c.completed_count, c.test_count = d['running'], d['completed'], d['test']
            c.total_count = d['running'] + d['completed']

    @api.depends('activity_ids.mailing_id')
    def _compute_mail_counts(self):
        for c in self:
            mails = c.activity_ids.filtered(lambda a: a.activity_type == 'send_email').mailing_id
            sms = c.activity_ids.filtered(lambda a: a.activity_type == 'send_sms').mailing_id
            c.mailing_count = len(mails.mailing_trace_ids)
            c.sms_count = len(sms.mailing_trace_ids)
            c.click_count = self.env['link.tracker.click'].search_count([('mass_mailing_id', 'in', (mails | sms).ids)])

    @api.constrains('trigger_type', 'model_name', 'event_type')
    def _check_event(self):
        for c in self:
            if c.trigger_type == 'event':
                if c.model_name != 'res.partner':
                    raise ValidationError(self.env._('Pemicu Peristiwa hanya untuk target Kontak.'))
                if not c.event_type:
                    raise ValidationError(self.env._('Pilih jenis peristiwa.'))

    @api.constrains('trigger_type', 'date_field_id')
    def _check_trigger(self):
        for c in self:
            if c.trigger_type in ('date', 'anniversary') and not c.date_field_id:
                raise ValidationError(self.env._('Pilih "Kolom Tanggal" untuk pemicu Tanggal atau Hari Jadi.'))

    @api.onchange('model_id')
    def _onchange_model_id(self):
        self.domain = '[]'
        self.filter_id = False
        self.date_field_id = False
        self.unique_field_id = False

    # ---------- filter ----------
    def _get_domain(self):
        self.ensure_one()
        if self.filter_id:
            return eval_domain(self.filter_id.domain, self.env)
        return eval_domain(self.domain, self.env)

    def _matching_records(self, limit=10000):
        self.ensure_one()
        return self.env[self.model_name].search(self._get_domain(), limit=limit)

    # ---------- siklus ----------
    def _check_replace_activities(self):
        """Templat/AI menghapus aktivitas lama; wajib disetujui eksplisit."""
        self.ensure_one()
        if self.activity_ids and not self.env.context.get('campaign_replace_activities'):
            raise UserError(self.env._('Kampanye ini sudah berisi aktivitas. Centang "Ganti aktivitas yang sudah ada" untuk menimpanya.'))

    def action_start(self):
        for c in self:
            if not c.activity_ids:
                raise UserError(self.env._('Tambahkan setidaknya satu aktivitas sebelum memulai kampanye.'))
            if c.state == 'running':
                continue
            was_stopped = c.state == 'stopped'
            c.write({'state': 'running', 'last_sync_date': fields.Datetime.now()})
            if was_stopped:
                self.env['marketing.trace'].search([
                    ('campaign_id', '=', c.id), ('state', '=', 'canceled'), ('state_msg', '=', 'Kampanye dihentikan'),
                ]).write({'state': 'scheduled', 'state_msg': False})
            c._sync_participants()
        return True

    def action_stop(self):
        for c in self:
            self.env['marketing.trace'].search([('campaign_id', '=', c.id), ('state', '=', 'scheduled'),
                                                ('participant_id.is_test', '=', False)]).write(
                {'state': 'canceled', 'state_msg': 'Kampanye dihentikan'})
            c.state = 'stopped'
        return True

    def action_reset_draft(self):
        self.write({'state': 'draft'})

    # ---------- pendaftaran ----------
    def _enroll_records(self, records, is_test=False):
        """Daftarkan record sebagai peserta; kembalikan peserta baru."""
        self.ensure_one()
        Participant = self.env['marketing.participant']
        created = Participant
        if not self.activity_ids.filtered(lambda a: not a.parent_id):
            return created
        for rec in records:
            existing = Participant.search([('campaign_id', '=', self.id), ('res_id', '=', rec.id), ('is_test', '=', is_test)])
            if not is_test:
                if existing and not (self.re_enroll and not existing.filtered(lambda p: p.state == 'running')):
                    continue
                if self.unique_field_id:
                    value = rec[self.unique_field_id.sudo().name]
                    if value:
                        others = self.env[self.model_name].search([(self.unique_field_id.sudo().name, '=', value), ('id', '!=', rec.id)])
                        if Participant.search_count([('campaign_id', '=', self.id), ('res_id', 'in', others.ids), ('is_test', '=', False)]):
                            continue
            participant = Participant.create({
                'campaign_id': self.id, 'res_id': rec.id, 'is_test': is_test,
                'state': 'test' if is_test else 'running'})
            participant._schedule_roots()
            created |= participant
        return created

    def _sync_participants(self):
        """Daftarkan record baru sesuai pemicu (dipanggil cron & saat Mulai)."""
        for c in self.filtered(lambda x: x.state == 'running'):
            now = fields.Datetime.now()
            if c.trigger_type == 'filter':
                taken = set(c.participant_ids.filtered(lambda p: not p.is_test).mapped('res_id'))
                records = c._matching_records().filtered(lambda r: r.id not in taken)
                c._enroll_records(records)
            elif c.trigger_type == 'date' and c.date_field_id:
                c._sync_by_date(now)
            elif c.trigger_type == 'anniversary' and c.date_field_id:
                c._sync_anniversary(now)
            c.last_sync_date = now

    def _sync_by_date(self, now):
        self.ensure_one()
        offset = timedelta(days=self.date_offset_days)
        field = self.date_field_id.sudo()   # pengguna pemasaran tidak berhak membaca ir.model.fields
        low = (self.last_sync_date or now) - offset
        high = now - offset
        if field.ttype == 'date':
            low, high = low.date(), high.date()
        domain = self._get_domain() + [(field.name, '>', low), (field.name, '<=', high)]
        taken = set(self.participant_ids.filtered(lambda p: not p.is_test).mapped('res_id'))
        records = self.env[self.model_name].search(domain, limit=10000).filtered(lambda r: r.id not in taken)
        self._enroll_records(records)

    def _sync_anniversary(self, now):
        self.ensure_one()
        target = (now - timedelta(days=self.date_offset_days)).date()
        name = self.date_field_id.sudo().name
        records = self.env[self.model_name].search(self._get_domain() + [(name, '!=', False)], limit=20000)
        picked = self.env[self.model_name]
        for rec in records:
            value = rec[name]
            value = value.date() if isinstance(value, datetime) else value
            if value and (value.month, value.day) == (target.month, target.day):
                already = self.participant_ids.filtered(
                    lambda p: p.res_id == rec.id and not p.is_test and p.create_date.year == now.year)
                if not already:
                    picked |= rec
        # hari jadi selalu boleh mendaftar ulang tiap tahun
        previous = self.re_enroll
        self.re_enroll = True
        self._enroll_records(picked)
        self.re_enroll = previous

    @api.model
    def _cron_sync_participants(self):
        self.search([('state', '=', 'running'), ('trigger_type', 'in', ('filter', 'date', 'anniversary'))])._sync_participants()

    # ---------- uji ----------
    def action_open_test_wizard(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Luncurkan Uji'), 'res_model': 'marketing.campaign.test.wizard',
                'view_mode': 'form', 'target': 'new', 'context': {'default_campaign_id': self.id}}

    def action_open_enroll_wizard(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Daftarkan Peserta'), 'res_model': 'marketing.campaign.enroll.wizard',
                'view_mode': 'form', 'target': 'new', 'context': {'default_campaign_id': self.id}}

    def action_open_ai_wizard(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tanya AI'), 'res_model': 'marketing.campaign.ai.wizard',
                'view_mode': 'form', 'target': 'new', 'context': {'default_campaign_id': self.id}}

    # ---------- peristiwa ----------
    @api.model
    def _trigger_event(self, kind, partner, products=None, lists=None):
        """Daftarkan kontak ke kampanye Berjalan yang pemicunya peristiwa `kind`."""
        if not partner:
            return
        campaigns = self.sudo().search([('state', '=', 'running'), ('trigger_type', '=', 'event'), ('event_type', '=', kind)])
        for c in campaigns:
            if c.event_list_ids and not (lists and (lists & c.event_list_ids)):
                continue
            if c.event_product_ids and not (products and (products & c.event_product_ids)):
                continue
            if not self.env['res.partner'].sudo().search_count([('id', '=', partner.id)] + c._get_domain()):
                continue
            c._enroll_records(partner.sudo())

    # ---------- kalender ----------
    def _next_work_time(self, dt):
        """Geser waktu ke jam kerja berikutnya bila kampanye memakai kalender."""
        self.ensure_one()
        if not self.use_calendar or not self.calendar_id:
            return dt
        from datetime import timezone
        from zoneinfo import ZoneInfo
        # jam kerja kalender dibaca menurut zona awal rentang: pakai zona perusahaan, bukan UTC
        start = dt.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(self.env.company.tz or 'UTC'))
        end = start + timedelta(days=21)
        intervals = self.calendar_id._work_intervals_batch(start, end)[False]
        for s, e, _rec in intervals:
            if e > start:
                return max(s, start).astimezone(timezone.utc).replace(tzinfo=None)
        return dt

    def action_open_template_wizard(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Muat Templat'), 'res_model': 'marketing.campaign.template.wizard',
                'view_mode': 'form', 'target': 'new', 'context': {'default_campaign_id': self.id}}

    # ---------- navigasi ----------
    def action_open_workflow(self):
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'clickerp_marketing_workflow', 'name': self.name,
                'context': {'campaign_id': self.id}}

    def _open(self, name, model, domain, views='list,form', ctx=None):
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'view_mode': views,
                'domain': domain, 'context': ctx or {}}

    def action_view_participants(self):
        self.ensure_one()
        return self._open(self.env._('Peserta'), 'marketing.participant',
                          [('campaign_id', '=', self.id), ('is_test', '=', False)])

    def action_view_tests(self):
        self.ensure_one()
        return self._open(self.env._('Peserta Uji'), 'marketing.participant',
                          [('campaign_id', '=', self.id), ('is_test', '=', True)])

    def action_view_traces(self):
        self.ensure_one()
        return self._open(self.env._('Jejak'), 'marketing.trace', [('campaign_id', '=', self.id)])

    def action_view_mailings(self):
        self.ensure_one()
        mailings = self.activity_ids.filtered(lambda a: a.activity_type == 'send_email').mailing_id
        return self._open(self.env._('Mailing'), 'mailing.trace', [('mass_mailing_id', 'in', mailings.ids)])

    def action_view_sms(self):
        self.ensure_one()
        mailings = self.activity_ids.filtered(lambda a: a.activity_type == 'send_sms').mailing_id
        return self._open(self.env._('SMS'), 'mailing.trace', [('mass_mailing_id', 'in', mailings.ids)])

    def action_view_clicks(self):
        self.ensure_one()
        mailings = self.activity_ids.mailing_id
        return self._open(self.env._('Klik'), 'link.tracker.click', [('mass_mailing_id', 'in', mailings.ids)])

    # ---------- data untuk alur kerja visual ----------
    def get_workflow(self):
        self.ensure_one()

        def node(a):
            return {
                'id': a.id, 'name': a.name, 'type': a.activity_type, 'type_label': dict(a._fields['activity_type'].selection)[a.activity_type],
                'branch': a.branch, 'summary': a._summary(),
                'success': a.success_count, 'rejected': a.rejected_count, 'scheduled': a.scheduled_count,
                'sent': a.stat_sent, 'opened': a.stat_opened, 'clicked': a.stat_clicked, 'replied': a.stat_replied,
                'bounced': a.stat_bounced,
                'children': [node(c) for c in a.child_ids.sorted('sequence')],
            }
        roots = self.activity_ids.filtered(lambda a: not a.parent_id).sorted('sequence')
        return {
            'id': self.id, 'name': self.name, 'state': self.state, 'trigger': dict(self._fields['trigger_type'].selection)[self.trigger_type],
            'target': self.model_id.name, 'running': self.running_count, 'completed': self.completed_count, 'total': self.total_count,
            'roots': [node(a) for a in roots],
        }
