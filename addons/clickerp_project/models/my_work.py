"""Pekerjaan Saya: dokumen, tugas, aktivitas, dan persetujuan yang menunggu pengguna dalam satu daftar. Hanya membaca sumbernya, tidak menyimpan salinan."""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_approvals.models.request import TODO

from .task import CLOSED

LIMIT = 200
BUCKETS = [('late', 'Terlambat'), ('today', 'Hari ini'), ('week', '7 hari ke depan'), ('later', 'Nanti'), ('none', 'Tanpa tenggat')]
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des')


class MyWork(models.AbstractModel):
    _name = 'clickerp.my.work'
    _description = 'Pekerjaan Saya'

    def _check_user(self):
        if not self.env.user._is_internal():
            raise UserError(self.env._('Halaman ini hanya untuk pengguna internal.'))

    def _local_day(self, moment):
        return fields.Datetime.context_timestamp(self, moment).date() if moment else None

    def _place(self, day):
        """Kelompok dan tulisan tenggat."""
        today = fields.Date.context_today(self)
        if not day:
            return 'none', ''
        gap = (day - today).days
        if gap < 0:
            return 'late', 'Kemarin' if gap == -1 else f'Lewat {-gap} hari'
        if gap == 0:
            return 'today', 'Hari ini'
        text = 'Besok' if gap == 1 else f'{day.day} {MONTHS[day.month - 1]}' + ('' if day.year == today.year else f' {day.year}')
        return ('week' if gap <= 7 else 'later'), text

    def _item(self, kind, record_id, title, day, **extra):
        bucket, label = self._place(day)
        return {'key': f'{kind}-{record_id}', 'kind': kind, 'id': record_id, 'title': title, 'bucket': bucket, 'date': fields.Date.to_string(day) if day else '', 'date_label': label,
                'sub': '', 'chip': '', 'priority': 0, 'can_done': False, 'can_snooze': False, 'origin': '', **extra}

    def _tasks(self):
        self.env['clickerp.task.service']._close_finished(self.env['project.task'].sudo().search([('user_ids', 'in', self.env.uid), ('close_with_origin', '=', True), ('state', 'not in', CLOSED)]))
        found = self.env['project.task'].search([('user_ids', 'in', self.env.uid), ('is_closed', '=', False), ('has_template_ancestor', '=', False), ('has_project_template', '=', False)], order='date_deadline, priority desc, id', limit=LIMIT)
        out = []
        for task in found:
            steps = task.sudo().child_ids
            chip = 'Menunggu tugas lain' if task.state == '04_waiting_normal' else ''
            if steps and not chip:
                chip = f'{len(steps.filtered(lambda t: t.state in CLOSED))}/{len(steps)} langkah'
            out.append(self._item('task', task.id, task.name, self._local_day(task.date_deadline), sub=task.sudo().project_id.display_name or 'Tugas pribadi', chip=chip, priority=int(task.priority or 0),
                                  can_done=task.state != '04_waiting_normal', can_snooze=True, origin=task.origin_name if task.origin_open else '', model='project.task', res_id=task.id, about=(task.sudo().pi_origin_model, task.sudo().pi_origin_id)))
        return out

    def _activities(self):
        approval = self.env.ref(TODO, raise_if_not_found=False)
        domain = [('user_id', '=', self.env.uid)]
        if approval:   # permintaan persetujuan sudah tampil sebagai persetujuan
            domain += ['|', ('activity_type_id', '=', False), ('activity_type_id', '!=', approval.id)]
        out = []
        for activity in self.env['mail.activity'].search(domain, order='date_deadline, id', limit=LIMIT):
            linked = activity.res_model and activity.res_model in self.env and activity.res_id
            meeting = 'calendar_event_id' in activity._fields and activity.calendar_event_id
            out.append(self._item('activity', activity.id, activity.summary or activity.activity_type_id.name or 'Aktivitas', activity.date_deadline, sub=activity.activity_type_id.name or '',
                                  can_done=True, can_snooze=not meeting, origin=(activity.res_name or '') if linked else '',
                                  model=activity.res_model if linked else 'mail.activity', res_id=activity.res_id if linked else activity.id))
        return out

    def _approvals(self):
        lines = self.env['clickerp.approval.approver'].sudo().search([('user_id', '=', self.env.uid), ('status', '=', 'pending'), ('request_id.state', '=', 'pending'),
                                                                      ('company_id', 'in', self.env.companies.ids)], order='id', limit=LIMIT)
        return [self._item('approval', line.request_id.id, line.request_id.name, self._decide_by(line), sub=line.request_id.category_id.name, chip=f'Diajukan {line.request_id.request_owner_id.name}',
                           model='clickerp.approval.request', res_id=line.request_id.id) for line in lines]

    def _decide_by(self, line):
        """Persetujuan diputuskan hari ini. Terlambat bila sudah lewat satu hari kerja sejak giliran penyetuju ini."""
        today = fields.Date.context_today(self)
        due = self._local_day(line.asked_at or line.request_id.create_date)
        due += timedelta(days={4: 3, 5: 2}.get(due.weekday(), 1))       # Jumat dan Sabtu ditunggu sampai Senin
        return due if due < today else today

    def _documents(self, taken):
        """Dokumen yang sedang menunggu pengguna ini. Diisi `clickerp_roles`; `taken` berisi dokumen yang sudah diwakili tugas atau aktivitas."""
        return []

    @api.model
    def get_items(self):
        self._check_user()
        order = [code for code, _label in BUCKETS]
        items = self._tasks() + self._activities()
        taken = {item.pop('about', None) or (item['model'], item['res_id']) for item in items}
        items += self._approvals() + self._documents(taken)
        # Nomor tugas berupa angka, nomor dokumen berupa teks: jenisnya dibandingkan lebih dulu supaya keduanya tidak pernah diadu.
        items.sort(key=lambda i: (order.index(i['bucket']), i['date'] or '9999', i['kind'] != 'approval', -i['priority'], i['kind'], i['id']))
        return {'buckets': [{'code': code, 'label': label} for code, label in BUCKETS], 'items': items, 'limited': any(sum(i['kind'] == kind for i in items) >= LIMIT for kind in ('document', 'task', 'activity', 'approval'))}

    # ------------------------------------------------------------------ aksi cepat
    def _own(self, kind, res_id):
        self._check_user()
        model = {'task': 'project.task', 'activity': 'mail.activity'}.get(kind)
        if not model:
            raise UserError(self.env._('Pekerjaan ini harus dibuka dari dokumennya.'))
        record = self.env[model].browse(int(res_id)).exists()
        if not record or self.env.user not in (record.user_ids if kind == 'task' else record.user_id):
            raise UserError(self.env._('Pekerjaan ini sudah selesai atau bukan milik Anda lagi. Muat ulang daftarnya.'))
        return record

    @api.model
    def mark_done(self, kind, res_id):
        record = self._own(kind, res_id)
        if kind == 'activity':
            record.action_feedback()
            return {'undo': False}
        if record.state == '04_waiting_normal':
            raise UserError(self.env._('Tugas ini masih menunggu tugas lain. Selesaikan yang ditunggu lebih dahulu.'))
        before = record.state
        record.state = '1_done'
        # Tugas berulang sudah membuat tugas berikutnya, jadi tidak bisa diurungkan begitu saja.
        return {'undo': before if not record.sudo().recurrence_id else False}

    @api.model
    def reopen(self, res_id, state):
        task = self._own('task', res_id)
        if state not in dict(task._fields['state'].selection) or state in CLOSED:
            state = '01_in_progress'
        task.state = state
        return True

    @api.model
    def snooze(self, kind, res_id, days):
        """Tunda dihitung dari hari ini, atau dari tenggatnya bila masih di depan."""
        record, days = self._own(kind, res_id), int(days)
        if not 1 <= days <= 30:
            raise UserError(self.env._('Tunda antara 1 dan 30 hari.'))
        today = fields.Date.context_today(self)
        if kind == 'activity':
            record.date_deadline = max(today, record.date_deadline) + timedelta(days=days)
            return True
        zone = ZoneInfo(self.env.user.tz or 'Asia/Jakarta')
        local = record.date_deadline.replace(tzinfo=timezone.utc).astimezone(zone) if record.date_deadline else None
        day = max(today, local.date() if local else today) + timedelta(days=days)
        moment = datetime.combine(day, local.time().replace(tzinfo=None) if local else time(17), tzinfo=zone)
        record.date_deadline = moment.astimezone(timezone.utc).replace(tzinfo=None)
        return True

    @api.model
    def add_private(self, name):
        self._check_user()
        name = (name or '').strip()
        if not name:
            raise UserError(self.env._('Tulis judul tugasnya.'))
        return self.env['project.task'].create({'name': name, 'user_ids': [(6, 0, [self.env.uid])]}).id
