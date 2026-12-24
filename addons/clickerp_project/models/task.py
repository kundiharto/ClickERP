"""Tugas yang mengenal dokumen asalnya.

Kolom `pi_origin_model`/`pi_origin_id` milik `clickerp_pi_core` dipakai ulang supaya tugas lama langsung ikut tertaut tanpa migrasi."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

CLOSED = ('1_done', '1_canceled')
# Yang boleh diubah pelaksana tanpa hak aplikasi Proyek. Memindahkan proyek, induk, atau dokumen asal tetap urusan pengelola proyek.
ASSIGNEE_FIELDS = {'state', 'stage_id', 'personal_stage_type_id', 'name', 'description', 'priority', 'planned_start', 'date_deadline', 'close_with_origin', 'user_ids', 'tag_ids', 'sequence', 'task_properties'}


class ProjectTask(models.Model):
    _inherit = 'project.task'

    origin_kind = fields.Char('Jenis Dokumen', compute='_compute_origin_kind', store=True, index='btree_not_null', help='Jenis dokumen asal tugas ini, misalnya Pesanan Penjualan.')
    origin_name = fields.Char('Dokumen Terkait', compute='_compute_origin_name', help='Dokumen yang menjadi alasan tugas ini dibuat.')
    origin_open = fields.Boolean(compute='_compute_origin_name')
    close_with_origin = fields.Boolean('Selesai Bersama Dokumennya', copy=False, help='Tugas ini ditandai selesai sendiri saat dokumennya tuntas, atau dibatalkan bila dokumennya batal.')

    @api.depends('pi_origin_model')
    def _compute_origin_kind(self):
        Model = self.env['ir.model'].sudo()
        if self.env['res.lang']._get_data(code='id_ID'):
            Model = Model.with_context(lang='id_ID')
        names = {name: Model._get(name).name if name in self.env else name for name in set(self.mapped('pi_origin_model')) if name}
        for task in self:
            task.origin_kind = names.get(task.pi_origin_model, False)

    def _origin_record(self):
        """Dokumen asal dengan hak pengguna yang sedang melihat; kosong bila tidak ada atau sudah dihapus."""
        self.ensure_one()
        task = self.sudo()
        if not task.pi_origin_model or task.pi_origin_model not in self.env or not task.pi_origin_id:
            return None
        return self.env[task.pi_origin_model].browse(task.pi_origin_id).exists() or None

    @api.depends('pi_origin_model', 'pi_origin_id')
    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_origin_name(self):
        for task in self:
            task.origin_name, task.origin_open = False, False
            if not task.sudo().pi_origin_model:
                continue
            record = task._origin_record()
            if record is None:
                task.origin_name = self.env._('Dokumen sudah dihapus')
            elif record.has_access('read'):
                task.origin_name, task.origin_open = record.display_name, True
            else:
                task.origin_name = self.env._('Dokumen di luar hak akses Anda')

    def action_open_origin(self):
        self.ensure_one()
        record = self._origin_record()
        if record is None:
            raise UserError(self.env._('Tugas ini tidak punya dokumen terkait, atau dokumennya sudah dihapus.'))
        record.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id, 'views': [[False, 'form']], 'name': record.display_name}

    def action_new_from_list(self):
        """Tombol "Tambah Tugas" pada daftar tugas milik satu dokumen. Bukan `@api.model`: daftar selalu mengirim id baris yang dipilih."""
        model, res_id = self.env.context.get('task_origin_model'), self.env.context.get('task_origin_id')
        if not model or not res_id:
            raise UserError(self.env._('Buka daftar ini dari dokumennya untuk menambah tugas.'))
        return self.env['clickerp.task.service']._linkable(model, res_id).action_new_task()

    # ------------------------------------------------------------------ hak pelaksana
    def _assignee_only(self):
        """Pengguna ini mengubah tugas karena ditugaskan, bukan karena punya hak aplikasi Proyek."""
        return not self.env.su and self.env.user._is_internal() and not self.env.user.has_group('project.group_project_user')

    def write(self, vals):
        if self._assignee_only() and any(task.project_id for task in self.sudo()):
            extra = sorted(name for name in vals if name in self._fields and name not in ASSIGNEE_FIELDS)
            if extra:
                raise AccessError(self.env._('Sebagai pelaksana, Anda tidak dapat mengubah: %s. Mintalah pengelola proyek.', ', '.join(self._fields[name].string for name in extra)))
        before = {task.id: task.state for task in self.sudo()} if 'state' in vals and not self.env.context.get('closed_by_origin') else {}
        result = super().write(vals)
        if before:
            for task in self.sudo():
                if task.state in CLOSED and before.get(task.id) not in CLOSED:
                    task._tell_origin()
        return result

    def _tell_origin(self):
        """Beri tahu dokumen asal bahwa tugasnya selesai atau dibatalkan."""
        record = self._origin_record()
        if record is not None and hasattr(record, '_clickerp_on_task_closed'):
            record._clickerp_on_task_closed(self)
