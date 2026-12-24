"""Tugas proyek sebagai pekerjaan terukur: beban, ketepatan waktu, dan jeda tunggunya dihitung `clickerp_performance`."""
from odoo import api, models

from .work_hooks import MIXIN, person, root_of

WAITING = '04_waiting_normal'
CHANGES = '02_changes_requested'
OWN_CODES = ('insight.',)       # tugas yang dibuat orang dari rekomendasi, bukan pasangan otomatis sebuah dokumen


class ProjectTask(models.Model):
    _name = 'project.task'
    _inherit = ['project.task', MIXIN]

    _work_fields = ('state', 'stage_id', 'user_ids', 'date_deadline', 'project_id', 'parent_id', 'child_ids', 'depend_on_ids', 'dependent_ids', 'active', 'is_template', 'pi_task_code')
    _work_rework = frozenset({('01_in_progress', CHANGES), ('03_approved', CHANGES)})

    def _work_codes(self):
        return ('task',)

    def _work_counted(self):
        """Satu pekerjaan dihitung sekali: tugas pribadi, templat, induk yang dipecah, dan tugas otomatis dari dokumen terukur tidak ikut."""
        self.ensure_one()
        if not self.project_id or self.has_template_ancestor or self.project_id.is_template or self.child_ids:
            return False
        automatic = self.pi_task_code and not self.pi_task_code.startswith(OWN_CODES)
        return not (automatic and hasattr(self.env.get(self.pi_origin_model or ''), '_work_state'))

    def _work_state(self):
        if not self._work_counted():
            phase = None
        elif self.state == '1_done':
            phase = 'done'
        elif self.state == '1_canceled' or not self.active:
            phase = 'cancelled'
        elif self.state == WAITING:
            phase = 'handoff'
        else:
            phase = 'external' if self.stage_id and self.stage_id == self.env.ref('clickerp_project.stage_waiting', raise_if_not_found=False) else 'active'
        # Pelaksana bersama dihitung ke satu orang supaya bebannya tidak berlipat; yang lain tercatat sebagai kontributor bila ikut mengerjakan.
        return {'process': 'task', 'stage': self.state, 'phase': phase, 'owner': person(*self.user_ids.sorted('id')), 'deadline': self.date_deadline, 'validation': 'na', 'name': self.name}

    def _work_correlation(self):
        return root_of(self._origin_record()) or super()._work_correlation()

    # Status tugas penerus dan induk berubah tanpa ditulis langsung, jadi keadaannya dibandingkan di sini.
    def _work_neighbours(self):
        tasks = self.sudo()
        return tasks.dependent_ids | tasks.parent_id

    @api.model_create_multi
    def create(self, vals_list):
        if not self._work_enabled():
            return super().create(vals_list)
        parents = self.sudo().browse({vals['parent_id'] for vals in vals_list if vals.get('parent_id')}).exists()
        before = parents._work_read()
        tasks = super().create(vals_list)
        parents._work_emit(before)
        return tasks

    def write(self, vals):
        if not set(self._work_fields) & set(vals) or not self._work_enabled():
            return super().write(vals)
        others = (self._work_neighbours() | self.sudo().browse(vals.get('parent_id') or []).exists()) - self
        before = others._work_read()
        result = super().write(vals)
        others.exists()._work_emit(before)
        return result

    def unlink(self):
        others = self._work_neighbours() - self if self._work_enabled() else self.browse()
        before = others._work_read()
        result = super().unlink()
        others.exists()._work_emit(before)
        return result
