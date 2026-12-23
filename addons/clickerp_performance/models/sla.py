"""Siklus hidup SLA: pekerjaan, rentang waktu, dan buku catatan yang hanya bertambah."""
import json
import uuid
from datetime import datetime, timedelta

from odoo import api, fields, models
from odoo.addons.clickerp_pi_core.models.events import on_event
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal
from odoo.exceptions import AccessError, UserError

from ..lib import intervals

WAITS = ('external', 'approval', 'handoff', 'system')
PHASES = [('active', 'Dikerjakan'), ('external', 'Menunggu Pihak Luar'), ('approval', 'Menunggu Persetujuan'), ('handoff', 'Menunggu Bagian Lain'),
          ('system', 'Menunggu Sistem'), ('done', 'Selesai'), ('cancelled', 'Dibatalkan')]
OPEN = ('active', *WAITS)
CLOSED = ('done', 'cancelled')
CAUSES = [('execution', 'Pengerjaan'), ('overload', 'Beban Berlebih'), ('external', 'Pihak Luar'), ('approval', 'Persetujuan'), ('handoff', 'Serah Terima Antarbagian'),
          ('rework', 'Pengerjaan Ulang'), ('system', 'Data atau Sistem')]
EVENTS = [('start', 'Mulai'), ('first_response', 'Respons Pertama'), ('pause', 'Mulai Menunggu'), ('resume', 'Lanjut Dikerjakan'), ('approval_handoff', 'Diserahkan ke Persetujuan'),
          ('reassign', 'Dialihkan'), ('delegate', 'Didelegasikan'), ('assist', 'Pembantu Ditambahkan'), ('rework', 'Dikerjakan Ulang'), ('reject', 'Ditolak'),
          ('complete', 'Selesai'), ('cancel', 'Dibatalkan'), ('reopen', 'Dibuka Lagi'), ('target', 'Tenggat Dokumen Berubah'), ('evidence', 'Bukti'),
          ('warning', 'Peringatan'), ('escalate', 'Eskalasi'), ('breach', 'Melewati Target'), ('stalled', 'Jeda Macet'), ('adjust', 'Koreksi Resmi')]


