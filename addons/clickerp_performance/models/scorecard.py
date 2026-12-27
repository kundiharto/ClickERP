"""ScorecardAggregationService: periode, hasil, dan penguncian."""
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, pi_timezone
from odoo.exceptions import AccessError, UserError

from ..lib import scoring, stats
from .kpi import CLASS_LABELS
from .sla import CAUSES, WAITS

STATUS = [('open_rolling', 'Berjalan'), ('closed_locked', 'Terkunci')]
COMPONENTS = ('speed', 'throughput', 'quality')


def lock_trigger(cr, table):
    """Baris terkunci ditolak perubahan dan penghapusannya oleh PostgreSQL, apa pun jalur aksesnya."""
    cr.execute(f"""
        CREATE OR REPLACE FUNCTION clickerp_kpi_locked_guard() RETURNS trigger AS $$
        BEGIN
            IF OLD.status = 'closed_locked' THEN RAISE EXCEPTION 'Hasil periode terkunci tidak dapat diubah' USING ERRCODE = 'check_violation'; END IF;
            IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
            RETURN NEW;
        END $$ LANGUAGE plpgsql;
        DROP TRIGGER IF EXISTS {table}_locked ON {table};
        CREATE TRIGGER {table}_locked BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION clickerp_kpi_locked_guard()""")  # noqa: S608 - nama tabel dari kode


