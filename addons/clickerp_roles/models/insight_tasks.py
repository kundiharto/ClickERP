"""Tugas proyek di Rekomendasi: data, proses, dan tindakan "Buat tugas"."""
from odoo.addons.clickerp_insights.lib.registry import Relation, Stage, action, add_fact, add_process, add_relations, add_subject
from odoo.addons.clickerp_insights.models.action import Handler, form

from .insight_catalog import each
from .work_hooks import person

OPEN = ('01_in_progress', '02_changes_requested', '03_approved', '04_waiting_normal')
BLOCKED = '04_waiting_normal'


def users(record, *people):
    found = person(*people)
    return record.env['res.users'].browse(found or [])


def blockers(task):
    return task.depend_on_ids.filtered(lambda t: t.state in OPEN)


# Tugas lapangan sudah punya aturan jadwalnya sendiri, dan tugas pribadi bukan urusan orang lain.
add_subject('project.task', label='Tugas', domain='work', base=[('state', 'in', OPEN), ('project_id', '!=', False), ('project_id.is_template', '=', False), ('is_template', '=', False), ('is_fsm', '=', False)], people={
    'owner': lambda r: r.user_ids.filtered(lambda u: not u.share), 'requester': lambda r: users(r, r.project_id.user_id, r.create_uid), 'counterpart': lambda r: blockers(r).user_ids.filtered(lambda u: not u.share)})
add_fact('project.task', 'due', 'Tenggat', 'date', path='date_deadline')
# Dihitung, bukan lewat jalur isian: pelaksana di proyek tertutup boleh tahu nama proyek dan jumlah hambatannya, tetapi tidak isinya.
add_fact('project.task', 'project', 'Proyek', 'text', compute=each(lambda r: r.sudo().project_id.name or None))
add_fact('project.task', 'document', 'Jenis dokumen terkait', 'text', path='origin_kind')
add_fact('project.task', 'has_owner', 'Sudah ada pelaksana', 'boolean', compute=each(lambda r: bool(r.user_ids)))
add_fact('project.task', 'urgent', 'Prioritas tinggi', 'boolean', compute=each(lambda r: (r.priority or '0') != '0'))
add_fact('project.task', 'blockers', 'Tugas yang ditunggu', 'number', compute=each(lambda r: len(blockers(r.sudo()))))
add_fact('project.task', 'open_steps', 'Langkah belum selesai', 'number', compute=each(lambda r: len(r.sudo().child_ids.filtered(lambda t: t.state in OPEN))))

ANY = (*OPEN, '1_done', '1_canceled')
add_process('task', name='Tugas', model='project.task', domain='work', order=120, stage='state', stages={
    '01_in_progress': Stage('Dikerjakan', ANY, 14, 'Selesaikan tugasnya, atau perbarui tenggatnya', 'Pelaksana'),
    '02_changes_requested': Stage('Perlu Perubahan', ANY, 5, 'Perbaiki sesuai catatan', 'Pelaksana'),
    '03_approved': Stage('Disetujui', ANY, 5, 'Tandai selesai bila pekerjaannya sudah tuntas', 'Pelaksana'),
    BLOCKED: Stage('Menunggu Tugas Lain', ANY, 5, 'Selesaikan tugas yang ditunggu', 'Pelaksana tugas pendahulu'),
    '1_done': Stage('Selesai', OPEN, end=True), '1_canceled': Stage('Dibatalkan', OPEN, end=True, fail=True)})
add_relations('project.task', Relation('Menunggu tugas', path='depend_on_ids', blocks=True), Relation('Tugas induk', path='parent_id'))


@action('task', inputs=[{'name': 'summary', 'type': 'char', 'label': 'Yang harus dikerjakan', 'required': True}, {'name': 'date', 'type': 'date', 'label': 'Tenggat'}, {'name': 'user_id', 'type': 'user', 'label': 'Untuk'}])
class CreateTask(Handler):
    """Tugas yang tertaut ke dokumennya, untuk pekerjaan yang lebih besar dari sebuah pengingat."""
    @staticmethod
    def check(env, record, values):
        return False if 'clickerp_task_total' in record._fields else env._('Dokumen ini belum mendukung tugas.')

    @staticmethod
    def run(env, record, values):
        user = env['res.users'].browse(values.get('user_id') or env.uid)
        service = env['clickerp.task.service']
        task = service.create_task(record, values['summary'], users=user, deadline=service.end_of_day(values.get('date')))
        result = {'text': env._('Tugas dibuat untuk %s', user.name)}
        return {**result, 'open': form(task)} if task.has_access('read') else result