class SlaInstance(models.Model):
    _name = 'clickerp.sla.instance'
    _description = 'Pekerjaan Terukur'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'started_at desc, id desc'
    _rec_name = 'res_name'
    _mail_post_access = 'read'  # menandai pengingat selesai atau berdiskusi tidak mengubah hasil pengukuran

    process_id = fields.Many2one('clickerp.work.process', 'Proses', required=True, readonly=True, index=True, ondelete='restrict')
    process_code = fields.Char(related='process_id.code', store=True, index=True)
    policy_version_id = fields.Many2one('clickerp.sla.policy.version', 'Kebijakan', required=True, readonly=True, ondelete='restrict')
    calendar_id = fields.Many2one('resource.calendar', 'Kalender', readonly=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True)
    department_id = fields.Many2one('hr.department', 'Departemen', readonly=True, index='btree_not_null')
    res_model = fields.Char('Model', required=True, readonly=True)
    res_id = fields.Many2oneReference('ID Dokumen', model_field='res_model', required=True, readonly=True)
    res_name = fields.Char('Dokumen', readonly=True)
    correlation_id = fields.Char('ID Korelasi', readonly=True, index=True, help='Sama untuk semua dokumen dalam satu rangkaian, misalnya inquiry dan penawarannya.')
    parent_id = fields.Many2one('clickerp.sla.instance', 'Pekerjaan Induk', readonly=True, index='btree_not_null', ondelete='set null')
    child_ids = fields.One2many('clickerp.sla.instance', 'parent_id', 'Persetujuan Terkait', readonly=True)
    cycle = fields.Integer('Siklus', default=1, required=True, readonly=True)
    stage = fields.Char('Tahap Dokumen', readonly=True)

    phase = fields.Selection(PHASES, 'Keadaan', default='active', required=True, readonly=True, index=True)
    is_open = fields.Boolean('Masih Berjalan', compute='_compute_is_open', store=True, index=True)
    owner_id = fields.Many2one('res.users', 'Penanggung Jawab', readonly=True, index='btree_not_null')
    credited_user_id = fields.Many2one('res.users', 'Pelaksana', readonly=True, index='btree_not_null', help='Yang mengerjakan dan menerima kredit. Berbeda dari penanggung jawab bila didelegasikan.')
    approver_id = fields.Many2one('res.users', 'Penyetuju', readonly=True)
    contributor_ids = fields.Many2many('res.users', 'clickerp_sla_instance_contributor_rel', 'instance_id', 'user_id', 'Kontributor', readonly=True)
    assistant_ids = fields.Many2many('res.users', 'clickerp_sla_instance_assistant_rel', 'instance_id', 'user_id', 'Pembantu', readonly=True)
    delegated = fields.Boolean('Didelegasikan', readonly=True)

    started_at = fields.Datetime('Mulai', required=True, readonly=True, index=True)
    first_response_at = fields.Datetime('Respons Pertama', readonly=True)
    due_at = fields.Datetime('Batas Waktu', readonly=True, index=True, help='Perkiraan bila dikerjakan terus. Kosong saat menunggu.')
    done_at = fields.Datetime('Selesai', readonly=True, index=True)
    breached_at = fields.Datetime('Melewati Target Pada', readonly=True)
    warned_at = fields.Datetime('Diperingatkan', readonly=True)
    escalated_at = fields.Datetime('Dieskalasi', readonly=True)
    stalled_at = fields.Datetime('Jeda Macet Sejak', readonly=True)
    calculated_at = fields.Datetime('Dihitung', readonly=True)

    complexity_id = fields.Many2one('clickerp.work.complexity', 'Kerumitan', readonly=True, ondelete='restrict')
    weight = fields.Float('Bobot', default=1.0, readonly=True)
    effort_seconds = fields.Integer('Usaha Berbobot (detik)', readonly=True)
    target_seconds = fields.Integer('Target Selesai (detik)', readonly=True)
    response_target_seconds = fields.Integer('Target Respons (detik)', readonly=True)
    elapsed_seconds = fields.Integer('Jam Kerja Berjalan (detik)', readonly=True)
    active_seconds = fields.Integer('Waktu Aktif (detik)', readonly=True, help='Jam kerja berjalan dikurangi gabungan semua waktu tunggu. Angka mentah; koreksi disimpan terpisah.')
    external_seconds = fields.Integer('Menunggu Luar (detik)', readonly=True)
    approval_seconds = fields.Integer('Menunggu Persetujuan (detik)', readonly=True)
    handoff_seconds = fields.Integer('Menunggu Bagian Lain (detik)', readonly=True)
    system_seconds = fields.Integer('Menunggu Sistem (detik)', readonly=True)
    waiting_seconds = fields.Integer('Total Menunggu (detik)', readonly=True, help='Waktu tunggu yang tumpang tindih dihitung sekali.')
    response_seconds = fields.Integer('Waktu Respons (detik)', readonly=True)
    progress_percent = fields.Integer('Terpakai (%)', readonly=True)

    breached = fields.Boolean('Melewati Target', readonly=True, index=True)
    response_breached = fields.Boolean('Respons Terlambat', readonly=True)
    process_late = fields.Boolean('Proses Terlambat', readonly=True, help='Total waktu termasuk menunggu melewati target, walau pelaksananya tepat waktu.')
    delay_cause = fields.Selection(CAUSES, 'Penyebab Terlambat', readonly=True, index=True)
    reopen_count = fields.Integer('Dibuka Lagi', readonly=True)
    rework_count = fields.Integer('Dikerjakan Ulang', readonly=True)
    rejection_count = fields.Integer('Ditolak', readonly=True)
    validation = fields.Selection([('valid', 'Tervalidasi'), ('unverified', 'Belum Tervalidasi'), ('na', 'Tidak Berlaku')], 'Bukti Penyelesaian', default='na', readonly=True)

    eligible = fields.Boolean('Dinilai', default=True, readonly=True, index=True)
    adjusted_seconds = fields.Integer('Koreksi Waktu (detik)', readonly=True, help='Waktu yang dikeluarkan lewat koreksi yang disetujui.')
    adjustment_ids = fields.One2many('clickerp.work.adjustment', 'instance_id', 'Koreksi', readonly=True)
    interval_ids = fields.One2many('clickerp.sla.interval', 'instance_id', 'Rentang Waktu', readonly=True)
    event_ids = fields.One2many('clickerp.sla.event', 'instance_id', 'Riwayat', readonly=True)
    can_manage = fields.Boolean(compute='_compute_can_manage')

    _document = models.Constraint('unique(res_model, res_id, process_id, cycle)', 'Dokumen ini sudah diukur pada siklus yang sama.')
    _durations = models.Constraint('CHECK(active_seconds >= 0 AND waiting_seconds >= 0 AND adjusted_seconds >= 0)', 'Durasi tidak boleh negatif.')
    _open_due = models.Index('(company_id, due_at) WHERE is_open')

    @api.depends('phase')
    def _compute_is_open(self):
        for rec in self:
            rec.is_open = rec.phase in OPEN

    @api.depends_context('uid')
    def _compute_can_manage(self):
        team = set(self.env.user.work_team_user_ids.ids)
        wide = self.env.user.has_group('clickerp_performance.group_kpi_capacity')
        for rec in self:
            rec.can_manage = rec.is_open and (wide or rec.sudo().owner_id.id in team or rec.sudo().credited_user_id.id in team or not rec.sudo().owner_id and rec.department_id.manager_id.user_id == self.env.user)

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Pekerjaan terukur dibuat otomatis dari dokumennya.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env) and any(not name.startswith(('activity_', 'message_')) for name in vals):
            raise AccessError(self.env._('Hasil pengukuran tidak dapat diubah langsung. Ajukan koreksi dengan alasan.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Pekerjaan terukur tidak dapat dihapus.'))

    # ------------------------------------------------------------------ nilai resmi
    def _effective_active(self):
        self.ensure_one()
        return max(self.active_seconds - self.adjusted_seconds, 0)

    def _met(self):
        """Tepat waktu menurut waktu aktif setelah koreksi. None bila masih berjalan dan belum lewat target."""
        self.ensure_one()
        late = self._effective_active() > self.target_seconds
        return False if late else True if self.phase == 'done' else None

    # ------------------------------------------------------------------ tombol
    def action_open_document(self):
        self.ensure_one()
        record = self.env[self.res_model].browse(self.res_id).exists() if self.res_model in self.env else None
        if not record:
            raise UserError(self.env._('Dokumennya sudah tidak ada.'))
        if self.res_model == 'clickerp.approval.approver':
            record = record.request_id
        elif self.res_model == 'mail.activity' and record.res_model in self.env and record.res_id:
            record = self.env[record.res_model].browse(record.res_id)
        record.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id, 'view_mode': 'form'}

    def action_timeline(self):
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'clickerp_performance', 'name': self.res_name, 'params': {'page': 'sla', 'instance_id': self.id}}

    def _wizard(self, model, name, **defaults):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'view_mode': 'form', 'target': 'new',
                'context': {f'default_{k}': v for k, v in {'instance_id': self.id, **defaults}.items()}}

    def action_reassign(self):
        return self._wizard('clickerp.work.reassign', self.env._('Alihkan atau Delegasikan'))

    def action_clarify(self):
        return self._wizard('clickerp.work.adjustment', self.env._('Ajukan Klarifikasi atau Koreksi'))