class SnapshotMixin(models.AbstractModel):
    _name = 'clickerp.kpi.locked.mixin'
    _description = 'Hasil yang Bisa Dikunci'

    status = fields.Selection(STATUS, 'Status', default='open_rolling', required=True, readonly=True, index=True)

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Hasil kinerja hanya dihitung oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env) or any(r.status == 'closed_locked' for r in self):
            raise AccessError(self.env._('Hasil kinerja tidak dapat diubah. Ajukan koreksi dengan alasan.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_guard(self):
        if not is_internal(self.env) or any(r.status == 'closed_locked' for r in self):
            raise UserError(self.env._('Hasil kinerja tidak dapat dihapus.'))


class KpiPeriod(models.Model):
    _name = 'clickerp.kpi.period'
    _description = 'Periode Kinerja'
    _inherit = ['mail.thread']
    _order = 'date_from desc, id desc'

    name = fields.Char('Periode', required=True)
    date_from = fields.Date('Mulai', required=True, default=lambda s: fields.Date.context_today(s).replace(day=1))
    date_to = fields.Date('Sampai', required=True, default=lambda s: fields.Date.context_today(s) + relativedelta(day=31))
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, index=True)
    state = fields.Selection([('open', 'Terbuka'), ('closing', 'Siap Ditutup'), ('locked', 'Terkunci')], 'Status', default='open', required=True, readonly=True, tracking=True)
    aggregated_at = fields.Datetime('Terakhir Dihitung', readonly=True)
    locked_at = fields.Datetime('Dikunci Pada', readonly=True)
    locked_by_id = fields.Many2one('res.users', 'Dikunci Oleh', readonly=True)
    readiness = fields.Json(readonly=True)
    snapshot_ids = fields.One2many('clickerp.kpi.snapshot', 'period_id', 'Hasil', readonly=True)

    _range = models.Constraint('unique(company_id, date_from, date_to)', 'Periode ini sudah ada.')
    _dates = models.Constraint('CHECK(date_to >= date_from)', 'Tanggal sampai tidak boleh sebelum mulai.')

    @api.constrains('date_from', 'date_to', 'company_id')
    def _check_overlap(self):
        for rec in self:
            if self.sudo().search_count([('id', '!=', rec.id), ('company_id', '=', rec.company_id.id), ('date_from', '<=', rec.date_to), ('date_to', '>=', rec.date_from)], limit=1):
                raise UserError(self.env._('Periode tidak boleh tumpang tindih.'))

    def write(self, vals):
        if not is_internal(self.env):
            if 'state' in vals:
                raise UserError(self.env._('Status periode berubah lewat tombolnya.'))
            if any(p.state == 'locked' for p in self) and any(not k.startswith(('message_', 'activity_')) for k in vals):
                raise UserError(self.env._('Periode terkunci tidak dapat diubah.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_empty(self):
        if any(p.state == 'locked' or p.sudo().snapshot_ids for p in self):
            raise UserError(self.env._('Periode yang sudah punya hasil tidak dapat dihapus.'))

    def _bounds(self):
        """Batas periode dalam UTC menurut zona waktu perusahaan."""
        self.ensure_one()
        tz = ZoneInfo(str(pi_timezone(self.env, self.company_id)))

        def utc(day):
            return datetime.combine(day, time.min, tzinfo=tz).astimezone(ZoneInfo('UTC')).replace(tzinfo=None)
        return utc(self.date_from), utc(self.date_to + timedelta(days=1))

    @api.model
    def _current(self, company):
        """Periode berjalan; dibuat per bulan bila belum ada."""
        now = self.env['clickerp.work.hours']._now()
        today = now.replace(tzinfo=ZoneInfo('UTC')).astimezone(ZoneInfo(str(pi_timezone(self.env, company)))).date()
        found = self.sudo().search([('company_id', '=', company.id), ('date_from', '<=', today), ('date_to', '>=', today)], limit=1)
        months = ['', 'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember']
        if not found:
            start, end = today.replace(day=1), today + relativedelta(day=31)
            before = self.sudo().search([('company_id', '=', company.id), ('date_to', '>=', start), ('date_to', '<', today)], order='date_to desc', limit=1)
            after = self.sudo().search([('company_id', '=', company.id), ('date_from', '>', today), ('date_from', '<=', end)], order='date_from', limit=1)
            start = before.date_to + timedelta(days=1) if before else start
            end = after.date_from - timedelta(days=1) if after else end
            found = self.sudo().create({'name': f'{months[today.month]} {today.year}', 'date_from': start, 'date_to': end, 'company_id': company.id})
        return found

    def _previous(self):
        return self.sudo().search([('company_id', '=', self.company_id.id), ('date_to', '<', self.date_from)], limit=1)

    def action_recompute(self):
        if not self.env.user.has_group('clickerp_performance.group_kpi_policies') and not self.env.user.has_group('clickerp_performance.group_kpi_org') and not self.env.su:
            raise AccessError(self.env._('Anda tidak berhak menghitung ulang hasil perusahaan.'))
        for period in self:
            if period.state == 'locked':
                raise UserError(self.env._('Periode %s sudah terkunci dan tidak dihitung ulang. Gunakan koreksi resmi.', period.name))
            self.env['clickerp.work.scorecard']._aggregate(period.sudo())
        return True

    def _readiness(self):
        """→ {blocking: [...], warnings: [...], integration: {...}}"""
        self.ensure_one()
        period, _ = self.sudo(), self.env._
        start, end = period._bounds()
        now = self.env['clickerp.work.hours']._now()
        blocking, warnings = [], []
        if now < end:
            blocking.append(_('Periode belum berakhir.'))
        queued = self.env['clickerp.domain.event'].sudo().search_count([('code', '=like', 'work.%'), ('state', 'in', ('pending', 'failed')), ('occurred_at', '<', end)])
        if queued:
            blocking.append(_('%s peristiwa kerja belum selesai diproses. Tunggu beberapa menit.', queued))
        dead = self.env['clickerp.domain.event'].sudo().search_count([('code', '=like', 'work.%'), ('state', '=', 'dead'), ('occurred_at', '>=', start), ('occurred_at', '<', end)])
        if dead:
            blocking.append(_('%s peristiwa kerja gagal permanen. Perbaiki lewat antrean peristiwa, lalu coba lagi.', dead))
        waiting = self.env['clickerp.work.adjustment'].sudo().search_count([('state', '=', 'submitted'), ('kind', '!=', 'note'), ('instance_id.company_id', '=', period.company_id.id), ('create_date', '>=', start), ('create_date', '<', now)])
        if waiting:
            blocking.append(_('%s koreksi masih menunggu keputusan.', waiting))
        notes = self.env['clickerp.work.adjustment'].sudo().search_count([
            ('state', '=', 'submitted'), ('kind', '=', 'note'), ('instance_id.company_id', '=', period.company_id.id), ('create_date', '>=', start), ('create_date', '<', now)])
        if notes:
            warnings.append(_('%s klarifikasi belum ditanggapi.', notes))
        if not period.aggregated_at or period.aggregated_at < end:
            warnings.append(_('Hasil akhir dihitung ulang saat dikunci.'))
        people = period.snapshot_ids.filtered(lambda s: s.scope == 'employee')
        for field, label in (('speed', _('kecepatan')), ('throughput', _('produktivitas')), ('quality', _('kualitas'))):
            empty = len(people.filtered(lambda s, f=field: not s[f'has_{f}']))
            if empty:
                warnings.append(_('%(n)s karyawan tidak punya data %(l)s; tercatat "tidak tersedia", bukan nol.', n=empty, l=label))
        integration = self.env['clickerp.omni.sync']._status()
        if integration['state'] != 'ok':
            warnings.append(_('Metrik OmniCRM: %s', integration['label']))
        return {'blocking': blocking, 'warnings': warnings, 'integration': integration}

    def action_open_lock(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kunci Periode'), 'res_model': 'clickerp.kpi.period.lock', 'view_mode': 'form', 'target': 'new',
                'context': {'default_period_id': self.id}}

    def _lock(self):
        self.ensure_one()
        if not self.env.user.has_group('clickerp_performance.group_kpi_policies'):
            raise AccessError(self.env._('Hanya Direktur atau pengelola kebijakan yang dapat mengunci periode.'))
        self.check_access('write')
        self.env.cr.execute('SELECT id FROM clickerp_kpi_period WHERE id = %s FOR UPDATE', [self.id])
        self.invalidate_recordset(['state'])
        period = internal(self.sudo())
        if period.state == 'locked':
            raise UserError(self.env._('Periode ini sudah terkunci.'))
        ready = self._readiness()
        if ready['blocking']:
            raise UserError(self.env._('Periode belum bisa dikunci:\n- %s', '\n- '.join(ready['blocking'])))
        self.env['clickerp.work.scorecard']._aggregate(period)
        ready = self._readiness()
        for model in ('clickerp.kpi.snapshot', 'clickerp.process.snapshot', 'clickerp.approval.snapshot'):
            rows = internal(self.env[model].sudo()).search([('period_id', '=', period.id), ('status', '=', 'open_rolling')])
            rows.write({'status': 'closed_locked'})
        period.write({'state': 'locked', 'locked_at': self.env['clickerp.work.hours']._now(), 'locked_by_id': self.env.uid, 'readiness': ready})
        period.message_post(body=self.env._('Periode dikunci oleh %s.', self.env.user.name))
        return True

    @api.model
    def _cron_aggregate(self):
        for company in self.env['res.company'].sudo().search([]):
            self._current(company)
        today = fields.Date.today()
        for period in internal(self.sudo()).search([('state', '!=', 'locked'), ('date_from', '<=', today)]):
            self.env['clickerp.work.scorecard']._aggregate(period)
            if period.state == 'open' and self.env['clickerp.work.hours']._now() >= period._bounds()[1]:
                period.write({'state': 'closing'})


class KpiPeriodLock(models.TransientModel):
    _name = 'clickerp.kpi.period.lock'
    _description = 'Kunci Periode'

    period_id = fields.Many2one('clickerp.kpi.period', 'Periode', required=True, readonly=True, ondelete='cascade')
    blocking = fields.Text('Harus Dibereskan', compute='_compute_ready')
    warnings = fields.Text('Perlu Diketahui', compute='_compute_ready')
    confirmed = fields.Boolean('Saya sudah memeriksa hasilnya', help='Setelah dikunci, hasil tidak bisa dihitung ulang. Perbaikan hanya lewat koreksi resmi yang membuat revisi baru.')

    @api.depends('period_id')
    def _compute_ready(self):
        for rec in self:
            ready = rec.period_id._readiness() if rec.period_id else {'blocking': [], 'warnings': []}
            rec.blocking, rec.warnings = '\n'.join(ready['blocking']), '\n'.join(ready['warnings'])

    def action_lock(self):
        self.ensure_one()
        if not self.confirmed:
            raise UserError(self.env._('Centang "Saya sudah memeriksa hasilnya" lebih dulu.'))
        self.period_id._lock()
        return {'type': 'ir.actions.act_window_close'}


class KpiSnapshot(models.Model):
    _name = 'clickerp.kpi.snapshot'
    _description = 'Hasil Kinerja'
    _inherit = ['clickerp.kpi.locked.mixin']
    _order = 'date_from desc, scope, revision desc, id'

    period_id = fields.Many2one('clickerp.kpi.period', 'Periode', required=True, readonly=True, index=True, ondelete='restrict')
    date_from = fields.Date('Mulai', readonly=True, index=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True)
    scope = fields.Selection([('employee', 'Karyawan'), ('department', 'Departemen'), ('company', 'Perusahaan')], 'Cakupan', required=True, readonly=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', readonly=True, index='btree_not_null', ondelete='restrict')
    user_id = fields.Many2one('res.users', 'Pengguna', readonly=True, index='btree_not_null', ondelete='restrict')
    department_id = fields.Many2one('hr.department', 'Departemen', readonly=True, index='btree_not_null', ondelete='restrict')
    revision = fields.Integer('Revisi', default=0, required=True, readonly=True)
    profile_version_id = fields.Many2one('clickerp.kpi.profile.version', 'Profil KPI', readonly=True, ondelete='restrict')
    computed_at = fields.Datetime('Dihitung', readonly=True)

    sample = fields.Integer('Jumlah Pekerjaan', readonly=True)
    done_count = fields.Integer('Selesai', readonly=True)
    late_count = fields.Integer('Lewat Target', readonly=True)
    has_speed = fields.Boolean(readonly=True)
    has_throughput = fields.Boolean(readonly=True)
    has_quality = fields.Boolean(readonly=True)
    has_composite = fields.Boolean(readonly=True)
    speed = fields.Float('Kecepatan', readonly=True, aggregator='avg')
    throughput = fields.Float('Produktivitas', readonly=True, aggregator='avg')
    throughput_raw = fields.Float('Produktivitas Mentah (%)', readonly=True, aggregator='avg')
    quality = fields.Float('Kualitas', readonly=True, aggregator='avg')
    composite = fields.Float('Nilai Gabungan', readonly=True, aggregator='avg')
    has_percentiles = fields.Boolean(readonly=True)
    median_seconds = fields.Integer('Median (detik)', readonly=True, aggregator=None)
    p90_seconds = fields.Integer('P90 (detik)', readonly=True, aggregator=None)
    output_seconds = fields.Integer('Output Berbobot (detik)', readonly=True)
    capacity_seconds = fields.Integer('Kapasitas (detik)', readonly=True)
    elapsed_seconds = fields.Integer('Jam Kerja Proses (detik)', readonly=True)
    waiting_ratio = fields.Float('Rasio Menunggu', readonly=True, aggregator='avg')
    external_ratio = fields.Float('Rasio Menunggu Luar', readonly=True, aggregator='avg')
    approval_ratio = fields.Float('Rasio Menunggu Persetujuan', readonly=True, aggregator='avg')
    wpi = fields.Float('Indeks Beban', readonly=True, aggregator='avg')
    wpi_status = fields.Selection([('ok', 'Tersedia'), ('idle', 'Tanpa Beban dan Kapasitas'), ('no_capacity', 'Kapasitas Nol')], 'Keadaan Beban', readonly=True)
    primary_classification = fields.Selection(CLASS_LABELS, 'Klasifikasi', readonly=True, index=True)
    secondary_signals = fields.Char('Sinyal Lain', readonly=True)
    classification_reason = fields.Char('Alasan', readonly=True)
    classification_policy_version = fields.Char('Versi Aturan', readonly=True)
    raw = fields.Json(readonly=True)
    source_snapshot_id = fields.Many2one('clickerp.kpi.snapshot', 'Revisi Dari', readonly=True, ondelete='restrict')
    adjustment_id = fields.Many2one('clickerp.work.adjustment', 'Koreksi', readonly=True, ondelete='restrict')

    _target = models.UniqueIndex('(period_id, scope, COALESCE(employee_id, 0), COALESCE(department_id, 0), revision)', 'Hasil untuk sasaran ini sudah ada.')

    def init(self):
        lock_trigger(self.env.cr, self._table)

    @api.depends('period_id', 'employee_id', 'department_id', 'revision')
    def _compute_display_name(self):
        for rec in self:
            who = rec.employee_id.sudo().name or rec.department_id.sudo().name or rec.company_id.sudo().name
            rec.display_name = f'{who} · {rec.period_id.sudo().name}' + (f' (revisi {rec.revision})' if rec.revision else '')

    @api.model
    def _latest(self, domain):
        """Revisi terbaru per sasaran; yang lama tetap tersimpan."""
        out, seen = self.browse(), set()
        for rec in self.search(domain, order='date_from desc, revision desc, id desc'):
            key = (rec.period_id.id, rec.scope, rec.employee_id.id, rec.department_id.id)
            if key not in seen:
                seen.add(key)
                out |= rec
        return out

    def _value(self, name):
        return self[name] if self and self[f'has_{name}'] else None

    def action_correct(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ajukan Koreksi Hasil'), 'res_model': 'clickerp.work.adjustment', 'view_mode': 'form', 'target': 'new',
                'context': {'default_snapshot_id': self.id, 'default_kind': 'snapshot'}}


class ProcessSnapshot(models.Model):
    _name = 'clickerp.process.snapshot'
    _description = 'Hasil Proses'
    _inherit = ['clickerp.kpi.locked.mixin']
    _order = 'date_from desc, process_id'
    _rec_name = 'process_id'

    period_id = fields.Many2one('clickerp.kpi.period', 'Periode', required=True, readonly=True, index=True, ondelete='restrict')
    date_from = fields.Date('Mulai', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True)
    process_id = fields.Many2one('clickerp.work.process', 'Proses', required=True, readonly=True, ondelete='restrict')
    department_id = fields.Many2one('hr.department', 'Departemen', readonly=True, ondelete='restrict')
    done_count = fields.Integer('Selesai', readonly=True)
    late_count = fields.Integer('Pelaksana Terlambat', readonly=True)
    process_late_count = fields.Integer('Proses Terlambat', readonly=True)
    reopen_count = fields.Integer('Dibuka Lagi', readonly=True)
    rework_count = fields.Integer('Dikerjakan Ulang', readonly=True)
    rejection_count = fields.Integer('Ditolak', readonly=True)
    elapsed_seconds = fields.Integer('Jam Kerja (detik)', readonly=True)
    active_seconds = fields.Integer('Aktif (detik)', readonly=True)
    external_seconds = fields.Integer('Menunggu Luar (detik)', readonly=True)
    approval_seconds = fields.Integer('Menunggu Persetujuan (detik)', readonly=True)
    handoff_seconds = fields.Integer('Menunggu Bagian Lain (detik)', readonly=True)
    system_seconds = fields.Integer('Menunggu Sistem (detik)', readonly=True)
    has_percentiles = fields.Boolean(readonly=True)
    median_seconds = fields.Integer('Median (detik)', readonly=True, aggregator=None)
    p90_seconds = fields.Integer('P90 (detik)', readonly=True, aggregator=None)
    causes = fields.Json(readonly=True)

    _target = models.UniqueIndex('(period_id, process_id, COALESCE(department_id, 0))', 'Hasil proses ini sudah ada.')

    def init(self):
        lock_trigger(self.env.cr, self._table)


class ApprovalSnapshot(models.Model):
    _name = 'clickerp.approval.snapshot'
    _description = 'Hasil Persetujuan'
    _inherit = ['clickerp.kpi.locked.mixin']
    _order = 'date_from desc, user_id'
    _rec_name = 'user_id'

    period_id = fields.Many2one('clickerp.kpi.period', 'Periode', required=True, readonly=True, index=True, ondelete='restrict')
    date_from = fields.Date('Mulai', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True)
    user_id = fields.Many2one('res.users', 'Penyetuju', required=True, readonly=True, index=True, ondelete='restrict')
    decided_count = fields.Integer('Diputuskan', readonly=True)
    pending_count = fields.Integer('Menunggu', readonly=True)
    late_count = fields.Integer('Lewat Target', readonly=True)
    delegated_count = fields.Integer('Didelegasikan', readonly=True)
    has_percentiles = fields.Boolean(readonly=True)
    median_seconds = fields.Integer('Median (detik)', readonly=True, aggregator=None)
    p90_seconds = fields.Integer('P90 (detik)', readonly=True, aggregator=None)

    _target = models.Constraint('unique(period_id, user_id)', 'Hasil penyetuju ini sudah ada.')

    def init(self):
        lock_trigger(self.env.cr, self._table)


class WorkScorecard(models.AbstractModel):
    _name = 'clickerp.work.scorecard'
    _description = 'Layanan Hasil Kinerja'

    # ------------------------------------------------------------------ bahan
    @api.model
    def _facts(self, company, start, end):
        """Pekerjaan yang masuk periode: selesai di dalamnya, atau melewati target di dalamnya. Yang batal dan yang dikecualikan tidak ikut."""
        Instance = self.env['clickerp.sla.instance'].sudo()
        base = [('company_id', '=', company.id), ('eligible', '=', True), ('phase', '!=', 'cancelled')]
        done = Instance.search([*base, ('phase', '=', 'done'), ('done_at', '>=', start), ('done_at', '<', end)])
        late = Instance.search([*base, ('breached', '=', True), ('breached_at', '>=', start), ('breached_at', '<', end)])
        shares = defaultdict(lambda: defaultdict(int))
        for instance, user, active in self.env['clickerp.sla.interval'].sudo()._read_group(
                [('instance_id', 'in', (done | late).ids), ('kind', '=', 'hold')], ['instance_id', 'user_id'], ['active_seconds:sum']):
            shares[instance.id][user.id] += active or 0
        facts = []
        for instance in done | late:
            total = sum(shares[instance.id].values())
            for user_id, active in shares[instance.id].items():
                share = active / total if total else float(user_id == instance.credited_user_id.id)
                if share > 0:
                    facts.append({'instance': instance, 'user': user_id, 'share': share, 'active': active, 'done': instance in done, 'late': instance in late,
                                  'fast': instance in done and not instance.breached})
        return facts

    @api.model
    def _measure(self, facts, capacity, version, targets, extra=None):
        """Angka dari kumpulan fakta. Komponen tanpa data bernilai None."""
        done = [f for f in facts if f['done']]
        shares = sum(f['share'] for f in done)
        output = sum(f['instance'].effort_seconds * f['share'] for f in done)
        elapsed = sum(f['instance'].elapsed_seconds * f['share'] for f in done)

        def waiting(name):
            return scoring.ratio(sum(f['instance'][name] * f['share'] for f in done), elapsed)

        def rate(test, among=done):
            total = sum(f['share'] for f in among)
            return scoring.ratio(sum(f['share'] for f in among if test(f['instance'])), total)

        checked = [f for f in done if f['instance'].validation != 'na']
        rates = {'reopen_rate': rate(lambda i: i.reopen_count), 'rework_rate': rate(lambda i: i.rework_count), 'rejection_rate': rate(lambda i: i.rejection_count),
                 'validated_rate': rate(lambda i: i.validation == 'valid', checked), 'omni_resolution_rate': None, **(extra or {})}
        speed = scoring.speed([(f['fast'], f['share']) for f in facts if f['fast'] or f['late']])
        score, raw = scoring.throughput(output, capacity, targets['utilization'] / 100) if done or facts else (None, None)
        lines = [{'code': line.metric, 'weight': line.weight, 'rate': rates[line.metric], 'score': scoring.quality_line(rates[line.metric], line.direction, line.limit / 100)}
                 for line in version.quality_line_ids]
        quality, quality_missing = scoring.quality(lines) if done else (None, [line['code'] for line in lines])
        durations = stats.summary([f['active'] for f in done], version.min_sample or 5)
        return {'sample': len({f['instance'].id for f in facts}), 'done': len({f['instance'].id for f in done}), 'late': len({f['instance'].id for f in facts if f['late']}),
                'shares': shares, 'speed': speed, 'throughput': score, 'throughput_raw': raw, 'quality': quality, 'quality_lines': lines, 'quality_missing': quality_missing,
                'output': round(output), 'elapsed': round(elapsed), 'waiting_ratio': waiting('waiting_seconds'), 'external_ratio': waiting('external_seconds'),
                'approval_ratio': waiting('approval_seconds'), 'durations': durations}

    @api.model
    def _version_in(self, employee, period):
        """Aturan yang berlaku pada awal periode; bila belum ada, yang pertama berlaku di dalamnya. Perubahan di tengah periode tidak berlaku mundur."""
        profile = self.env['clickerp.kpi.profile']._profile_for(employee.sudo(), period.date_from)
        version = profile._version_at(period.date_from)
        if not version:
            version = profile.version_ids.filtered(lambda v: v.state in ('active', 'retired') and v.date_from and v.date_from <= period.date_to).sorted('date_from')[:1]
        return version

    @api.model
    def _targets(self, employee, period, version, department=None):
        Target = self.env['clickerp.kpi.target']
        defaults = {'speed': version.speed_target, 'quality': 0, 'utilization': version.utilization_target, 'composite': 0}
        return {name: Target._value_for(name, employee, period.date_from, default, department) for name, default in defaults.items()}

    def _values(self, facts, capacity, evidence, version, targets, pressure, extra=None, notes=None):
        data = self._measure(facts, capacity, version, targets, extra)
        weights = {'speed': version.speed_weight, 'throughput': version.throughput_weight, 'quality': version.quality_weight}
        components = {name: data[name] for name in COMPONENTS}
        enough = data['sample'] >= version.min_sample
        composite, used, missing = scoring.composite(components, weights, version.missing_rule)
        if not enough:
            composite = None
        wpi, wpi_status = pressure
        limits = {'min_sample': version.min_sample, 'wpi': version.overload_threshold, 'speed': targets['speed'], 'waiting': version.waiting_threshold / 100}
        primary, secondary, reason = scoring.classify({'sample': data['sample'], 'wpi': wpi, 'wpi_status': wpi_status, 'speed': data['speed'], 'waiting_ratio': data['waiting_ratio']},
                                                      limits, version._order_list())
        durations = data['durations']
        ids = sorted({f['instance'].id for f in facts})
        return {
            'profile_version_id': version.id, 'computed_at': self.env['clickerp.work.hours']._now(), 'sample': data['sample'], 'done_count': data['done'], 'late_count': data['late'],
            **{f'has_{name}': components[name] is not None for name in COMPONENTS}, **{name: components[name] or 0 for name in COMPONENTS}, 'throughput_raw': data['throughput_raw'] or 0,
            'has_composite': composite is not None, 'composite': composite or 0, 'has_percentiles': durations['sufficient'], 'median_seconds': durations['median'] or 0, 'p90_seconds': durations['p90'] or 0,
            'output_seconds': data['output'], 'capacity_seconds': capacity, 'elapsed_seconds': data['elapsed'],
            'waiting_ratio': data['waiting_ratio'] or 0, 'external_ratio': data['external_ratio'] or 0, 'approval_ratio': data['approval_ratio'] or 0,
            'wpi': wpi or 0, 'wpi_status': wpi_status, 'primary_classification': primary, 'secondary_signals': ','.join(secondary), 'classification_reason': reason,
            'classification_policy_version': version.display_name,
            'raw': {'instances': ids, 'components': components, 'throughput_raw': data['throughput_raw'], 'quality_lines': data['quality_lines'], 'quality_missing': data['quality_missing'],
                    'waiting': {k: data[k] for k in ('waiting_ratio', 'external_ratio', 'approval_ratio')}, 'capacity': evidence, 'weights': weights, 'weights_used': used, 'missing': missing,
                    'missing_rule': version.missing_rule, 'targets': targets, 'limits': limits, 'enough_sample': enough, 'notes': notes or [],
                    'policy_versions': sorted({f['instance'].policy_version_id.id for f in facts})}}

    # ------------------------------------------------------------------ penghitungan
    @api.model
    def _aggregate(self, period):
        """Hitung ulang semua hasil satu periode terbuka. Hasil terkunci tidak pernah disentuh."""
        if period.state == 'locked':
            raise UserError(self.env._('Periode terkunci tidak dapat dihitung ulang.'))
        period, company = internal(period.sudo()), period.sudo().company_id
        self = internal(self.sudo().with_company(company))
        now = self.env['clickerp.work.hours']._now()
        start, end = period._bounds()
        self.env['clickerp.sla.lifecycle'].recalculate(self.env['clickerp.sla.instance'].search([('company_id', '=', company.id), ('is_open', '=', True)]), min(now, max(end, now)))
        facts = self._facts(company, start, end)
        by_user = defaultdict(list)
        for fact in facts:
            by_user[fact['user']].append(fact)
        employees = self.env['hr.employee'].with_context(active_test=False).search([('company_id', '=', company.id), ('user_id', '!=', False)])
        employees = employees.filtered(lambda e: e.active or by_user.get(e.user_id.id))
        seen, results, omni = set(), {}, self.env['clickerp.omni.agent.metric']._rates(company, period)
        for employee in employees:
            version = self._version_in(employee, period)
            if not version or employee.user_id.id in seen:
                continue
            seen.add(employee.user_id.id)
            capacity, evidence = self.env['clickerp.work.capacity.service']._available(employee, start, min(end, max(now, start)))
            pressure = self.env['clickerp.work.capacity.service']._pressure(employee, now)
            mine = [f for f in by_user.get(employee.user_id.id, []) if not version.process_ids or f['instance'].process_id in version.process_ids]
            results[employee] = {'facts': mine, 'capacity': capacity, 'pressure': pressure, 'version': version}
            vals = self._values(mine, capacity, evidence, version, self._targets(employee, period, version), (pressure['wpi'], pressure['wpi_status']),
                                {'omni_resolution_rate': omni.get(employee.user_id.id)})
            self._store(period, {'scope': 'employee', 'employee_id': employee.id, 'user_id': employee.user_id.id, 'department_id': employee.department_id.id}, vals)
        departments = self.env['hr.department']
        for employee in results:
            node = employee.department_id
            while node:
                departments |= node
                node = node.parent_id
        for department in departments:
            members = self.env['hr.department'].search([('id', 'child_of', department.id)])
            self._store_group(period, {'scope': 'department', 'department_id': department.id}, {e: r for e, r in results.items() if e.department_id in members})
        if results:
            self._store_group(period, {'scope': 'company'}, results)
        self._aggregate_processes(period, company, start, end)
        self._aggregate_approvals(period, company, start, end)
        period.write({'aggregated_at': now})

    def _store_group(self, period, target, results):
        """Gabungan memakai aturan yang paling banyak dipakai anggotanya, dan aturan itu dicatat di hasilnya."""
        if not results:
            return
        version = Counter(r['version'] for r in results.values()).most_common(1)[0][0]
        capacity = sum(r['capacity'] for r in results.values())
        pressure = scoring.pressure(sum(r['pressure']['load'] for r in results.values()), sum(r['pressure']['capacity'] for r in results.values()))
        facts = [f for r in results.values() for f in r['facts']]
        targets = self._targets(self.env['hr.employee'], period, version, self.env['hr.department'].browse(target.get('department_id') or []))
        self._store(period, target, self._values(facts, capacity, {'available': capacity, 'employees': len(results)}, version, targets, pressure))

    def _store(self, period, target, vals):
        Snapshot = internal(self.env['clickerp.kpi.snapshot'].sudo())
        existing = Snapshot.search([('period_id', '=', period.id), ('scope', '=', target['scope']), ('employee_id', '=', target.get('employee_id', False)), ('revision', '=', 0),
                                    *([] if target['scope'] == 'employee' else [('department_id', '=', target.get('department_id', False))])], limit=1)
        vals = {**target, **vals, 'company_id': period.company_id.id, 'date_from': period.date_from}
        existing.write(vals) if existing else Snapshot.create({'period_id': period.id, **vals})

    def _upsert(self, model, period, keys, rows):
        """Ganti hasil terbuka periode ini dengan yang baru dihitung."""
        Model = internal(self.env[model].sudo())
        old = {tuple(r[k].id for k in keys): r for r in Model.search([('period_id', '=', period.id)])}
        for key, vals in rows.items():
            current = old.pop(key, None)
            vals = {**vals, **dict(zip(keys, key)), 'company_id': period.company_id.id, 'date_from': period.date_from}
            current.write(vals) if current else Model.create({'period_id': period.id, **vals})
        for leftover in old.values():
            leftover.unlink()

    def _aggregate_processes(self, period, company, start, end):
        groups = defaultdict(lambda: self.env['clickerp.sla.instance'])
        for instance in self.env['clickerp.sla.instance'].sudo().search([('company_id', '=', company.id), ('eligible', '=', True), ('phase', '=', 'done'), ('done_at', '>=', start), ('done_at', '<', end)]):
            groups[(instance.process_id.id, instance.department_id.id)] |= instance
        rows = {}
        for key, items in groups.items():
            summary = stats.summary(items.mapped('elapsed_seconds'))
            rows[key] = {'done_count': len(items), 'late_count': len(items.filtered('breached')), 'process_late_count': len(items.filtered('process_late')),
                         **{f: sum(items.mapped(f)) for f in ('reopen_count', 'rework_count', 'rejection_count', 'elapsed_seconds', 'active_seconds', *[f'{k}_seconds' for k in WAITS])},
                         'has_percentiles': summary['sufficient'], 'median_seconds': summary['median'] or 0, 'p90_seconds': summary['p90'] or 0,
                         'causes': {code: count for code, _label in CAUSES if (count := len(items.filtered(lambda i, c=code: i.delay_cause == c)))}}
        self._upsert('clickerp.process.snapshot', period, ['process_id', 'department_id'], rows)

    def _aggregate_approvals(self, period, company, start, end):
        groups = defaultdict(lambda: self.env['clickerp.sla.instance'])
        base = [('company_id', '=', company.id), ('process_code', '=', 'approval'), ('credited_user_id', '!=', False), ('eligible', '=', True)]
        for instance in self.env['clickerp.sla.instance'].sudo().search([*base, '|', ('is_open', '=', True), '&', ('phase', '=', 'done'), '&', ('done_at', '>=', start), ('done_at', '<', end)]):
            groups[(instance.credited_user_id.id,)] |= instance
        rows = {}
        for key, items in groups.items():
            decided = items.filtered(lambda i: i.phase == 'done')
            summary = stats.summary(decided.mapped('active_seconds'))
            rows[key] = {'decided_count': len(decided), 'pending_count': len(items - decided), 'late_count': len(items.filtered('breached')), 'delegated_count': len(items.filtered('delegated')),
                         'has_percentiles': summary['sufficient'], 'median_seconds': summary['median'] or 0, 'p90_seconds': summary['p90'] or 0}
        self._upsert('clickerp.approval.snapshot', period, ['user_id'], rows)
