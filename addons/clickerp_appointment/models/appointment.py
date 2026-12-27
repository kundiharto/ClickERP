import re
import secrets
from datetime import date, datetime, time, timedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import html_escape

WEEKDAYS = [('0', 'Senin'), ('1', 'Selasa'), ('2', 'Rabu'), ('3', 'Kamis'), ('4', 'Jumat'), ('5', 'Sabtu'), ('6', 'Minggu')]
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
MAX_RANGE_DAYS = 45


def _tz_selection(self):
    return [(tz, tz) for tz in sorted(pytz.all_timezones)]


class AppointmentResource(models.Model):
    _name = 'clickerp.appointment.resource'
    _description = 'Resource Janji Temu'

    name = fields.Char('Nama', required=True)
    capacity = fields.Integer('Kapasitas (orang)', default=1, required=True)
    active = fields.Boolean(default=True)
    appointment_type_ids = fields.Many2many('clickerp.appointment.type', 'clickerp_appt_type_resource_rel', 'resource_id', 'type_id', string='Jenis Janji Temu')

    @api.constrains('capacity')
    def _check_capacity(self):
        for rec in self:
            if rec.capacity < 1:
                raise ValidationError(self.env._('Kapasitas minimal 1.'))


class AppointmentSlot(models.Model):
    _name = 'clickerp.appointment.slot'
    _description = 'Jadwal Ketersediaan'
    _order = 'weekday, start_hour'

    type_id = fields.Many2one('clickerp.appointment.type', required=True, ondelete='cascade')
    weekday = fields.Selection(WEEKDAYS, 'Hari', required=True, default='0')
    start_hour = fields.Float('Dari', required=True, default=9.0)
    end_hour = fields.Float('Sampai', required=True, default=17.0)

    @api.constrains('start_hour', 'end_hour')
    def _check_hours(self):
        for rec in self:
            if not (0 <= rec.start_hour < rec.end_hour <= 24):
                raise ValidationError(self.env._('Jam mulai harus sebelum jam selesai (0–24).'))