class SlaInterval(models.Model):
    _name = 'clickerp.sla.interval'
    _description = 'Rentang Waktu Pekerjaan'
    _order = 'started_at, id'

    instance_id = fields.Many2one('clickerp.sla.instance', 'Pekerjaan', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='instance_id.company_id', store=True)
    kind = fields.Selection([('hold', 'Dipegang'), *PHASES[1:5]], 'Jenis', required=True, readonly=True)
    user_id = fields.Many2one('res.users', 'Pemegang', readonly=True, index='btree_not_null')
    source = fields.Char('Asal', default='doc', required=True, readonly=True)
    started_at = fields.Datetime('Mulai', required=True, readonly=True)
    ended_at = fields.Datetime('Selesai', readonly=True)
    business_seconds = fields.Integer('Jam Kerja (detik)', readonly=True)
    active_seconds = fields.Integer('Waktu Aktif (detik)', readonly=True)
    stalled = fields.Boolean('Macet', readonly=True)

    _order_check = models.Constraint('CHECK(ended_at IS NULL OR ended_at >= started_at)', 'Waktu selesai tidak boleh sebelum mulai.')
    _one_open = models.UniqueIndex('(instance_id, kind, source) WHERE ended_at IS NULL', 'Rentang yang sama masih terbuka.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Rentang waktu hanya dicatat oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Rentang waktu tidak dapat diubah.'))
        return super().write(vals)


class SlaEvent(models.Model):
    _name = 'clickerp.sla.event'
    _description = 'Buku Catatan SLA'
    _order = 'occurred_at desc, id desc'
    _rec_name = 'kind'

    instance_id = fields.Many2one('clickerp.sla.instance', 'Pekerjaan', required=True, readonly=True, index=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)
    kind = fields.Selection(EVENTS, 'Peristiwa', required=True, readonly=True)
    occurred_at = fields.Datetime('Waktu', required=True, readonly=True, index=True)
    actor_id = fields.Many2one('res.users', 'Oleh', readonly=True, ondelete='restrict')
    detail = fields.Char('Keterangan', readonly=True)
    data = fields.Json(readonly=True)
    correlation_id = fields.Char('ID Korelasi', readonly=True, index=True)
    idempotency_key = fields.Char('Kunci Unik', required=True, readonly=True)

    _key = models.Constraint('unique(idempotency_key)', 'Peristiwa ini sudah tercatat.')

    def init(self):
        self.env.cr.execute("""
            CREATE OR REPLACE FUNCTION clickerp_sla_event_guard() RETURNS trigger AS $$
            BEGIN RAISE EXCEPTION 'Buku catatan SLA hanya bertambah' USING ERRCODE = 'check_violation'; END $$ LANGUAGE plpgsql;
            DROP TRIGGER IF EXISTS clickerp_sla_event_append_only ON clickerp_sla_event;
            CREATE TRIGGER clickerp_sla_event_append_only BEFORE UPDATE OR DELETE ON clickerp_sla_event FOR EACH ROW EXECUTE FUNCTION clickerp_sla_event_guard()""")

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Buku catatan SLA hanya diisi oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        raise UserError(self.env._('Buku catatan SLA tidak dapat diubah.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Buku catatan SLA tidak dapat dihapus.'))


