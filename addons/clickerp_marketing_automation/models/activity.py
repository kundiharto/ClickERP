from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .campaign import eval_domain

ACTIVITY_TYPES = [
    ('send_email', 'Kirim Email'),
    ('send_sms', 'Kirim SMS'),
    ('log_note', 'Log Catatan'),
    ('wait', 'Jeda'),
    ('new_path', 'Jalur Baru'),
    ('split', 'Pemisahan If/Else'),
    ('wait_condition', 'Jeda Kondisi'),
    ('update_subscription', 'Perbarui Langganan'),
    ('coupon', 'Kupon'),
    ('create_activity', 'Buat Aktivitas'),
    ('update_record', 'Perbarui Rekaman'),
    ('server_action', 'Tindakan Server'),
]
INTERVALS = [('hours', 'Jam'), ('days', 'Hari'), ('weeks', 'Minggu'), ('months', 'Bulan')]
INTERACTIONS = [('open', 'Dibuka'), ('click', 'Diklik'), ('reply', 'Dibalas'), ('bounce', 'Bounce')]


def add_interval(dt, number, kind):
    return dt + relativedelta(**{kind: number or 0})


class MarketingActivity(models.Model):
    _name = 'marketing.activity'
    _description = 'Aktivitas Otomasi Pemasaran'
    _order = 'sequence, id'

    name = fields.Char('Nama', required=True)
    sequence = fields.Integer('Urutan', default=10)
    campaign_id = fields.Many2one('marketing.campaign', required=True, ondelete='cascade', index=True)
    model_id = fields.Many2one(related='campaign_id.model_id')
    model_name = fields.Char(related='campaign_id.model_name')
    activity_type = fields.Selection(ACTIVITY_TYPES, 'Tipe', default='send_email', required=True)
    parent_id = fields.Many2one('marketing.activity', 'Aktivitas Induk', ondelete='cascade', index=True,
                                domain="[('campaign_id', '=', campaign_id)]")
    child_ids = fields.One2many('marketing.activity', 'parent_id', 'Langkah Berikutnya')
    branch = fields.Selection([('default', 'Lanjut'), ('yes', 'Ya / Terpenuhi'), ('no', 'Tidak / Tidak Terpenuhi')],
                              'Cabang', default='default', required=True,
                              help='Cabang dari induk Pemisahan If/Else atau Jeda Kondisi yang menjalankan langkah ini.')
    activity_domain = fields.Char('Filter', default='[]', help='Pada aktivitas biasa: record yang tidak cocok dilewati (Ditolak). Pada Pemisahan/Jeda Kondisi: syarat.')
    # email / sms / catatan
    subject = fields.Char('Subjek')
    body_html = fields.Html('Isi Email', sanitize=False)
    email_from = fields.Char('Pengirim')
    sms_body = fields.Text('Isi SMS')
    note_body = fields.Text('Catatan')
    mailing_id = fields.Many2one('mailing.mailing', 'Mailing', copy=False, readonly=True)
    # jeda
    interval_number = fields.Integer('Lama Jeda', default=1)
    interval_type = fields.Selection(INTERVALS, 'Satuan', default='days')
    # kondisi
    condition_mode = fields.Selection([('filter', 'Filter'), ('interaction', 'Interaksi')], 'Berdasarkan', default='filter')
    interaction = fields.Selection(INTERACTIONS, 'Interaksi', default='open')
    source_activity_id = fields.Many2one('marketing.activity', 'Aktivitas Sumber', domain="[('campaign_id', '=', campaign_id), ('activity_type', 'in', ('send_email', 'send_sms'))]")
    timeout_number = fields.Integer('Batas Waktu')
    timeout_type = fields.Selection(INTERVALS, 'Satuan Batas', default='days')
    # tindakan
    subscription_action = fields.Selection([('add', 'Tambahkan ke Daftar'), ('remove', 'Hapus dari Daftar')], 'Aksi Langganan', default='add')
    list_ids = fields.Many2many('mailing.list', string='Daftar Mailing')
    mail_activity_type_id = fields.Many2one('mail.activity.type', 'Tipe Aktivitas')
    activity_summary = fields.Char('Ringkasan Aktivitas')
    activity_deadline_days = fields.Integer('Tenggat (hari)', default=3)
    update_field_id = fields.Many2one('ir.model.fields', 'Kolom', domain="[('model_id', '=', model_id), ('store', '=', True), ('readonly', '=', False)]")
    update_value = fields.Char('Nilai Baru')
    loyalty_program_id = fields.Many2one('loyalty.program', 'Program Kupon', domain="[('program_type', '=', 'coupons')]")
    server_action_id = fields.Many2one('ir.actions.server', 'Tindakan Server', domain="[('model_id', '=', model_id)]")
    # statistik
    trace_ids = fields.One2many('marketing.trace', 'activity_id')
    success_count = fields.Integer('Sukses', compute='_compute_counts')
    rejected_count = fields.Integer('Ditolak', compute='_compute_counts')
    scheduled_count = fields.Integer('Terjadwal', compute='_compute_counts')
    stat_sent = fields.Integer('Terkirim', compute='_compute_stats')
    stat_opened = fields.Integer('Dibuka', compute='_compute_stats')
    stat_clicked = fields.Integer('Klik', compute='_compute_stats')
    stat_replied = fields.Integer('Dibalas', compute='_compute_stats')
    stat_bounced = fields.Integer('Bounce', compute='_compute_stats')

    # ---------- komputasi ----------
    @api.depends('trace_ids.state')
    def _compute_counts(self):
        data = self.env['marketing.trace']._read_group([('activity_id', 'in', self.ids)], ['activity_id', 'state'], ['__count'])
        counts = {}
        for act, state, n in data:
            counts.setdefault(act.id, {})[state] = n
        for a in self:
            c = counts.get(a.id, {})
            a.success_count = c.get('processed', 0)
            a.rejected_count = c.get('rejected', 0) + c.get('error', 0)
            a.scheduled_count = c.get('scheduled', 0)

    @api.depends('mailing_id', 'trace_ids.mailing_trace_ids.trace_status')
    def _compute_stats(self):
        for a in self:
            traces = a.trace_ids.mailing_trace_ids
            a.stat_sent = len(traces.filtered(lambda t: t.trace_status in ('sent', 'open', 'reply')))
            a.stat_opened = len(traces.filtered(lambda t: t.trace_status in ('open', 'reply')))
            a.stat_replied = len(traces.filtered(lambda t: t.trace_status == 'reply'))
            a.stat_bounced = len(traces.filtered(lambda t: t.trace_status == 'bounce'))
            a.stat_clicked = len(traces.filtered(lambda t: t.links_click_datetime))

    def _summary(self):
        self.ensure_one()
        t = self.activity_type
        if t == 'wait':
            return f'{self.interval_number} {dict(INTERVALS)[self.interval_type].lower()}'
        if t in ('send_email',):
            return self.subject or ''
        if t == 'send_sms':
            return (self.sms_body or '')[:60]
        if t in ('split', 'wait_condition'):
            if self.condition_mode == 'interaction':
                return self.env._('Jika %s', dict(self._fields['interaction'].selection)[self.interaction].lower())
            return self.env._('Jika cocok filter')
        if t == 'update_subscription':
            return ', '.join(self.list_ids.mapped('name'))
        if t == 'coupon':
            return self.loyalty_program_id.name or ''
        if t == 'update_record':
            return f'{self.update_field_id.field_description or ""} = {self.update_value or ""}'
        if t == 'server_action':
            return self.server_action_id.name or ''
        return self.activity_summary or self.note_body or ''

    @api.constrains('parent_id')
    def _check_no_cycle(self):
        if self._has_cycle('parent_id'):
            raise ValidationError(self.env._('Aktivitas tidak boleh menjadi induk dirinya sendiri.'))
        for a in self:
            if a.parent_id and a.parent_id.campaign_id != a.campaign_id:
                raise ValidationError(self.env._('Induk harus berada di kampanye yang sama.'))

    @api.constrains('activity_type', 'branch', 'parent_id')
    def _check_branch(self):
        for a in self:
            if a.branch != 'default' and a.parent_id.activity_type not in ('split', 'wait_condition'):
                raise ValidationError(self.env._('Cabang Ya/Tidak hanya untuk langkah di bawah Pemisahan If/Else atau Jeda Kondisi.'))

    def write(self, vals):
        res = super().write(vals)
        if {'subject', 'body_html', 'sms_body', 'email_from'} & set(vals) and not self.env.context.get('ma_sync'):
            for a in self.filtered('mailing_id'):
                a.mailing_id.with_context(ma_sync=True).write(a._mailing_vals(update=True))
        return res

    def action_design_email(self):
        """Buka editor desain email (drag-and-drop) milik mass mailing untuk aktivitas ini."""
        self.ensure_one()
        if self.activity_type != 'send_email':
            raise UserError(self.env._('Desain hanya untuk aktivitas Kirim Email.'))
        mailing = self._get_mailing()
        return {'type': 'ir.actions.act_window', 'res_model': 'mailing.mailing', 'res_id': mailing.id,
                'view_mode': 'form', 'target': 'current'}

    # ---------- mailing ----------
    def _mailing_vals(self, update=False):
        self.ensure_one()
        is_sms = self.activity_type == 'send_sms'
        vals = {
            'subject': self.subject or self.name,
            'email_from': self.email_from or self.campaign_id.user_id.email_formatted or self.env.company.email_formatted,
        }
        if is_sms:
            vals.update(body_plaintext=self.sms_body or '')
        else:
            vals.update(body_html=self.body_html or '', body_arch=self.body_html or '')
        if not update:
            vals.update({
                'mailing_type': 'sms' if is_sms else 'mail',
                'mailing_model_id': self.campaign_id.model_id.id,
                'mailing_domain': '[]',
                'marketing_activity_id': self.id,
                'user_id': self.campaign_id.user_id.id or self.env.user.id,
                'keep_archives': True,
            })
        return vals

    def _get_mailing(self):
        self.ensure_one()
        if not self.mailing_id:
            vals = self._mailing_vals()
            if self.activity_type == 'send_sms':
                vals.pop('subject', None)
                vals.setdefault('subject', self.name)
            self.mailing_id = self.env['mailing.mailing'].sudo().create(vals)
        return self.mailing_id

    # ---------- utilitas ----------
    def _record_matches(self, record, domain_text):
        domain = eval_domain(domain_text, self.env)
        if not domain:
            return True
        return bool(self.env[record._name].search_count([('id', '=', record.id)] + domain))

    @api.model
    def _message_types(self):
        """Langkah yang punya kejadian (dibuka, dibalas, …). Modul lain menambahkan jenisnya."""
        return ('send_email', 'send_sms')

    def _source_activity(self):
        self.ensure_one()
        if self.source_activity_id:
            return self.source_activity_id
        parent = self.parent_id
        while parent:
            if parent.activity_type in self._message_types():
                return parent
            parent = parent.parent_id
        return self.browse()

    def _interaction_met(self, participant):
        self.ensure_one()
        source = self._source_activity()
        if not source:
            return False
        traces = participant.trace_ids.filtered(lambda t: t.activity_id == source).mailing_trace_ids
        kind = self.interaction
        if kind == 'open':
            return any(t.trace_status in ('open', 'reply') for t in traces)
        if kind == 'reply':
            return any(t.trace_status == 'reply' for t in traces)
        if kind == 'bounce':
            return any(t.trace_status == 'bounce' for t in traces)
        return any(t.links_click_datetime for t in traces)

    def _condition_met(self, trace, record):
        self.ensure_one()
        if self.condition_mode == 'interaction':
            return self._interaction_met(trace.participant_id)
        return self._record_matches(record, self.activity_domain)

    # ---------- eksekusi ----------
    # Setiap handler mengembalikan (state, pesan, cabang). state: processed | rejected | wait
    # Untuk `wait`, pesan boleh berupa waktu pemeriksaan berikutnya; bawaannya satu jam lagi.
    def _run(self, trace, record):
        self.ensure_one()
        if self.activity_type not in ('split', 'wait_condition') and self.activity_domain not in (False, '[]', ''):
            if not self._record_matches(record, self.activity_domain):
                return 'rejected', self.env._('Tidak cocok dengan filter aktivitas.'), 'default'
        return getattr(self, '_run_' + self.activity_type)(trace, record)

    def _run_new_path(self, trace, record):
        return 'processed', False, 'default'

    def _run_wait(self, trace, record):
        return 'processed', False, 'default'

    def _run_log_note(self, trace, record):
        record.message_post(body=self.note_body or self.name, message_type='comment', subtype_xmlid='mail.mt_note')
        return 'processed', False, 'default'

    def _run_send_email(self, trace, record):
        return self._send_mailing(trace, record)

    def _run_send_sms(self, trace, record):
        return self._send_mailing(trace, record)

    def _send_mailing(self, trace, record):
        mailing = self._get_mailing()
        mailing._action_send_mail([record.id])
        mtrace = self.env['mailing.trace'].search([
            ('mass_mailing_id', '=', mailing.id), ('model', '=', record._name), ('res_id', '=', record.id),
            ('marketing_trace_id', '=', False)], order='id desc', limit=1)
        if not mtrace:
            return 'rejected', self.env._('Tidak ada penerima valid (alamat kosong atau masuk daftar blokir).'), 'default'
        mtrace.marketing_trace_id = trace
        if mtrace.trace_status == 'cancel':
            if mtrace.failure_type in ('mail_bl', 'mail_optout', 'sms_blacklist', 'sms_optout'):
                trace.participant_id.state = 'unsubscribed'
            return 'rejected', mtrace.failure_reason or mtrace.failure_type or self.env._('Dibatalkan'), 'default'
        if mtrace.trace_status == 'error':
            return 'rejected', mtrace.failure_reason or self.env._('Gagal dikirim'), 'default'
        return 'processed', False, 'default'

    def _run_split(self, trace, record):
        return 'processed', False, 'yes' if self._condition_met(trace, record) else 'no'

    def _run_wait_condition(self, trace, record):
        if self._condition_met(trace, record):
            return 'processed', False, 'yes'
        if trace.deadline and trace.deadline <= fields.Datetime.now():
            return 'processed', self.env._('Batas waktu tercapai'), 'no'
        return 'wait', False, 'default'

    def _run_update_subscription(self, trace, record):
        email = record.email_normalized if 'email_normalized' in record._fields else (record.email if 'email' in record._fields else False)
        if not email:
            return 'rejected', self.env._('Record tidak punya email.'), 'default'
        Contact = self.env['mailing.contact'].sudo()
        contact = record if record._name == 'mailing.contact' else Contact.search([('email', '=ilike', email)], limit=1)
        if not contact and self.subscription_action == 'add':
            contact = Contact.create({'name': record.display_name, 'email': email})
        if contact:
            subs = contact.subscription_ids
            for lst in self.list_ids:
                sub = subs.filtered(lambda s: s.list_id == lst)
                if self.subscription_action == 'add':
                    if sub:
                        sub.opt_out = False
                    else:
                        self.env['mailing.subscription'].sudo().create({'contact_id': contact.id, 'list_id': lst.id})
                elif sub:
                    sub.unlink()
        return 'processed', False, 'default'

    def _run_create_activity(self, trace, record):
        if not hasattr(record, 'activity_schedule'):
            return 'rejected', self.env._('Model target tidak mendukung aktivitas.'), 'default'
        user = (record.user_id if 'user_id' in record._fields and record.user_id else self.campaign_id.user_id) or self.env.user
        record.activity_schedule(
            act_type_xmlid=False if self.mail_activity_type_id else 'mail.mail_activity_data_todo',
            activity_type_id=self.mail_activity_type_id.id or False,
            summary=self.activity_summary or self.name,
            date_deadline=fields.Date.context_today(self) + relativedelta(days=self.activity_deadline_days or 0),
            user_id=user.id)
        return 'processed', False, 'default'

    def _convert_value(self, field, text):
        t = field.ttype
        if t == 'boolean':
            return str(text).strip().lower() in ('1', 'true', 'ya', 'yes', 'benar')
        if t == 'integer':
            return int(text or 0)
        if t in ('float', 'monetary'):
            return float(str(text or 0).replace(',', '.'))
        if t == 'many2one':
            return int(text) if text else False
        return text or False

    def _run_update_record(self, trace, record):
        if not self.update_field_id:
            return 'rejected', self.env._('Kolom belum dipilih.'), 'default'
        try:
            value = self._convert_value(self.update_field_id, self.update_value)
        except ValueError:
            return 'rejected', self.env._('Nilai tidak sesuai tipe kolom.'), 'default'
        record.write({self.update_field_id.name: value})
        return 'processed', False, 'default'

    def _run_server_action(self, trace, record):
        if not self.server_action_id:
            return 'rejected', self.env._('Tindakan server belum dipilih.'), 'default'
        self.server_action_id.with_context(active_model=record._name, active_id=record.id, active_ids=record.ids).run()
        return 'processed', False, 'default'

    def _run_coupon(self, trace, record):
        program = self.loyalty_program_id
        if not program:
            return 'rejected', self.env._('Program kupon belum dipilih.'), 'default'
        partner = record if record._name == 'res.partner' else (record.partner_id if 'partner_id' in record._fields else False)
        if not partner or not partner.email:
            return 'rejected', self.env._('Kontak tidak punya email.'), 'default'
        card = self.env['loyalty.card'].sudo().create({'program_id': program.id, 'partner_id': partner.id, 'points': 1})
        subject = (self.subject or self.name).replace('{coupon_code}', card.code)
        body = (self.body_html or self.env._('<p>Kode kupon Anda: <b>{coupon_code}</b></p>')).replace('{coupon_code}', card.code)
        self.env['mail.mail'].sudo().create({
            'subject': subject, 'body_html': body, 'email_to': partner.email, 'email_from': self.email_from or self.env.company.email_formatted,
            'auto_delete': True, 'model': record._name, 'res_id': record.id})
        record.message_post(body=self.env._('Kupon %(c)s dari program "%(p)s" dikirim.', c=card.code, p=program.name),
                            message_type='comment', subtype_xmlid='mail.mt_note')
        return 'processed', card.code, 'default'
