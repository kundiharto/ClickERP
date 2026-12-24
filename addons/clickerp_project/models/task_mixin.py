from lxml import etree

from odoo import api, fields, models
from odoo.addons.clickerp_approvals.models.gate import button_box

from .task import CLOSED


class TaskMixin(models.AbstractModel):
    """Dokumen yang dapat punya tugas.

    Pemakaian: `_inherit = ['sale.order', 'clickerp.task.mixin']`. Tombol di formulir disisipkan otomatis, tanpa XML.
    - `_task_origins()`: dokumen lain yang tugasnya ikut ditampilkan di sini (misalnya baris inquiry).
    - `_task_end()`: kapan dokumennya tuntas atau batal, supaya tugasnya ikut selesai.
    - `_task_defaults()`: isian awal formulir tugas, misalnya `{'name': 'Hubungi pelanggan'}`.
    - `_clickerp_on_task_closed(task)`: dipanggil saat tugasnya selesai atau dibatalkan."""
    _name = 'clickerp.task.mixin'
    _description = 'Mixin Tugas Dokumen'

    clickerp_task_open = fields.Integer('Tugas Terbuka', compute='_compute_clickerp_tasks')
    clickerp_task_total = fields.Integer('Jumlah Tugas', compute='_compute_clickerp_tasks')

    def _task_origins(self):
        self.ensure_one()
        return [(self._name, self.ids)]

    def _task_defaults(self):
        return {}

    def _task_end(self):
        """(syarat tuntas, syarat batal) dokumen ini, atau None bila tidak punya akhir. Tugasnya ikut selesai saat salah satunya terpenuhi."""
        return None

    def _task_ended(self):
        """{status tugas: dokumen yang sudah berakhir} dari kumpulan ini."""
        ends = self._task_end()
        if not ends or not self:
            return {}
        Model = self.sudo().with_context(active_test=False)
        return {state: Model.search([('id', 'in', self.ids), *domain]) for state, domain in zip(CLOSED, ends)}

    def _task_can_follow(self):
        self.ensure_one()
        return bool(self._task_end()) and not any(self._task_ended().values())

    def _task_domain(self):
        self.ensure_one()
        return fields.Domain.OR([[('pi_origin_model', '=', model), ('pi_origin_id', 'in', list(ids))] for model, ids in self._task_origins() if ids])

    def _compute_clickerp_tasks(self):
        """Hanya menghitung tugas yang boleh dilihat pengguna ini."""
        owners, wanted = {}, {}
        for record in self:
            for model, ids in record._task_origins() if record.id else ():
                for res_id in ids:
                    owners.setdefault((model, res_id), []).append(record.id)
                    wanted.setdefault(model, set()).add(res_id)
        total, opened = dict.fromkeys(self.ids, 0), dict.fromkeys(self.ids, 0)
        for model, ids in wanted.items():
            groups = self.env['project.task']._read_group([('pi_origin_model', '=', model), ('pi_origin_id', 'in', list(ids))], ['pi_origin_id', 'state'], ['__count'])
            for res_id, state, count in groups:
                for owner in owners.get((model, res_id), ()):
                    total[owner] += count
                    opened[owner] += count if state not in CLOSED else 0
        for record in self:
            record.clickerp_task_total, record.clickerp_task_open = total.get(record.id, 0), opened.get(record.id, 0)

    def action_view_tasks(self):
        self.ensure_one()
        self.env['clickerp.task.service']._close_finished(self.env['project.task'].sudo().search([*self._task_domain(), ('close_with_origin', '=', True), ('state', 'not in', CLOSED)]))
        listing = self.env.ref('clickerp_project.view_document_task_list').id
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tugas: %s', self.display_name), 'res_model': 'project.task', 'domain': list(self._task_domain()),
                'views': [[listing, 'list'], [False, 'kanban'], [False, 'form'], [False, 'calendar'], [False, 'activity']],
                'context': {'create': False, 'task_origin_model': self._name, 'task_origin_id': self.id}}

    def action_new_task(self):
        self.ensure_one()
        self.check_access('read')
        defaults = {f'default_{key}': value for key, value in self._task_defaults().items()}
        return {'type': 'ir.actions.act_window', 'name': self.env._('Buat Tugas'), 'res_model': 'clickerp.task.create', 'views': [[False, 'form']], 'target': 'new',
                'context': {**defaults, 'default_res_model': self._name, 'default_res_id': self.id}}

    def _clickerp_on_task_closed(self, task):
        text = self.env._('Tugas dibatalkan: %s', task.name) if task.state == '1_canceled' else self.env._('Tugas selesai: %s', task.name)
        self._task_note(text)

    def _task_note(self, text):
        for record in self.sudo():
            if hasattr(record, '_message_log'):
                record._message_log(body=text, author_id=self.env.user.partner_id.id)

    # ------------------------------------------------------------------ tombol formulir
    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        box = button_box(arch) if view_type == 'form' and not arch.xpath("//button[@name='action_view_tasks']") else None
        if box is not None:
            box.append(etree.fromstring("""
                <button name="action_view_tasks" type="object" class="oe_stat_button" icon="check" groups="base.group_user" invisible="not id or not clickerp_task_total">
                    <div class="o_field_widget o_stat_info">
                        <span class="o_stat_value"><field name="clickerp_task_open" nolabel="1"/> / <field name="clickerp_task_total" nolabel="1"/></span>
                        <span class="o_stat_text">Tugas terbuka</span>
                    </div>
                </button>"""))
            box.append(etree.fromstring("""
                <button name="action_new_task" type="object" class="oe_stat_button" icon="add" groups="base.group_user" invisible="not id or clickerp_task_total">
                    <div class="o_stat_info"><span class="o_stat_text">Buat tugas</span></div>
                </button>"""))
        return arch, view
