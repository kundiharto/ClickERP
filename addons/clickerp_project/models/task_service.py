from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import plaintext2html

from .task import CLOSED

MAX_SUBTASKS = 30


class TaskService(models.AbstractModel):
    """Satu pintu membuat tugas dari dokumen, dipakai formulir, rekomendasi, dan modul lain."""
    _name = 'clickerp.task.service'
    _description = 'Layanan Tugas Dokumen'

    @api.model
    def followup_project(self):
        return self.env.ref('clickerp_project.project_followup').sudo()

    @api.model
    def end_of_day(self, day):
        """Tenggat berupa tanggal berarti sampai akhir hari itu di zona waktu pengguna."""
        if not day:
            return False
        zone = ZoneInfo(self.env.user.tz or 'Asia/Jakarta')
        return datetime.combine(fields.Date.to_date(day), time(23, 59), tzinfo=zone).astimezone(timezone.utc).replace(tzinfo=None)

    @api.model
    def _linkable(self, model, res_id):
        """Dokumen yang mendukung tugas dan boleh dibaca pengguna ini."""
        if model not in self.env or 'clickerp_task_total' not in self.env[model]._fields:
            raise UserError(self.env._('Dokumen ini belum mendukung tugas.'))
        record = self.env[model].browse(int(res_id)).exists()
        if not record:
            raise UserError(self.env._('Dokumennya sudah dihapus.'))
        record.check_access('read')
        return record

    @api.model
    def create_task(self, record, name, users=None, deadline=False, project=None, note='', priority='0', subtasks=(), code=False, follow=True):
        """Buat tugas untuk `record`. Dengan `code`, hanya ada satu tugas terbuka per dokumen dan kode; yang sudah ada dikembalikan. Dengan `follow`, tugasnya selesai sendiri saat dokumennya tuntas."""
        if not self.env.su and not self.env.user._is_internal():
            raise AccessError(self.env._('Hanya pengguna internal yang dapat membuat tugas.'))
        record = self._linkable(record._name, record.id)
        name = (name or '').strip()
        if not name:
            raise ValidationError(self.env._('Tulis judul tugasnya.'))
        steps = [step.strip() for step in subtasks if step and step.strip()]
        if len(steps) > MAX_SUBTASKS:
            raise ValidationError(self.env._('Paling banyak %s langkah untuk satu tugas.', MAX_SUBTASKS))
        if code:
            existing = self.env['project.task'].sudo().search([('pi_origin_model', '=', record._name), ('pi_origin_id', '=', record.id), ('pi_task_code', '=', code), ('state', 'not in', CLOSED)], limit=1)
            if existing:
                return existing.sudo(self.env.su)
        company = record.sudo().company_id if 'company_id' in record._fields and record._fields['company_id'].type == 'many2one' else self.env.company
        company = company or self.env.company
        users = (users if users is not None else self.env.user).sudo()
        wrong = users.filtered(lambda u: u.share or not u.active or company not in u.company_ids)
        if wrong:
            raise ValidationError(self.env._('Tidak dapat ditugaskan di %(company)s: %(names)s.', company=company.name, names=', '.join(wrong.mapped('name'))))
        shared = self.followup_project()
        project = project or shared
        # Proyek bersama terbuka untuk semua staf lewat pintu ini; proyek lain tetap memakai hak pengguna sendiri.
        Task = self.env['project.task']
        Task = Task.sudo() if project.id == shared.id else Task
        if project.id != shared.id:
            project.with_env(self.env).check_access('read')
            Task.check_access('create')
        common = {'project_id': project.id, 'company_id': company.id, 'user_ids': [(6, 0, users.ids)], 'priority': priority, 'date_deadline': deadline}
        task = Task.create({**common, 'name': name, 'description': plaintext2html(note) if note else False,
                            'pi_origin_model': record._name, 'pi_origin_id': record.id, 'pi_task_code': code, 'close_with_origin': follow and record._task_can_follow()})
        if steps:
            Task.with_context(mail_auto_subscribe_no_notify=True).create([{**common, 'name': step, 'parent_id': task.id, 'sequence': 10 * i} for i, step in enumerate(steps, 1)])
        record._task_note(self.env._('Tugas dibuat: %(name)s (%(people)s)', name=name, people=', '.join(users.mapped('name')) or self.env._('belum ada pelaksana')))
        return task.sudo(self.env.su)

    # ------------------------------------------------------------------ selesai bersama dokumennya
    @api.model
    def _close_finished(self, tasks):
        """Tutup tugas yang dokumennya sudah tuntas atau batal, supaya orang tidak menandai pekerjaan yang sama dua kali."""
        closed = self.env['project.task'].sudo()
        for model, group in tasks.sudo().grouped('pi_origin_model').items():
            if model not in self.env or not hasattr(self.env[model], '_task_ended'):
                continue
            for state, records in self.env[model].browse(set(group.mapped('pi_origin_id')))._task_ended().items():
                for task in group.filtered(lambda t: t.pi_origin_id in records.ids and t.state not in CLOSED):
                    steps = task._get_all_subtasks().filtered(lambda t: t.state not in CLOSED)
                    (steps | task).with_context(closed_by_origin=True).write({'state': state})
                    name = records.browse(task.pi_origin_id).display_name
                    task._message_log(body=self.env._('Selesai sendiri karena %s sudah tuntas.', name) if state == CLOSED[0] else self.env._('Dibatalkan sendiri karena %s batal.', name))
                    closed |= task
        return closed

    @api.model
    def _cron_close_finished(self):
        self._close_finished(self.env['project.task'].sudo().search([('close_with_origin', '=', True), ('state', 'not in', CLOSED)]))