class AppointmentQuestion(models.Model):
    _name = 'clickerp.appointment.question'
    _description = 'Pertanyaan Janji Temu'
    _order = 'sequence, id'

    type_id = fields.Many2one('clickerp.appointment.type', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    name = fields.Char('Pertanyaan', required=True)
    kind = fields.Selection([('char', 'Teks Singkat'), ('text', 'Teks Panjang'), ('email', 'Email'), ('phone', 'Telepon'), ('select', 'Pilihan')],
                            'Jenis Jawaban', default='char', required=True)
    options = fields.Char('Pilihan (pisahkan koma)')
    required = fields.Boolean('Wajib')


class AppointmentType(models.Model):
    _name = 'clickerp.appointment.type'
    _description = 'Jenis Janji Temu'
    _inherit = ['mail.thread']
    _order = 'sequence, id'

    name = fields.Char('Judul', required=True, tracking=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    published = fields.Boolean('Dipublikasikan', tracking=True)
    access_token = fields.Char(default=lambda s: secrets.token_urlsafe(12), copy=False)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    duration = fields.Float('Durasi (jam)', default=1.0, required=True)
    slot_interval = fields.Float('Buat Slot Tiap (jam)', default=1.0, required=True)
    location = fields.Char('Lokasi', default='Pertemuan Online')
    video_link = fields.Char('Tautan Video')
    book_on = fields.Selection([('user', 'Pengguna'), ('resource', 'Resource')], 'Pesan Pada', default='user', required=True)
    user_ids = fields.Many2many('res.users', 'clickerp_appt_type_user_rel', 'type_id', 'user_id', string='Pengguna', domain=[('share', '=', False)])
    resource_ids = fields.Many2many('clickerp.appointment.resource', 'clickerp_appt_type_resource_rel', 'type_id', 'resource_id', string='Resource')
    assign_method = fields.Selection([('auto', 'Otomatis'), ('visitor', 'Dipilih Pengunjung')], 'Penugasan', default='auto', required=True)
    slot_ids = fields.One2many('clickerp.appointment.slot', 'type_id', 'Ketersediaan')
    employee_schedule = fields.Boolean('Ikuti Jadwal Kerja Karyawan', help='Batasi slot ke irisan jendela ketersediaan dan jam kerja pengguna.')
    min_schedule_hours = fields.Float('Pesan Paling Lambat (jam sebelum mulai)', default=1.0)
    max_schedule_days = fields.Integer('Pesan Hingga (hari ke depan)', default=15)
    min_cancellation_hours = fields.Float('Batas Pembatalan (jam sebelum mulai)', default=1.0)
    tz = fields.Selection(_tz_selection, 'Zona Waktu', default='Asia/Jakarta', required=True)
    auto_confirm = fields.Boolean('Konfirmasi Otomatis', default=True)
    reminder_hours = fields.Float('Pengingat (jam sebelum mulai)', default=24.0, help='0 = tanpa pengingat.')
    question_ids = fields.One2many('clickerp.appointment.question', 'type_id', 'Pertanyaan')
    intro_message = fields.Html('Halaman Pengantar')
    confirmation_message = fields.Html('Halaman Konfirmasi')
    create_lead = fields.Boolean('Buat Peluang CRM', help='Perlu aplikasi CRM.')
    booking_ids = fields.One2many('clickerp.appointment.booking', 'type_id', 'Pemesanan')
    booking_count = fields.Integer(compute='_compute_booking_count')
    share_url = fields.Char(compute='_compute_share_url')

    @api.depends('booking_ids')
    def _compute_booking_count(self):
        data = self.env['clickerp.appointment.booking']._read_group([('type_id', 'in', self.ids)], ['type_id'], ['__count'])
        counts = {t.id: c for t, c in data}
        for rec in self:
            rec.booking_count = counts.get(rec.id, 0)

    def _compute_share_url(self):
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url')
        for rec in self:
            rec.share_url = '%s/appointment/%s' % (base, rec.id) if rec.published and rec.id else False

    @api.constrains('duration', 'slot_interval', 'max_schedule_days')
    def _check_values(self):
        for rec in self:
            if rec.duration <= 0 or rec.slot_interval <= 0 or rec.max_schedule_days < 1:
                raise ValidationError(self.env._('Durasi, interval slot, dan rentang hari harus positif.'))

    def action_open_bookings(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.name, 'res_model': 'clickerp.appointment.booking',
                'view_mode': 'list,calendar,form,pivot', 'domain': [('type_id', '=', self.id)], 'context': {'default_type_id': self.id}}

    def action_toggle_published(self):
        for rec in self:
            rec.published = not rec.published
        return True

    # ------------------------------------------------------------------ ketersediaan
    def _assignees(self):
        self.ensure_one()
        return self.user_ids if self.book_on == 'user' else self.resource_ids

    def _busy_user(self, user, start, stop):
        """User sibuk bila ada pemesanan lain atau event kalender 'sibuk' yang bertabrakan."""
        return bool(self._clashing_bookings('user_id', user, start, stop) or self._clashing_events(user, start, stop))

    def _clashing_bookings(self, field, assignee, start, stop):
        """Pemesanan aktif yang bertabrakan; pemesanan yang sedang diperiksa sendiri (konteks `skip_booking`) tidak dihitung."""
        return self.env['clickerp.appointment.booking'].sudo().search([
            (field, '=', assignee.id), ('state', 'in', ('pending', 'confirmed')), ('start', '<', stop), ('stop', '>', start),
            ('id', '!=', self.env.context.get('skip_booking') or 0)])

    def _clashing_events(self, user, start, stop):
        skip = self.env['clickerp.appointment.booking'].sudo().browse(self.env.context.get('skip_booking') or []).event_id
        return self.env['calendar.event'].sudo().search([
            ('partner_ids', 'in', user.partner_id.ids), ('show_as', '=', 'busy'), ('active', '=', True),
            ('start', '<', stop), ('stop', '>', start), ('id', 'not in', skip.ids)])

    def _in_work_hours(self, user, start, stop):
        emp = self.env['hr.employee'].sudo().search([('user_id', '=', user.id)], limit=1)
        calendar = emp.resource_calendar_id
        if not calendar:
            return True
        # jam kerja dibaca menurut zona waktu karyawannya
        zone = pytz.timezone(emp.tz or self.tz)
        hours = calendar.get_work_hours_count(pytz.utc.localize(start).astimezone(zone), pytz.utc.localize(stop).astimezone(zone), compute_leaves=True)
        return hours >= (stop - start).total_seconds() / 3600 - 0.01

    def _remaining(self, resource, start, stop):
        return resource.capacity - sum(self._clashing_bookings('resource_id', resource, start, stop).mapped('guests'))

    def _is_available(self, assignee, start, stop, guests=1):
        self.ensure_one()
        if self.book_on == 'user':
            if self._busy_user(assignee, start, stop):
                return False
            return not self.employee_schedule or self._in_work_hours(assignee, start, stop)
        return self._remaining(assignee, start, stop) >= guests

    def _nearest_slots(self, assignee, start, guests=1, count=3):
        """Waktu kosong terdekat dengan `start` untuk satu tuan rumah atau resource; pencariannya dilebarkan hanya bila belum cukup."""
        self.ensure_one()
        day, found = pytz.utc.localize(start).astimezone(pytz.timezone(self.tz)).date(), []
        for reach in (1, 4, 14):
            found = self.get_slots(day - timedelta(days=reach), day + timedelta(days=reach), guests, assignees=assignee)
            if len(found) >= count:
                break
        times = sorted((fields.Datetime.to_datetime(s['start']) for s in found), key=lambda t: abs(t - start))[:count]
        return sorted(times)

    def get_slots(self, date_from, date_to, guests=1, assignees=None):
        """Slot tersedia antara dua tanggal (tanggal lokal zona jenis ini). Mengembalikan daftar
        {'start','stop' (UTC string), 'assignee_ids': [...]}; urut waktu. `assignees` membatasi ke tuan rumah tertentu."""
        self.ensure_one()
        date_from, date_to = fields.Date.to_date(date_from), fields.Date.to_date(date_to)
        if date_to < date_from:
            raise UserError(self.env._('Rentang tanggal tidak valid.'))
        if (date_to - date_from).days > MAX_RANGE_DAYS:
            raise UserError(self.env._('Rentang tanggal terlalu panjang (maks %s hari).', MAX_RANGE_DAYS))
        tz = pytz.timezone(self.tz)
        now = fields.Datetime.now()
        earliest, latest = now + timedelta(hours=self.min_schedule_hours), now + timedelta(days=self.max_schedule_days)
        assignees = self._assignees() if assignees is None else assignees
        result = {}
        day = date_from
        while day <= date_to:
            for window in self.slot_ids.filtered(lambda s: s.weekday == str(day.weekday())):
                t = window.start_hour
                while t + self.duration <= window.end_hour + 1e-6:
                    hour, minute = int(t), int(round((t % 1) * 60))
                    local = tz.localize(datetime.combine(day, time(hour, minute)))
                    start = local.astimezone(pytz.utc).replace(tzinfo=None)
                    stop = start + timedelta(hours=self.duration)
                    if earliest <= start <= latest:
                        free = assignees.filtered(lambda a: self._is_available(a, start, stop, guests))
                        if free:
                            item = result.setdefault(start, {'start': fields.Datetime.to_string(start), 'stop': fields.Datetime.to_string(stop), 'assignee_ids': set()})
                            item['assignee_ids'] |= set(free.ids)
                    t += self.slot_interval
            day += timedelta(days=1)
        out = []
        for key in sorted(result):
            item = result[key]
            item['assignee_ids'] = sorted(item['assignee_ids'])
            out.append(item)
        return out

    # ------------------------------------------------------------------ pemesanan
    def _lock_calendars(self):
        """Pemesanan diproses satu per satu, karena satu tuan rumah bisa dipakai beberapa jenis janji temu. Pemesanan lain yang sudah telanjur
        membaca jam kosong gagal serialisasi, diulang otomatis oleh Odoo, lalu melihat pemesanan yang baru masuk."""
        self.env.cr.execute('UPDATE clickerp_appointment_type SET write_date = write_date WHERE active IS TRUE', log_exceptions=False)

    def book(self, start, name, email, phone='', guests=1, answers=None, assignee_id=None, partner=None):
        """Buat pemesanan setelah memvalidasi ulang slot (anti bentrok). `start`: string UTC dari get_slots."""
        self.ensure_one()
        if not self.published and not self.env.su and not self.env.user.has_group('clickerp_appointment.group_appointment_user'):
            raise UserError(self.env._('Jenis janji temu ini tidak dipublikasikan.'))
        name, email = (name or '').strip()[:120], (email or '').strip()[:200]
        if not name or not EMAIL_RE.match(email):
            raise UserError(self.env._('Nama dan email yang valid wajib diisi.'))
        guests = int(guests or 1)
        if guests < 1 or guests > 50:
            raise UserError(self.env._('Jumlah tamu tidak valid.'))
        if self.book_on == 'user' and guests != 1:
            guests = 1
        start_dt = fields.Datetime.to_datetime(start)
        stop_dt = start_dt + timedelta(hours=self.duration)
        self._lock_calendars()
        slots = {s['start']: s for s in self.get_slots(start_dt.date() - timedelta(days=1), start_dt.date() + timedelta(days=1), guests)}
        slot = slots.get(fields.Datetime.to_string(start_dt))
        if not slot:
            raise UserError(self.env._('Slot ini sudah tidak tersedia. Silakan pilih waktu lain.'))
        candidates = slot['assignee_ids']
        if assignee_id:
            if int(assignee_id) not in candidates or self.assign_method != 'visitor':
                raise UserError(self.env._('Pilihan tidak tersedia pada slot ini.'))
            chosen = int(assignee_id)
        else:
            chosen = self._auto_pick(candidates, start_dt)
        clean_answers = self._validate_answers(answers or {})
        vals = {'type_id': self.id, 'name': name, 'email': email, 'phone': (phone or '')[:40], 'start': start_dt, 'stop': stop_dt,
                'guests': guests, 'state': 'confirmed' if self.auto_confirm else 'pending',
                'answer_ids': [(0, 0, {'question_id': q, 'text': a}) for q, a in clean_answers]}
        vals['user_id' if self.book_on == 'user' else 'resource_id'] = chosen
        booking = self.env['clickerp.appointment.booking'].sudo().create(vals)
        booking._after_create()
        return booking

    def _auto_pick(self, candidate_ids, start_dt):
        """Pilih kandidat dengan pemesanan paling sedikit pada hari itu."""
        counts = {}
        day_start = start_dt.replace(hour=0, minute=0, second=0)
        field = 'user_id' if self.book_on == 'user' else 'resource_id'
        for cid in candidate_ids:
            counts[cid] = self.env['clickerp.appointment.booking'].sudo().search_count([
                (field, '=', cid), ('state', 'in', ('pending', 'confirmed')), ('start', '>=', day_start), ('start', '<', day_start + timedelta(days=1))])
        return min(candidate_ids, key=lambda c: (counts[c], c))

    def _validate_answers(self, answers):
        clean = []
        for question in self.question_ids:
            raw = str(answers.get(str(question.id), answers.get(question.id, '')) or '').strip()
            if not raw:
                if question.required:
                    raise UserError(self.env._('Pertanyaan "%s" wajib dijawab.', question.name))
                continue
            if len(raw) > 2000:
                raise UserError(self.env._('Jawaban terlalu panjang.'))
            if question.kind == 'email' and not EMAIL_RE.match(raw):
                raise UserError(self.env._('Jawaban "%s" harus berupa email.', question.name))
            if question.kind == 'select' and raw not in [o.strip() for o in (question.options or '').split(',')]:
                raise UserError(self.env._('Pilihan tidak valid untuk "%s".', question.name))
            clean.append((question.id, raw))
        return clean

    @api.model
    def _cron_reminders(self):
        now = fields.Datetime.now()
        for appt_type in self.search([('reminder_hours', '>', 0)]):
            horizon = now + timedelta(hours=appt_type.reminder_hours)
            for booking in self.env['clickerp.appointment.booking'].search([
                    ('type_id', '=', appt_type.id), ('state', '=', 'confirmed'), ('reminded', '=', False),
                    ('start', '>', now), ('start', '<=', horizon)]):
                booking._send_mail(self.env._('Pengingat janji temu: %s', appt_type.name), self.env._('Janji temu Anda segera dimulai.'))
                booking.reminded = True


class AppointmentAnswer(models.Model):
    _name = 'clickerp.appointment.answer'
    _description = 'Jawaban Pertanyaan Janji Temu'

    booking_id = fields.Many2one('clickerp.appointment.booking', required=True, ondelete='cascade')
    question_id = fields.Many2one('clickerp.appointment.question', required=True, ondelete='cascade')
    text = fields.Text('Jawaban')


class AppointmentBooking(models.Model):
    _name = 'clickerp.appointment.booking'
    _description = 'Pemesanan Janji Temu'
    _inherit = ['mail.thread']
    _order = 'start desc'

    type_id = fields.Many2one('clickerp.appointment.type', required=True, ondelete='restrict', index=True)
    name = fields.Char('Nama Tamu', required=True)
    email = fields.Char('Email', required=True)
    phone = fields.Char('Telepon')
    partner_id = fields.Many2one('res.partner', 'Kontak')
    start = fields.Datetime('Mulai', required=True, tracking=True, index=True)
    stop = fields.Datetime('Selesai', required=True)
    last_start = fields.Datetime(store=False)   # bantu onchange: mulai & durasi yang terakhir dipakai mengisi `stop`
    last_hours = fields.Float(store=False)
    guests = fields.Integer('Jumlah Tamu', default=1)
    user_id = fields.Many2one('res.users', 'Tuan Rumah', index=True, tracking=True)
    resource_id = fields.Many2one('clickerp.appointment.resource', 'Resource', index=True)
    state = fields.Selection([('pending', 'Menunggu Konfirmasi'), ('confirmed', 'Dikonfirmasi'), ('cancelled', 'Dibatalkan'), ('declined', 'Ditolak')],
                             'Status', default='pending', required=True, tracking=True, index=True)
    token = fields.Char(default=lambda s: secrets.token_urlsafe(16), copy=False, index=True)
    answer_ids = fields.One2many('clickerp.appointment.answer', 'booking_id', 'Jawaban')
    event_id = fields.Many2one('calendar.event', 'Event Kalender', copy=False, ondelete='set null')
    lead_res_id = fields.Integer('ID Peluang CRM', copy=False)
    reminded = fields.Boolean(copy=False)
    company_id = fields.Many2one(related='type_id.company_id', store=True)
    assignee_name = fields.Char(compute='_compute_assignee_name')
    clash_text = fields.Text(compute='_compute_clash_text')
    free_text = fields.Text(compute='_compute_clash_text')

    @api.onchange('partner_id')
    def _onchange_partner_contact(self):
        for name in ('name', 'email', 'phone'):
            if not self[name]:
                self[name] = self.partner_id[name]

    @api.onchange('start', 'type_id')
    def _onchange_start_set_stop(self):
        """Selesai = mulai + durasi jenis; bila pengguna sudah mengatur lamanya sendiri, lama itu yang dipertahankan."""
        if not self.start:
            return
        length = timedelta(hours=self.type_id.duration or 1.0)
        before = self.last_start or self._origin.start
        if self.stop and before and self.stop > before and self.stop - before != timedelta(hours=self.last_hours):
            length = self.stop - before
        else:
            self.last_hours = self.type_id.duration or 1.0
        self.stop = self.start + length
        self.last_start = self.start

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            partner = self.env['res.partner'].browse(vals.get('partner_id'))
            for name in ('name', 'email', 'phone'):
                if partner and not vals.get(name):
                    vals[name] = partner[name]
            if vals.get('start') and not vals.get('stop') and vals.get('type_id'):
                vals['stop'] = fields.Datetime.to_datetime(vals['start']) + timedelta(hours=self.env['clickerp.appointment.type'].browse(vals['type_id']).duration)
        return super().create(vals_list)

    @api.depends('user_id', 'resource_id')
    def _compute_assignee_name(self):
        for rec in self:
            rec.assignee_name = rec.user_id.name or rec.resource_id.name or ''

    @api.depends('type_id', 'user_id', 'resource_id', 'start', 'stop', 'guests', 'state')
    def _compute_clash_text(self):
        """Pemeriksaan yang sama dengan halaman tamu. Hanya mengingatkan; pemesanan tetap boleh disimpan."""
        now = fields.Datetime.now()
        for rec in self:
            rec.clash_text = rec.free_text = False
            kind = rec.type_id
            who = rec.user_id if kind.book_on == 'user' else rec.resource_id
            if not (kind and who and rec.start and rec.stop) or rec.stop <= rec.start or rec.start < now or rec.state not in ('pending', 'confirmed'):
                continue
            kind, guests = kind._origin.sudo().with_context(skip_booking=rec._origin.id), max(rec.guests, 1)
            who = who._origin.sudo()
            if kind._is_available(who, rec.start, rec.stop, guests):
                continue
            rec.clash_text = rec._clash_reason(kind, who, guests)
            company = self.env['res.company']
            rec.free_text = '\n'.join(company._clickerp_period_text(start, start + timedelta(hours=kind.duration), kind.tz)
                                      for start in kind._nearest_slots(who, rec.start, guests)) or False

    def _clash_reason(self, kind, who, guests):
        self.ensure_one()
        when = lambda record: self.env['res.company']._clickerp_period_text(record.start, record.stop, kind.tz)
        if kind.book_on != 'user':
            taken = kind._clashing_bookings('resource_id', who, self.start, self.stop)
            return self.env._('%(who)s tidak cukup untuk %(guests)s tamu (kapasitas %(cap)s). Yang sudah memesan: %(names)s.', who=who.name, guests=guests,
                              cap=who.capacity, names='; '.join(f'{b.name} ({b.guests})' for b in taken) or '-')
        bookings = kind._clashing_bookings('user_id', who, self.start, self.stop)
        items = [self.env._('janji %(type)s dengan %(name)s, %(when)s', type=b.type_id.name, name=b.name, when=when(b)) for b in bookings]
        for event in kind._clashing_events(who, self.start, self.stop) - bookings.event_id:
            # Judul acara pribadi orang lain tidak ditampilkan.
            hidden = event.effective_privacy == 'private' and event.user_id != self.env.user
            items.append(self.env._('acara pribadi, %s', when(event)) if hidden else self.env._('acara %(name)s, %(when)s', name=event.name, when=when(event)))
        if items:
            return self.env._('%(who)s sudah punya %(items)s.', who=who.name, items='; '.join(items[:3]))
        return self.env._('%s sedang tidak bertugas pada waktu ini (di luar jam kerja, cuti, atau shift).', who.name)

    # ------------------------------------------------------------------ siklus
    def _after_create(self):
        self.ensure_one()
        self.partner_id = self.env['res.partner']._clickerp_find_or_create(self.email, self.name, phone=self.phone)
        if self.state == 'confirmed':
            self._make_event()
        self._make_lead()
        label = self.env._('Janji temu dikonfirmasi') if self.state == 'confirmed' else self.env._('Permintaan janji temu diterima')
        self._send_mail('%s: %s' % (label, self.type_id.name), label)
        if self.user_id:
            self.message_notify(partner_ids=self.user_id.partner_id.ids, subject=self.env._('Pemesanan baru: %s', self.name),
                                body=self.env._('%(name)s memesan %(type)s pada %(when)s.', name=self.name, type=self.type_id.name, when=self.get_time_text()))

    def _make_event(self):
        self.ensure_one()
        if not self.user_id or self.event_id:
            return
        partners = self.user_id.partner_id | self.partner_id
        self.event_id = self.env['calendar.event'].sudo().with_context(no_mail_to_attendees=True).create({
            'name': '%s — %s' % (self.type_id.name, self.name), 'start': self.start, 'stop': self.stop, 'user_id': self.user_id.id,
            'partner_ids': [(6, 0, partners.ids)], 'location': self.type_id.location, 'videocall_location': self.type_id.video_link or False})

    def _make_lead(self):
        self.ensure_one()
        if not self.type_id.create_lead or 'crm.lead' not in self.env or self.lead_res_id:
            return
        answers = ''.join('<li><b>%s</b>: %s</li>' % (html_escape(a.question_id.name), html_escape(a.text or '')) for a in self.answer_ids)
        lead = self.env['crm.lead'].sudo().create({
            'name': '%s — %s' % (self.type_id.name, self.name), 'partner_id': self.partner_id.id, 'email_from': self.email, 'phone': self.phone,
            'user_id': self.user_id.id or False, 'description': '<ul>%s</ul>' % answers if answers else False})
        lead.message_post(body=self.env._('Dibuat dari janji temu pada %s.', self.get_time_text()))
        self.lead_res_id = lead.id

    def get_time_text(self):
        """Waktu menurut zona jenis janji temu; dipakai halaman konfirmasi dan templat email."""
        self.ensure_one()
        return self.env['res.company']._clickerp_period_text(self.start, self.stop, self.type_id.tz)

    def get_booking_url(self):
        """Tautan halaman pemesanan (bertoken); dipakai templat email."""
        self.ensure_one()
        return '%s/appointment/booking/%s' % (self.env['ir.config_parameter'].sudo().get_str('web.base.url'), self.token)

    def _send_mail(self, subject, intro):
        self.ensure_one()
        self.env.ref('clickerp_appointment.mail_template_booking').clickerp_send(
            self, self.email, subject_text=subject, intro=intro)

    def action_confirm(self):
        for rec in self:
            if rec.state != 'pending':
                raise UserError(self.env._('Hanya pemesanan yang menunggu yang dapat dikonfirmasi.'))
            rec.state = 'confirmed'
            rec._make_event()
            rec._send_mail(self.env._('Janji temu dikonfirmasi: %s', rec.type_id.name), self.env._('Janji temu Anda dikonfirmasi.'))
        return True

    def action_decline(self):
        for rec in self:
            if rec.state != 'pending':
                raise UserError(self.env._('Hanya pemesanan yang menunggu yang dapat ditolak.'))
            rec.state = 'declined'
            rec._send_mail(self.env._('Janji temu ditolak: %s', rec.type_id.name), self.env._('Mohon maaf, permintaan Anda tidak dapat dipenuhi.'))
        return True

    def action_cancel(self):
        for rec in self:
            if rec.state in ('cancelled', 'declined'):
                continue
            rec.state = 'cancelled'
            if rec.event_id:
                rec.event_id.sudo().unlink()
            rec._send_mail(self.env._('Janji temu dibatalkan: %s', rec.type_id.name), self.env._('Janji temu Anda dibatalkan.'))
        return True

    def visitor_cancel(self):
        """Pembatalan oleh tamu lewat tautan; menghormati batas waktu jenis janji temu."""
        self.ensure_one()
        limit = self.start - timedelta(hours=self.type_id.min_cancellation_hours)
        if fields.Datetime.now() > limit:
            raise UserError(self.env._('Batas pembatalan telah lewat.'))
        self.action_cancel()
        return True

    @api.constrains('guests')
    def _check_guests(self):
        for rec in self:
            if rec.guests < 1:
                raise ValidationError(self.env._('Jumlah tamu minimal 1.'))
