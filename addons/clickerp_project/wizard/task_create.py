from odoo import api, fields, models


class TaskCreate(models.TransientModel):
    _name = 'clickerp.task.create'
    _description = 'Buat Tugas dari Dokumen'

    res_model = fields.Char('Model', required=True)
    res_id = fields.Many2oneReference('Dokumen', model_field='res_model', required=True)
    document_name = fields.Char('Untuk Dokumen', compute='_compute_document_name')
    name = fields.Char('Apa yang harus dikerjakan?', required=True)
    user_ids = fields.Many2many('res.users', string='Pelaksana', default=lambda self: self.env.user, domain=[('share', '=', False)], help='Kosongkan bila belum tahu siapa yang mengerjakan.')
    date_deadline = fields.Date('Tenggat')
    priority = fields.Selection([('0', 'Biasa'), ('1', 'Sedang'), ('2', 'Tinggi'), ('3', 'Mendesak')], 'Prioritas', default='0', required=True)
    project_id = fields.Many2one('project.project', 'Proyek', help='Kosong berarti masuk ke proyek bersama Tindak Lanjut.')
    note = fields.Text('Catatan')
    subtasks = fields.Text('Langkah', help='Satu langkah per baris. Setiap baris menjadi subtugas.')
    close_with_origin = fields.Boolean('Selesai sendiri saat dokumennya tuntas', default=True, help='Tidak perlu ditandai lagi. Hilangkan centangnya bila pekerjaan ini tetap berjalan setelah dokumennya tuntas.')
    can_follow = fields.Boolean(compute='_compute_document_name')
    blind_names = fields.Char(compute='_compute_blind_names')

    @api.depends('res_model', 'res_id')
    def _compute_document_name(self):
        for wizard in self:
            linked = wizard.res_model and wizard.res_id
            record = self.env['clickerp.task.service']._linkable(wizard.res_model, wizard.res_id) if linked else None
            wizard.document_name = record.display_name if record else False
            wizard.can_follow = bool(record) and record._task_can_follow()

    @api.depends('user_ids', 'res_model', 'res_id')
    def _compute_blind_names(self):
        """Pelaksana yang tidak dapat membuka dokumennya, supaya pembuat tugas tahu sebelum menyimpan."""
        for wizard in self:
            names = []
            if wizard.res_model in self.env and wizard.res_id:
                for user in wizard.user_ids:
                    user = user._origin
                    if user and not self.env[wizard.res_model].with_user(user).with_context(allowed_company_ids=user.sudo().company_ids.ids).browse(wizard.res_id).has_access('read'):
                        names.append(user.name)
            wizard.blind_names = ', '.join(names)

    def _create_task(self):
        self.ensure_one()
        service = self.env['clickerp.task.service']
        return service.create_task(service._linkable(self.res_model, self.res_id), self.name, users=self.user_ids, deadline=service.end_of_day(self.date_deadline), project=self.project_id or None, note=self.note or '',
                                   priority=self.priority, subtasks=(self.subtasks or '').splitlines(), follow=self.close_with_origin)

    def action_create(self):
        self._create_task()
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'type': 'success', 'message': self.env._('Tugas dibuat untuk %s.', self.document_name), 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def action_create_open(self):
        task = self._create_task()
        return {'type': 'ir.actions.act_window', 'res_model': 'project.task', 'res_id': task.id, 'views': [[False, 'form']]}
