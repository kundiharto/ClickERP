"""Koreksi resmi. Angka mentah tidak pernah ditimpa; nilai sebelum dan sesudah selalu tersimpan."""
from odoo import api, fields, models
from odoo.addons.clickerp_approvals.models.adjust import term
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal
from odoo.exceptions import AccessError, UserError

from ..lib import scoring
from ..lib.text import duration, number


class WorkAdjustment(models.Model):
    _name = 'clickerp.work.adjustment'
    _description = 'Klarifikasi dan Koreksi'
    _inherit = ['clickerp.approval.adjust', 'mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    _adjust_quiet = True

    name = fields.Char(compute='_compute_name')
    instance_id = fields.Many2one('clickerp.sla.instance', 'Pekerjaan', index='btree_not_null', ondelete='restrict')
    snapshot_id = fields.Many2one('clickerp.kpi.snapshot', 'Hasil Periode', index='btree_not_null', ondelete='restrict')
    company_id = fields.Many2one('res.company', 'Perusahaan', compute='_compute_company', store=True)
    kind = fields.Selection([('note', 'Klarifikasi saja'), ('time', 'Keluarkan sebagian waktu'), ('exclude', 'Jangan dinilai'), ('snapshot', 'Koreksi hasil periode terkunci')], 'Permintaan', required=True, default='note', tracking=True)
    excluded_hours = fields.Float('Waktu Dikeluarkan (jam)', help='Jam kerja yang tidak seharusnya dihitung, misalnya sistem mati.')
    component = fields.Selection([('speed', 'Kecepatan'), ('throughput', 'Produktivitas'), ('quality', 'Kualitas')], 'Komponen')
    new_value = fields.Float('Nilai Baru')
    reason = fields.Text('Alasan', required=True, tracking=True)
    state = fields.Selection([('submitted', 'Menunggu Keputusan'), ('approved', 'Disetujui'), ('rejected', 'Ditolak')], 'Status', default='submitted', required=True, readonly=True, tracking=True, index=True)
    requester_id = fields.Many2one('res.users', 'Diajukan Oleh', required=True, readonly=True, default=lambda s: s.env.user)
    subject_id = fields.Many2one('res.users', 'Karyawan Terkait', compute='_compute_subject', store=True)
    decided_by_id = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True)
    decided_at = fields.Datetime('Diputuskan Pada', readonly=True)
    decision_note = fields.Char('Catatan Keputusan')
    before = fields.Json(readonly=True)
    after = fields.Json(readonly=True)
    before_text = fields.Char('Sebelum', compute='_compute_texts')
    after_text = fields.Char('Sesudah', compute='_compute_texts')
    result_snapshot_id = fields.Many2one('clickerp.kpi.snapshot', 'Revisi yang Dihasilkan', readonly=True)
    can_decide = fields.Boolean(compute='_compute_can_decide')

    _one_target = models.Constraint('CHECK((instance_id IS NOT NULL)::int + (snapshot_id IS NOT NULL)::int = 1)', 'Pilih satu pekerjaan atau satu hasil periode.')
    _reason = models.Constraint("CHECK(length(btrim(reason)) > 0)", 'Isi alasannya.')

    @api.depends('instance_id', 'snapshot_id')
    def _compute_name(self):
        for rec in self:
            rec.name = rec.instance_id.res_name or rec.snapshot_id.display_name or self.env._('Koreksi')

    @api.depends('instance_id', 'snapshot_id')
    def _compute_company(self):
        for rec in self:
            rec.company_id = rec.instance_id.company_id or rec.snapshot_id.company_id

    @api.depends('instance_id', 'snapshot_id')
    def _compute_subject(self):
        for rec in self:
            rec.subject_id = rec.instance_id.credited_user_id or rec.snapshot_id.user_id

    @api.depends('before', 'after')
    def _compute_texts(self):
        for rec in self:
            rec.before_text, rec.after_text = (' · '.join(filter(None, (self._readable(k, v) for k, v in (data or {}).items()))) for data in (rec.before, rec.after))

    def _readable(self, key, value):
        """Satu nilai tersimpan → kalimat pendek. Kunci yang tidak dikenal dilewati; angka mentahnya tetap ada di datanya."""
        _ = self.env._
        if key in ('active_seconds', 'adjusted_seconds'):
            return _('Waktu aktif %s', duration(value)) if key == 'active_seconds' else _('Dikeluarkan %s', duration(value))
        if key == 'breached':
            return _('Lewat target') if value else _('Tepat waktu')
        if key == 'eligible':
            return _('Dinilai') if value else _('Tidak dinilai')
        labels = {'speed': _('Kecepatan'), 'throughput': _('Produktivitas'), 'quality': _('Kualitas'), 'composite': _('Nilai gabungan')}
        return f'{labels[key]} {number(value) if value is not None else _("tidak tersedia")}' if key in labels else ''

    @api.depends_context('uid')
    @api.depends('state')
    def _compute_can_decide(self):
        allowed = self.env.user.has_group('clickerp_performance.group_kpi_adjustments')
        for rec in self:
            rec.can_decide = allowed and rec.state == 'submitted' and self.env.user not in (rec.requester_id, rec.subject_id)

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            for vals in vals_list:
                vals.update(state='submitted', requester_id=self.env.uid)
                for name in ('before', 'after', 'decided_by_id', 'decided_at', 'result_snapshot_id'):
                    vals.pop(name, None)
        records = super().create(vals_list)
        for rec in records:
            (rec.instance_id or rec.snapshot_id).check_access('read')
            rec._check_request()
            rec._adjust_freeze()
            rec._ask_decision()
        return records

    def write(self, vals):
        if self.env.su and vals.keys() <= {'adjust_asked', 'adjust_note', 'adjust_waiting', 'adjust_accepted', 'adjust_by_id'}:
            return super().write(vals)
        numbers = {'excluded_hours', 'new_value'} & vals.keys()
        if numbers and not is_internal(self.env) and vals.keys() <= {'excluded_hours', 'new_value', 'decision_note'} and all(rec._adjust_open() for rec in self):
            result = super().write(vals)
            self._adjust_check()
            return result
        if not is_internal(self.env) and any(not k.startswith(('message_', 'activity_')) and k != 'decision_note' for k in vals):
            raise UserError(self.env._('Pengajuan tidak dapat diubah setelah disimpan. Ajukan yang baru bila perlu.'))
        if not is_internal(self.env) and 'decision_note' in vals and not all(r.can_decide for r in self):
            raise AccessError(self.env._('Catatan keputusan hanya diisi oleh pemutus.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Pengajuan koreksi tidak dapat dihapus karena menjadi jejak audit.'))

    def _locked_period(self):
        """Periode terkunci yang sudah memuat pekerjaan ini."""
        instance = self.instance_id.sudo()
        moments = [m for m in (instance.done_at, instance.breached_at) if m]
        periods = self.env['clickerp.kpi.period'].sudo().search([('company_id', '=', instance.company_id.id), ('state', '=', 'locked')])
        return periods.filtered(lambda p: any(p._bounds()[0] <= m < p._bounds()[1] for m in moments))[:1]

    def _check_request(self):
        _ = self.env._
        if self.kind == 'snapshot':
            if not self.snapshot_id or not self.component or not 0 <= self.new_value <= 100:
                raise UserError(_('Pilih komponen dan isi nilai baru antara 0 dan 100.'))
            if self.snapshot_id.status != 'closed_locked':
                raise UserError(_('Periode ini masih terbuka. Koreksi pekerjaannya, lalu hasilnya dihitung ulang sendiri.'))
        elif self.kind != 'note':
            if not self.instance_id:
                raise UserError(_('Koreksi ini hanya untuk satu pekerjaan.'))
            if self.kind == 'time' and self.excluded_hours <= 0:
                raise UserError(_('Isi berapa jam yang dikeluarkan.'))
            if period := self._locked_period():
                raise UserError(_('Pekerjaan ini masuk periode %s yang sudah terkunci. Ajukan koreksi dari hasil periodenya.', period.name))

    def _deciders(self):
        """Atasan karyawannya bila ia berhak memutuskan. Bila tidak, semua yang berhak. Pengaju dan karyawan terkait tidak pernah termasuk."""
        self.ensure_one()
        rec = self.sudo()
        group = self.env.ref('clickerp_performance.group_kpi_adjustments').sudo()
        users = group.all_user_ids.filtered(lambda u: u.active and not u.share and rec.company_id in u.company_ids) - rec.requester_id - rec.subject_id
        users -= self.env.ref('base.user_root').sudo()
        return users & rec.subject_id.employee_ids.parent_id.user_id or users

    def _ask_decision(self):
        rec = self.sudo()
        for user in self._deciders():
            rec.activity_schedule('clickerp_performance.activity_adjustment', user_id=user.id, note=self.env._(
                'Diajukan %(r)s untuk %(s)s: %(t)s', r=rec.requester_id.name, s=rec.subject_id.name or rec.name, t=rec.reason))

    def _tell_decision(self):
        """Pekerjaan pemutus selesai, dan pengaju serta karyawannya tahu hasilnya tanpa membuka lagi pengajuannya."""
        for rec in self.sudo():
            rec.activity_unlink(['clickerp_performance.activity_adjustment'])
            users = (rec.requester_id | rec.subject_id).filtered(lambda u: u.active and u != rec.decided_by_id)
            if users:
                result, changes = self.env._('disetujui') if rec.state == 'approved' else self.env._('ditolak'), rec._adjust_diff() if rec.state == 'approved' else []
                body = self.env._('Pengajuan “%(n)s” %(h)s oleh %(u)s.', n=rec.name, h=result, u=rec.decided_by_id.name)
                rec.message_notify(partner_ids=users.partner_id.ids, subject=self.env._('Klarifikasi kinerja %s', result), body=' '.join(filter(None, (body, changes and self.env._('Yang disetujui: %s.', rec._adjust_text(changes)), rec.decision_note))))

    # ------------------------------------------------------------------ disetujui dengan perubahan
    def _adjust_depends(self):
        return ['excluded_hours', 'new_value', 'kind']

    def _adjust_terms(self):
        _, env = self.env._, self.env
        if self.kind == 'time':
            return {'hours': term(env, _('Waktu Dikeluarkan'), self.excluded_hours, 'hour')}
        return {'value': term(env, _('Nilai Baru'), self.new_value, 'number')} if self.kind == 'snapshot' else {}

    def _adjust_decider(self):
        return self.can_decide

    def _adjust_owner(self):
        return self.sudo().requester_id.sudo(False)

    def _check_decision(self):
        for rec in self:
            if rec.state != 'submitted':
                raise UserError(self.env._('Pengajuan ini sudah diputuskan.'))
            if not rec.can_decide:
                raise AccessError(self.env._('Anda tidak dapat memutuskan pengajuan ini. Pengaju dan karyawan terkait tidak boleh memutuskan sendiri.'))

    def action_approve(self):
        self._check_decision()
        now = self.env['clickerp.work.hours']._now()
        for rec in internal(self.sudo()):
            rec._check_request()
            before, after, result = {}, {}, self.env['clickerp.kpi.snapshot']
            instance = internal(rec.instance_id)
            if rec.kind == 'exclude':
                before, after = {'eligible': instance.eligible}, {'eligible': False}
                instance.write({'eligible': False})
            elif rec.kind == 'time':
                seconds = instance.adjusted_seconds + round(rec.excluded_hours * 3600)
                before = {'adjusted_seconds': instance.adjusted_seconds, 'active_seconds': instance.active_seconds, 'breached': instance.breached}
                instance.write({'adjusted_seconds': seconds})
                self.env['clickerp.sla.lifecycle'].recalculate(instance, instance.done_at or now)
                after = {'adjusted_seconds': seconds, 'active_seconds': instance.active_seconds, 'breached': instance.breached}
            elif rec.kind == 'snapshot':
                result = rec._revise()
                before = {k: rec.snapshot_id._value(k) for k in (rec.component, 'composite')}
                after = {k: result._value(k) for k in (rec.component, 'composite')}
            if rec.kind in ('exclude', 'time'):
                self.env['clickerp.sla.lifecycle']._log(instance, 'adjust', now, f'adjustment:{rec.id}', self.env.uid, rec.reason, {'before': before, 'after': after})
            self.browse(rec.id)._adjust_done()
            rec.write({'state': 'approved', 'decided_by_id': self.env.uid, 'decided_at': now, 'before': before, 'after': after, 'result_snapshot_id': result.id})
        self._tell_decision()
        return True

    def action_reject(self):
        self._check_decision()
        internal(self.sudo()).write({'state': 'rejected', 'decided_by_id': self.env.uid, 'decided_at': self.env['clickerp.work.hours']._now()})
        self._tell_decision()
        return True

    def _revise(self):
        """Buat revisi baru dari hasil terkunci. Hasil asal dan angka mentahnya tetap ada."""
        source = self.snapshot_id.sudo()
        latest = source.search([('period_id', '=', source.period_id.id), ('scope', '=', source.scope), ('employee_id', '=', source.employee_id.id), ('department_id', '=', source.department_id.id)],
                               order='revision desc', limit=1)
        if latest != source:
            raise UserError(self.env._('Sudah ada revisi yang lebih baru. Ajukan koreksi dari revisi %s.', latest.revision))
        raw = dict(source.raw or {})
        components = {name: self.new_value if name == self.component else source._value(name) for name in ('speed', 'throughput', 'quality')}
        composite, used, missing = scoring.composite(components, raw['weights'], raw.get('missing_rule', 'withhold'))
        if not raw.get('enough_sample'):
            composite = None
        return internal(source).copy({
            'revision': source.revision + 1, 'status': 'closed_locked', 'source_snapshot_id': source.id, 'adjustment_id': self.id, 'computed_at': self.env['clickerp.work.hours']._now(),
            self.component: self.new_value, f'has_{self.component}': True, 'composite': composite or 0, 'has_composite': composite is not None,
            'raw': {**raw, 'weights_used': used, 'missing': missing, 'adjusted': {self.component: self.new_value}}})