class SlaLifecycle(models.AbstractModel):
    """SlaLifecycleService. Semua metode aman dipanggil ulang dengan kunci yang sama."""
    _name = 'clickerp.sla.lifecycle'
    _description = 'Layanan Siklus SLA'

    # ------------------------------------------------------------------ penangan peristiwa domain
    def _in_order(self, event):
        """Peristiwa satu dokumen diterapkan berurutan. Yang lebih awal dan tertunda dicoba dulu; bila masih gagal, yang ini ikut menunggu."""
        earlier = event.search([('id', '<', event.id), ('res_model', '=', event.res_model), ('res_id', '=', event.res_id), ('code', '=like', 'work.%'),
                                ('state', 'in', ('pending', 'failed'))], order='id')
        for item in earlier:
            item._process()
            if item.state not in ('done', 'dead'):
                raise UserError(self.env._('Menunggu peristiwa sebelumnya pada dokumen yang sama.'))

    @on_event('work.source.changed')
    def _on_source_changed(self, event, payload):
        self._in_order(event)
        self._apply(event.res_model, event.res_id, payload, event.idempotency_key)

    @on_event('work.source.wait')
    def _on_source_wait(self, event, payload):
        self._in_order(event)
        at = datetime.fromisoformat(payload['at'])
        for instance in self._open_instances(event.res_model, event.res_id):
            key = f'{event.idempotency_key}:{instance.id}'
            if payload['open']:
                self.pause(instance, payload['kind'], at, key, source=payload['source'], actor=payload.get('actor'))
            else:
                self.resume(instance, at, key, source=payload['source'], actor=payload.get('actor'))

    @on_event('work.evidence')
    def _on_evidence(self, event, payload):
        self._in_order(event)
        at = datetime.fromisoformat(payload['at'])
        for instance in self._open_instances(event.res_model, event.res_id):
            key = f'{event.idempotency_key}:{instance.id}'
            if self._log(instance, 'evidence', at, key, payload.get('actor'), payload.get('detail')):
                if payload.get('responded'):
                    self.record_first_response(instance, at, key, payload.get('actor'))
                if payload.get('resume_external') and instance.interval_ids.filtered(lambda i: i.kind == 'external' and not i.ended_at):
                    self.resume(instance, at, key, source='doc', actor=payload.get('actor'))
                if payload.get('pause_external') and instance.phase == 'active':
                    self.pause(instance, 'external', at, key, actor=payload.get('actor'))

    # ------------------------------------------------------------------ dasar
    def _instances(self, model, res_id):
        return internal(self.env['clickerp.sla.instance'].sudo()).search([('res_model', '=', model), ('res_id', '=', res_id)], order='cycle desc, id desc')

    def _open_instances(self, model, res_id):
        return self._instances(model, res_id).filtered('is_open')

    def _log(self, instance, kind, at, key, actor=None, detail=None, data=None):
        """→ True bila baru dicatat; False bila kunci ini sudah pernah diterapkan."""
        Event = internal(self.env['clickerp.sla.event'].sudo())
        key = f'{key}:{kind}'
        if Event.search_count([('idempotency_key', '=', key)], limit=1):
            return False
        Event.create({'instance_id': instance.id, 'company_id': instance.company_id.id, 'kind': kind, 'occurred_at': at, 'actor_id': actor or False,
                      'detail': (detail or '')[:250] or False, 'data': data or False, 'correlation_id': instance.correlation_id, 'idempotency_key': key})
        return True

    def _open_interval(self, instance, kind, at, user=False, source='doc'):
        Interval = internal(self.env['clickerp.sla.interval'].sudo())
        if not Interval.search_count([('instance_id', '=', instance.id), ('kind', '=', kind), ('source', '=', source), ('ended_at', '=', False)], limit=1):
            Interval.create({'instance_id': instance.id, 'kind': kind, 'started_at': at, 'user_id': user or False, 'source': source})

    def _close_intervals(self, instance, at, condition=lambda i: True):
        for interval in internal(instance.interval_ids).filtered(lambda i: not i.ended_at and condition(i)):
            interval.write({'ended_at': max(at, interval.started_at)})
        instance.interval_ids.flush_recordset()

    def _sync_phase(self, instance):
        if instance.phase in CLOSED:
            return
        waits = instance.interval_ids.filtered(lambda i: not i.ended_at and i.kind in WAITS)
        own = waits.filtered(lambda i: i.source == 'doc') or waits
        instance.write({'phase': own[:1].kind or 'active'})

    # ------------------------------------------------------------------ penerapan keadaan dokumen
    def _apply(self, model, res_id, payload, key):
        at = datetime.fromisoformat(payload['at'])
        after, before = payload['after'], payload.get('before')
        actor, phase = payload.get('actor'), after.get('phase')
        process = self.env['clickerp.work.process'].sudo().search([('code', '=', after['process'])], limit=1)
        instance = self._instances(model, res_id).filtered(lambda i: i.process_id == process)[:1]
        if not instance:
            if phase not in OPEN or before and before.get('phase'):
                return instance     # dokumen lama, atau yang langsung jadi, tidak diukur
            instance = self.start(model, res_id, process, after, at, key, actor)
            if not instance:
                return instance
        elif instance.phase in CLOSED:
            if phase not in OPEN:
                return instance
            instance = self.reopen(instance, at, key, actor, after)
            if not instance:
                return instance
        instance.write({'stage': after.get('stage'), 'res_name': after.get('name') or instance.res_name})
        if actor and actor not in (instance.credited_user_id.id, instance.owner_id.id) and actor not in instance.contributor_ids.ids:
            instance.write({'contributor_ids': [(4, actor)]})
        if after.get('owner') != instance.owner_id.id and phase in OPEN:
            self.reassign(instance, after.get('owner'), at, key, actor)
        if after.get('performer') and after['performer'] != instance.credited_user_id.id and phase in OPEN:
            self.delegate(instance, after['performer'], at, key, actor)
        if after.get('deadline') and after.get('deadline') != (before or {}).get('deadline'):
            self._follow_deadline(instance, after['deadline'], at, key, actor)
        if payload.get('rework') and self._log(instance, 'rework', at, key, actor, payload.get('detail')):
            instance.write({'rework_count': instance.rework_count + 1})
        if payload.get('rejected') and self._log(instance, 'reject', at, key, actor, payload.get('detail')):
            instance.write({'rejection_count': instance.rejection_count + 1})
        if after.get('responded') or phase in ('external', 'done'):
            self.record_first_response(instance, at, key, actor)
        if model == 'mail.activity' and phase == 'done' and not instance.policy_version_id.activity_completion:
            self.cancel(instance, at, key, actor)
        elif phase == 'done':
            self.complete(instance, at, key, actor, validation=after.get('validation') or 'valid', detail=after.get('stage'))
        elif phase == 'cancelled' or not phase:     # tanpa keadaan kerja = gilirannya ditarik kembali
            self.cancel(instance, at, key, actor)
        elif phase in WAITS:
            self.pause(instance, phase, at, key, actor=actor)
        else:
            self.resume(instance, at, key, actor=actor)
        return instance

    def start(self, model, res_id, process, state, at, key, actor=None, cycle=1):
        company = self.env['res.company'].sudo().browse(state.get('company') or self.env.company.id)
        user = self.env['res.users'].sudo().browse(state.get('owner') or [])
        hours = self.env['clickerp.work.hours']
        department = hours._employee(user, company).department_id
        version = self.env['clickerp.sla.policy']._version_for(process, company, department, at)
        if not version:
            return self.env['clickerp.sla.instance']
        record = self.env[model].sudo().browse(res_id).exists()
        complexity = self.env['clickerp.work.complexity']._match(process, record) if record else self.env['clickerp.work.complexity']
        calendar = hours._resolve(user, company, department, version)
        factor = complexity.target_factor if complexity else 1.0
        parent = self.env['clickerp.sla.instance']
        if state.get('parent'):
            parent = self._open_instances(*state['parent'])[:1]
        instance = internal(self.env['clickerp.sla.instance'].sudo()).create({
            'process_id': process.id, 'policy_version_id': version.id, 'calendar_id': calendar.id, 'company_id': company.id, 'department_id': department.id,
            'res_model': model, 'res_id': res_id, 'res_name': state.get('name'), 'stage': state.get('stage'), 'cycle': cycle, 'parent_id': parent.id,
            'correlation_id': state.get('correlation') or f'{model}:{res_id}', 'owner_id': user.id, 'credited_user_id': user.id, 'started_at': at,
            'approver_id': user.id if process.code == 'approval' else False, 'complexity_id': complexity.id, 'weight': complexity.weight if complexity else 1.0,
            'effort_seconds': round(version.effort_seconds * (complexity.weight if complexity else 1.0)),
            'target_seconds': round(version.resolution_seconds * factor), 'response_target_seconds': round(version.response_seconds * factor)})
        performer = state.get('performer') or user.id
        if performer != user.id:
            instance.write({'credited_user_id': performer, 'delegated': True})
        self._open_interval(instance, 'hold', at, performer)
        self._log(instance, 'start', at, key, actor, state.get('stage'), {'policy_version': version.id, 'calendar': calendar.id, 'target_seconds': instance.target_seconds})
        self.recalculate(instance, at)
        return instance

    def _follow_deadline(self, instance, deadline, at, key, actor=None):
        if not instance.policy_version_id.use_document_deadline or instance.breached:
            return
        target = self.env['clickerp.work.hours']._seconds(instance.calendar_id, instance.started_at, datetime.fromisoformat(deadline))
        if target and target != instance.target_seconds and self._log(instance, 'target', at, key, actor, data={'before': instance.target_seconds, 'after': target}):
            instance.write({'target_seconds': target})

    def record_first_response(self, instance, at, key, actor=None):
        if not instance.first_response_at and self._log(instance, 'first_response', at, key, actor):
            instance.write({'first_response_at': at})
            self.recalculate(instance, at)

    def pause(self, instance, kind, at, key, source='doc', actor=None):
        if instance.phase in CLOSED or not instance.policy_version_id[f'pause_{kind}']:
            return
        current = instance.interval_ids.filtered(lambda i: not i.ended_at and i.kind in WAITS and i.source == source)
        if current.kind == kind:
            return
        self._close_intervals(instance, at, lambda i: i in current)
        self._open_interval(instance, kind, at, source=source)
        self._log(instance, 'approval_handoff' if kind == 'approval' else 'pause', at, f'{key}:{source}', actor, dict(PHASES)[kind], {'kind': kind, 'source': source})
        self._sync_phase(instance)
        self.recalculate(instance, at)

    def handoff_to_approval(self, instance, at, key, source='doc', actor=None):
        self.pause(instance, 'approval', at, key, source, actor)

    def resume(self, instance, at, key, source='doc', actor=None):
        current = instance.interval_ids.filtered(lambda i: not i.ended_at and i.kind in WAITS and i.source == source)
        if instance.phase in CLOSED or not current:
            return
        self._close_intervals(instance, at, lambda i: i in current)
        self._log(instance, 'resume', at, f'{key}:{source}', actor, data={'after': current.kind, 'source': source})
        instance.write({'stalled_at': False})
        self._sync_phase(instance)
        self.recalculate(instance, at)

    def reassign(self, instance, user_id, at, key, actor=None, reason=None):
        """Penanggung jawab dan pelaksana berganti. Waktu yang sudah dipakai tetap menjadi milik pemegang lama."""
        old = instance.owner_id
        if (user_id or False) == old.id or not self._log(instance, 'reassign', at, key, actor, reason, {'before': old.id, 'after': user_id or False}):
            return
        self._hold(instance, user_id, at)
        instance.write({'owner_id': user_id or False, 'credited_user_id': user_id or False, 'delegated': False, **({'approver_id': user_id} if instance.approver_id else {})})
        if user_id and not instance.department_id:
            instance.write({'department_id': self.env['clickerp.work.hours']._employee(instance.owner_id, instance.company_id).department_id.id})
        self.recalculate(instance, at)

    def delegate(self, instance, user_id, at, key, actor=None, reason=None):
        """Pelaksana berganti, penanggung jawab tetap."""
        if user_id == instance.credited_user_id.id or not self._log(instance, 'delegate', at, key, actor, reason, {'before': instance.credited_user_id.id, 'after': user_id}):
            return
        self._hold(instance, user_id, at)
        instance.write({'credited_user_id': user_id, 'delegated': user_id != instance.owner_id.id})
        self.recalculate(instance, at)

    def _hold(self, instance, user_id, at):
        if instance.phase in CLOSED:
            return
        self._close_intervals(instance, at, lambda i: i.kind == 'hold')
        self._open_interval(instance, 'hold', at, user_id)

    def complete(self, instance, at, key, actor=None, validation='valid', detail=None):
        if instance.phase in CLOSED or not self._log(instance, 'complete', at, key, actor, detail, {'validation': validation}):
            return
        self._close_intervals(instance, at)
        instance.write({'phase': 'done', 'done_at': at, 'validation': validation, 'stalled_at': False})
        self.recalculate(instance, at)
        self._drop_alerts(instance)

    def cancel(self, instance, at, key, actor=None):
        if instance.phase in CLOSED or not self._log(instance, 'cancel', at, key, actor):
            return
        self._close_intervals(instance, at)
        instance.write({'phase': 'cancelled', 'done_at': at, 'stalled_at': False})
        self.recalculate(instance, at)
        self._drop_alerts(instance)

    def reopen(self, instance, at, key, actor=None, state=None):
        """Dalam jendela: pekerjaan yang sama. Setelahnya menurut kebijakan: pekerjaan baru, tetap sama, atau diabaikan."""
        version = instance.policy_version_id
        late = instance.done_at and (at - instance.done_at).total_seconds() > version.reopen_window_seconds
        if late and version.reopen_late_action == 'ignore':
            return self.env['clickerp.sla.instance']
        if late and version.reopen_late_action == 'new_cycle':
            state = {**(state or {}), 'company': instance.company_id.id, 'correlation': instance.correlation_id, 'name': (state or {}).get('name') or instance.res_name,
                     'owner': (state or {}).get('owner', instance.owner_id.id)}
            return self.start(instance.res_model, instance.res_id, instance.process_id, state, at, f'{key}:cycle', actor, cycle=instance.cycle + 1)
        if not self._log(instance, 'reopen', at, key, actor):
            return instance
        instance.write({'phase': 'active', 'done_at': False, 'reopen_count': instance.reopen_count + (0 if instance.phase == 'cancelled' else 1), 'validation': 'na'})
        self._open_interval(instance, 'hold', at, instance.credited_user_id.id)
        self.recalculate(instance, at)
        return instance

    # ------------------------------------------------------------------ hitung ulang
    def recalculate(self, instances, at=None):
        """Turunkan semua durasi dari rentang waktu. Hasilnya selalu sama untuk masukan yang sama."""
        hours = self.env['clickerp.work.hours']
        at = at or hours._now()
        for instance in internal(instances.sudo()):
            rows = instance.interval_ids.sorted('started_at')
            if not rows:
                continue
            span = {row.id: (row.started_at, row.ended_at or max(at, row.started_at)) for row in rows}
            holds = rows.filtered(lambda i: i.kind == 'hold')
            work = hours._windows(instance.calendar_id, min(s for s, _e in span.values()), max(e for _s, e in span.values()))
            held = intervals.intersect(work, [span[i.id] for i in holds])
            waits = {kind: intervals.intersect(held, [span[i.id] for i in rows if i.kind == kind]) for kind in WAITS}
            waiting = intervals.merge([w for kind in WAITS for w in waits[kind]])
            active = intervals.subtract(held, waiting)
            for row in rows:
                part = intervals.intersect(work, [span[row.id]])
                vals = {'business_seconds': intervals.seconds(part), 'active_seconds': intervals.seconds(intervals.subtract(part, waiting)) if row.kind == 'hold' else 0}
                if any(row[k] != v for k, v in vals.items()):
                    internal(row).write(vals)
            elapsed, used, target = intervals.seconds(held), intervals.seconds(active), instance.target_seconds
            effective = max(used - instance.adjusted_seconds, 0)
            vals = {'elapsed_seconds': elapsed, 'active_seconds': used, 'waiting_seconds': intervals.seconds(waiting), 'calculated_at': at,
                    **{f'{kind}_seconds': intervals.seconds(waits[kind]) for kind in WAITS},
                    'breached': effective > target, 'process_late': elapsed > target, 'progress_percent': min(round(100 * effective / target), 9999) if target else 0}
            if instance.first_response_at or instance.is_open:
                until = instance.first_response_at or at
                response = intervals.seconds(intervals.intersect(active, [(instance.started_at, until)]))
                vals.update(response_seconds=response, response_breached=bool(instance.response_target_seconds) and response > instance.response_target_seconds)
            if instance.phase == 'active':
                vals['due_at'] = hours._add(instance.calendar_id, at, max(target - effective, 0)) if effective <= target else instance.due_at or at
            elif instance.phase in WAITS:
                vals['due_at'] = False
            if vals['breached'] and not instance.breached_at:
                vals['breached_at'] = at
            elif not vals['breached']:
                vals['breached_at'] = False
            vals['delay_cause'] = self._delay_cause(instance, vals)
            instance.write({k: v for k, v in vals.items() if k == 'calculated_at' or instance[k] != v})

    def _delay_cause(self, instance, vals):
        if not vals['process_late']:
            return False
        if vals['breached']:
            if instance.rework_count:
                return 'rework'
            load = self.env['clickerp.workload.snapshot'].sudo().search([('user_id', '=', instance.credited_user_id.id), ('date', '<=', vals['calculated_at'].date())], limit=1) \
                if instance.credited_user_id else None
            return 'overload' if load and load.overloaded else 'execution'
        return max(WAITS, key=lambda kind: vals[f'{kind}_seconds'])

    # ------------------------------------------------------------------ penjadwal
    @api.model
    def _cron_monitor(self, limit=2000):
        """Hitung ulang pekerjaan terbuka, lalu beri peringatan, eskalasi, dan tandai jeda macet."""
        now = self.env['clickerp.work.hours']._now()
        Instance = internal(self.env['clickerp.sla.instance'].sudo())
        for instance in Instance.search([('is_open', '=', True)], order='calculated_at NULLS FIRST, id', limit=limit):
            self.recalculate(instance, now)
            self.detect_stalled_pauses(instance, now)
            if instance.phase == 'active':
                self._alert(instance, now)

    def _alert(self, instance, now):
        version, key = instance.policy_version_id, f'monitor:{instance.id}:{instance.reopen_count}'
        percent = instance.progress_percent
        if instance.breached:
            self._log(instance, 'breach', now, key)
        if percent >= version.escalation_percent and not instance.escalated_at:
            instance.write({'escalated_at': now, 'warned_at': instance.warned_at or now})
            target = version.escalation_user_id or self._manager(instance)
            if self._log(instance, 'escalate', now, key, data={'percent': percent, 'to': target.id}):
                self._notify(instance, target or instance.credited_user_id, self.env._('Melewati batas SLA: %s', instance.res_name or ''), self._advice(instance))
        elif percent >= version.warning_percent and not instance.warned_at:
            instance.write({'warned_at': now})
            if self._log(instance, 'warning', now, key, data={'percent': percent}):
                self._notify(instance, instance.credited_user_id, self.env._('Sudah %(p)s%% dari target waktu: %(n)s', p=percent, n=instance.res_name or ''))

    def _advice(self, instance):
        """Saran saja. Tugas tidak pernah dialihkan tanpa keputusan orang."""
        user = instance.credited_user_id
        if not user:
            return self.env._('Belum ada pelaksananya. Buka pekerjaan ini lalu klik "Alihkan / Delegasikan".')
        away = self.env['clickerp.work.capacity.service']._absent(user, instance.company_id)
        options = self.env['clickerp.work.capacity.service']._candidates(instance)[:3]
        names = ', '.join(o['name'] for o in options)
        lead = self.env._('%s sedang tidak tersedia. ', user.name) if away else ''
        return lead + (self.env._('Rekan dengan ruang kerja: %s.', names) if names else self.env._('Belum ada rekan sedepartemen dengan ruang kerja.'))

    def _manager(self, instance):
        employee = self.env['clickerp.work.hours']._employee(instance.credited_user_id or instance.owner_id, instance.company_id)
        return employee.parent_id.user_id or instance.department_id.manager_id.user_id

    def _notify(self, instance, user, summary, note=''):
        """Pengingat di dalam aplikasi saja, tanpa email."""
        if user and user.active:
            instance.with_context(mail_activity_quick_update=True).activity_schedule('clickerp_performance.activity_sla', user_id=user.id, summary=summary[:250], note=note)

    def _drop_alerts(self, instance):
        instance.sudo().activity_unlink(['clickerp_performance.activity_sla'])

    def detect_stalled_pauses(self, instances, now=None):
        now = now or self.env['clickerp.work.hours']._now()
        for instance in instances:
            cap = instance.policy_version_id.external_cap_seconds
            waiting = instance.interval_ids.filtered(lambda i: i.kind == 'external' and not i.ended_at)
            if not cap or not waiting or instance.stalled_at or instance.external_seconds <= cap:
                continue
            key = f'stalled:{instance.id}:{waiting[0].id}'
            if not self._log(instance, 'stalled', now, key, data={'external_seconds': instance.external_seconds, 'cap': cap}):
                continue
            if instance.policy_version_id.stalled_action == 'resume':
                earlier = instance.external_seconds - sum(waiting.mapped('business_seconds'))
                moment = self.env['clickerp.work.hours']._add(instance.calendar_id, waiting[0].started_at, max(cap - earlier, 0)) or now
                self.resume(instance, min(moment, now), key)
                self.recalculate(instance, now)
            internal(waiting).write({'stalled': True})
            instance.write({'stalled_at': now})
            self._notify(instance, instance.credited_user_id, self.env._('Terlalu lama menunggu pihak luar: %s', instance.res_name or ''))

    @api.model
    def _cron_cleanup(self):
        """Peristiwa yang sudah diterapkan ada salinannya di buku catatan; antreannya cukup disimpan 90 hari."""
        old = self.env['clickerp.domain.event'].sudo().search([('code', '=like', 'work.%'), ('state', '=', 'done'), ('occurred_at', '<', fields.Datetime.now() - timedelta(days=90))], limit=5000)
        old.unlink()
        self.env['clickerp.workload.snapshot'].sudo().search([('date', '<', fields.Date.today() - timedelta(days=400))], limit=5000).unlink()


