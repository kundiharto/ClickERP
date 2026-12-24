"""Pembaca proses. Status tetap milik dokumennya; di sini hanya dibaca, dibandingkan dengan definisi proses, dan dicatat kapan berpindah."""
from statistics import median

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from ..lib import registry
from ..lib.guard import is_system, system

SAMPLE = 20         # contoh minimum sebelum menyebut sesuatu "tidak biasa"


class Transition(models.Model):
    _name = 'clickerp.insight.transition'
    _description = 'Perpindahan Tahap'
    _order = 'at desc, id desc'

    process = fields.Char('Proses', required=True, readonly=True, index=True)
    res_model = fields.Char('Model', required=True, readonly=True)
    res_id = fields.Many2oneReference('Dokumen', model_field='res_model', required=True, readonly=True)
    before = fields.Char('Dari', readonly=True)
    after = fields.Char('Ke', required=True, readonly=True)
    at = fields.Datetime('Waktu', required=True, readonly=True)
    seconds = fields.Integer('Lama di Tahap Sebelumnya (detik)', readonly=True)
    user_id = fields.Many2one('res.users', 'Oleh', readonly=True, ondelete='set null')
    exact = fields.Boolean('Tercatat Saat Terjadi', readonly=True, help='Mati berarti baru diketahui saat pemeriksaan berkala, jadi tahap di antaranya mungkin tidak tercatat.')
    legal = fields.Boolean('Urutan Sah', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True, index=True)

    _document = models.Index('(res_model, res_id, at DESC)')
    _stage = models.Index('(process, before)')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_system(self.env):
            raise AccessError(self.env._('Perpindahan tahap hanya dicatat oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        raise UserError(self.env._('Catatan perpindahan tahap tidak dapat diubah.'))


class ProcessService(models.AbstractModel):
    _name = 'clickerp.insight.process'
    _description = 'Layanan Proses'

    @api.model
    def _stage_of(self, process, record):
        stage = process.stage(record) if callable(process.stage) else record[process.stage]
        return stage if stage in process.stages else False

    @api.model
    def _note_move(self, record, before, after, at, user_id=False, exact=True):
        """Catat perpindahan tahap sekali. Tahap yang sama dengan catatan terakhir diabaikan."""
        process = registry.process_of(record._name)
        if not process or after not in process.stages or before == after:
            return
        Log = system(self.env['clickerp.insight.transition'].sudo())
        last = Log.search([('res_model', '=', record._name), ('res_id', '=', record.id)], limit=1)
        if last and last.after == after:
            return
        before = before or last.after or False
        source = process.stages.get(before)
        Log.create({'process': process.code, 'res_model': record._name, 'res_id': record.id, 'before': before, 'after': after, 'at': at, 'user_id': user_id or False, 'exact': exact,
                    'legal': not (exact and source) or after in source.next, 'seconds': max(0, int((at - last.at).total_seconds())) if last else 0,
                    'company_id': record.company_id.id if 'company_id' in record._fields else False})

    @api.model
    def _states(self, records):
        """{id: keadaan proses}. Semua angka berasal dari catatan perpindahan; bila belum ada, waktu ubah terakhir dipakai dan ditandai perkiraan."""
        memo = self.env.context.get('insight_memo')     # satu putaran evaluasi menanyakan keadaan yang sama untuk banyak fakta
        if memo is not None and (records._name, records._ids) in memo:
            return memo[records._name, records._ids]
        process, now, _ = registry.process_of(records._name), fields.Datetime.now(), self.env._
        logs = {}
        for log in self.env['clickerp.insight.transition'].sudo().search([('res_model', '=', records._name), ('res_id', 'in', records.ids)], order='at desc, id desc'):
            logs.setdefault(log.res_id, []).append(log)
        usual, out = {}, {}
        for rec in records.sudo():
            stage = self._stage_of(process, rec)
            spec, trail = process.stages.get(stage), logs.get(rec.id, [])
            known = trail[0].at if trail and trail[0].after == stage else None
            since = known or rec.write_date or rec.create_date or now
            days = max(0, (now - since).days)
            missing = [m for m in (check(rec) for check in spec.require) if m] if spec else []
            irregular = next((log for log in trail if not log.legal), None)
            if stage not in usual:
                usual[stage] = self._usual(process, stage)
            limit = usual[stage]
            stalled = bool(spec and spec.days and not spec.end and days >= spec.days)
            out[rec.id] = {
                'stage': stage or None, 'stage_days': days if spec else None, 'since': since, 'exact': bool(known),
                'since_note': _('sejak %s', self._day(since)) if known else _('perkiraan dari perubahan terakhir'),
                'stalled': stalled, 'stalled_note': _('batas wajar %s hari', spec.days) if spec and spec.days else '',
                'missing': len(missing), 'missing_note': '; '.join(missing), 'missing_list': missing,
                'irregular': bool(irregular), 'irregular_note': self._move_text(process, irregular) if irregular else '',
                'unusual': bool(limit and not spec.end and days > limit[0]), 'unusual_note': _('90%% dari %(n)s dokumen sebelumnya selesai dalam %(d)s hari', n=limit[1], d=round(limit[0], 1)) if limit else ''}
        if memo is not None:
            memo[records._name, records._ids] = out
        return out

    @api.model
    def _day(self, moment):
        return format_date(self.env, moment, lang_code='id_ID', date_format='d MMM y')

    @api.model
    def _move_text(self, process, log):
        name = {k: s.label for k, s in process.stages.items()}
        return self.env._('dari %(a)s langsung ke %(b)s pada %(d)s', a=name.get(log.before, log.before), b=name.get(log.after, log.after), d=self._day(log.at))

    @api.model
    def _usual(self, process, stage):
        """(persentil 90 lama tahap dalam hari, jumlah contoh), atau None bila contohnya belum cukup."""
        if not stage:
            return None
        self.env['clickerp.insight.transition'].flush_model()
        self.env.cr.execute("""SELECT percentile_cont(0.9) WITHIN GROUP (ORDER BY seconds), count(*) FROM clickerp_insight_transition
                               WHERE process = %s AND before = %s AND exact AND seconds > 0 AND at > (now() at time zone 'UTC') - interval '365 days'""", [process.code, stage])
        value, count = self.env.cr.fetchone()
        return (value / 86400, count) if count >= SAMPLE else None

    @api.model
    def _observe(self, records):
        """Catat tahap yang belum tercatat lewat peristiwa, misalnya dokumen lama atau perubahan dari proses lain."""
        process = registry.process_of(records._name)
        if not process or not records:
            return
        self.env['clickerp.insight.transition'].flush_model()
        self.env.cr.execute('SELECT DISTINCT ON (res_id) res_id, after FROM clickerp_insight_transition WHERE res_model = %s AND res_id = ANY(%s) ORDER BY res_id, at DESC, id DESC', [records._name, records.ids])
        last = dict(self.env.cr.fetchall())
        for rec in records.sudo():
            stage = self._stage_of(process, rec)
            if stage and last.get(rec.id) != stage:
                self._note_move(rec, last.get(rec.id), stage, rec.write_date or fields.Datetime.now(), exact=False)

    @api.model
    def _bottlenecks(self, process, records):
        """Dokumen berjalan per tahap: jumlah, median lama, dan yang mandek. `records` sudah disaring menurut hak penontonnya."""
        states, rows = self._states(records), {}
        for state in states.values():
            if state['stage'] and not process.stages[state['stage']].end:
                rows.setdefault(state['stage'], []).append(state)
        return [{'stage': key, 'label': process.stages[key].label, 'role': process.stages[key].role, 'count': len(group), 'days': median(s['stage_days'] for s in group),
                 'stalled': sum(s['stalled'] for s in group), 'limit': process.stages[key].days} for key, group in sorted(rows.items(), key=lambda kv: list(process.stages).index(kv[0]))]