class WorkSourceMixin(models.AbstractModel):
    """Pasang pada dokumen sumber. Tidak menambah field dan tidak pernah menggagalkan dokumennya."""
    _name = 'clickerp.work.source.mixin'
    _description = 'Sumber Pekerjaan Terukur'

    _work_fields = ()           # perubahan field ini memicu pemeriksaan
    _work_rework = frozenset()  # {(tahap_lama, tahap_baru)}
    _work_reject = frozenset()

    def _work_state(self):
        """→ dict keadaan kerja, atau None bila dokumen ini tidak diukur. Kunci: process, stage, phase, owner; opsional responded, validation, deadline, parent."""
        return None

    def _work_correlation(self):
        return f'{self._name}:{self.id}'

    def _work_codes(self):
        """Kode proses yang mungkin dihasilkan model ini."""
        return ()

    def _work_enabled(self):
        return not self.env.context.get('work_skip') and bool(self.env['clickerp.work.process']._tracked_codes().intersection(self._work_codes()))

    def _work_read(self):
        out = {}
        for rec in self.sudo():
            state = rec._work_state()
            if state:
                company = rec.company_id if 'company_id' in rec._fields else self.env.company
                deadline = state.pop('deadline', None)
                if deadline and not isinstance(deadline, datetime):
                    deadline = datetime.combine(deadline, datetime.max.time()).replace(microsecond=0)
                out[rec.id] = {**state, 'owner': state.get('owner') or False, 'company': (company or self.env.company).id, 'name': (state.get('name') or rec.display_name or '')[:200],
                               'deadline': deadline.isoformat() if deadline else None}
        return out

    def _work_emit(self, before):
        """Bandingkan dengan keadaan sebelumnya dan catat perubahannya sekali."""
        now = self.env['clickerp.work.hours']._now()
        tracked = self.env['clickerp.work.process']._tracked_codes()
        after = self._work_read()
        for rec in self.sudo():
            new, old = after.get(rec.id), before.get(rec.id)
            if not new or new['process'] not in tracked or old and all(old.get(k) == new.get(k) for k in ('stage', 'phase', 'owner', 'performer', 'responded', 'deadline', 'counter')):
                continue
            move = (old['stage'], new['stage']) if old else None
            payload = {'at': now.isoformat(), 'before': old, 'after': {**new, 'correlation': rec._work_correlation()}, 'actor': self.env.uid if not self.env.user._is_superuser() else False,
                       'rework': move in self._work_rework or bool(old and (new.get('counter') or 0) > (old.get('counter') or 0)), 'rejected': move in self._work_reject,
                       'detail': f'{move[0]} → {move[1]}' if move and move[0] != move[1] else new['stage']}
            rec._work_dispatch('work.source.changed', payload)

    def _work_dispatch(self, code, payload):
        self.ensure_one()
        Event = self.env['clickerp.domain.event']
        payload = {'at': self.env['clickerp.work.hours']._now().isoformat(), **json.loads(json.dumps(payload, default=str))}
        with self.env.cr.savepoint():
            Event._emit(code, self.sudo(), payload, key=f'work:{self._name}:{self.id}:{payload["at"]}:{uuid.uuid4().hex[:12]}')._process()

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if records._work_enabled():
            records._work_emit({})
        return records

    def write(self, vals):
        if self._work_fields and not set(self._work_fields) & set(vals) or not self._work_enabled():
            return super().write(vals)
        before = self._work_read()
        res = super().write(vals)
        self.exists()._work_emit(before)
        return res

    def unlink(self):
        """Dokumen yang dihapus dianggap batal, jadi tidak terus terhitung sebagai beban."""
        if self._work_enabled():
            for rec_id, state in self._work_read().items():
                if state['phase'] in OPEN:
                    self.browse(rec_id)._work_dispatch('work.source.changed', {'before': state, 'after': {**state, 'phase': 'cancelled'}, 'actor': self.env.uid if not self.env.user._is_superuser() else False})
        return super().unlink()
