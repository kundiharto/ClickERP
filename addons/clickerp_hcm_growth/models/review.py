"""Penilaian berbobot di atas penilaian yang sudah ada. Data yang kurang disebut kurang; tidak pernah dijadikan nol, dan nilai akhirnya ditahan."""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import format_date

from odoo.addons.clickerp_appraisals.models.appraisal import APPRAISER_FIELDS, EMPLOYEE_FIELDS

SOURCES = [('kpi_composite', 'Kinerja: nilai gabungan'), ('kpi_speed', 'Kinerja: kecepatan'), ('kpi_throughput', 'Kinerja: produktivitas'), ('kpi_quality', 'Kinerja: kualitas'),
           ('goals', 'Sasaran yang tercapai'), ('behavior', 'Perilaku dan kemampuan (dinilai atasan)')]
RATINGS = [('1', '1 · Jauh di bawah harapan'), ('2', '2 · Di bawah harapan'), ('3', '3 · Sesuai harapan'), ('4', '4 · Di atas harapan'), ('5', '5 · Jauh di atas harapan')]
STATUS = [('available', 'Tersedia'), ('incomplete', 'Belum Dinilai'), ('insufficient_sample', 'Contoh Terlalu Sedikit'), ('unavailable', 'Belum Ada Data')]
HIDDEN = ('hcm_score', 'hcm_final', 'hcm_calibrated_score', 'hcm_calibration_reason')
LINE_HIDDEN = ('rating', 'note', 'result', 'contribution')
APPRAISER_FIELDS.add('hcm_line_ids')
EMPLOYEE_FIELDS.add('hcm_line_ids')


def percent(value):
    return f'{value:.0f}'


class AppraisalTemplate(models.Model):
    _inherit = 'hr.appraisal.template'

    hcm_indicator_ids = fields.One2many('hcm.review.indicator', 'template_id', 'Indikator Berbobot', copy=True)
    hcm_total = fields.Float('Jumlah Bobot', compute='_compute_hcm_total')

    @api.depends('hcm_indicator_ids.weight')
    def _compute_hcm_total(self):
        for template in self:
            template.hcm_total = sum(template.hcm_indicator_ids.mapped('weight'))

    @api.constrains('hcm_indicator_ids')
    def _check_hcm_total(self):
        for template in self.filtered('hcm_indicator_ids'):
            if round(template.hcm_total, 2) != 100:
                raise ValidationError(self.env._('Bobot indikator harus berjumlah 100%%. Sekarang %g%%.', template.hcm_total))


class HcmReviewIndicator(models.Model):
    _name = 'hcm.review.indicator'
    _description = 'Indikator Penilaian'
    _order = 'sequence, id'

    template_id = fields.Many2one('hr.appraisal.template', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char('Indikator', required=True)
    source = fields.Selection(SOURCES, 'Datanya dari', default='behavior', required=True)
    weight = fields.Float('Bobot (%)', required=True)
    target = fields.Float('Target', default=100, help='Untuk sumber otomatis. Tercapai penuh berarti nilainya 100.')
    mandatory = fields.Boolean('Wajib Ada Datanya', default=True, help='Bila datanya kurang, nilai akhir ditahan. Yang tidak wajib dilewati dan bobotnya dibagi ke yang lain.')
    min_sample = fields.Integer('Contoh Paling Sedikit', default=5)
    guidance = fields.Char('Penjelasan')

    _numbers = models.Constraint('CHECK(weight > 0 AND weight <= 100 AND target > 0 AND min_sample >= 0)', 'Bobot 1 sampai 100, dan targetnya lebih dari 0.')

    @api.onchange('source')
    def _onchange_source(self):
        if self.source and not self.name:
            self.name = dict(self._fields['source']._description_selection(self.env))[self.source]


class HrAppraisal(models.Model):
    _inherit = 'hr.appraisal'

    hcm_from = fields.Date('Periode Mulai', copy=False)
    hcm_to = fields.Date('Periode Sampai', copy=False)
    hcm_line_ids = fields.One2many('hcm.review.line', 'appraisal_id', 'Nilai Berbobot', copy=False)
    hcm_score = fields.Float('Nilai', compute='_compute_hcm_score', store=True, aggregator='avg', digits=(5, 1))
    hcm_status = fields.Selection([('none', 'Tanpa Bobot'), ('insufficient', 'Data Belum Cukup'), ('complete', 'Lengkap')], 'Keadaan Nilai', compute='_compute_hcm_score', store=True)
    hcm_missing = fields.Char('Yang Belum Ada', compute='_compute_hcm_score', store=True)
    hcm_calibrated = fields.Boolean('Sudah Disesuaikan', readonly=True, copy=False)
    hcm_final = fields.Float('Nilai Akhir', compute='_compute_hcm_final', store=True, aggregator='avg', digits=(5, 1))
    hcm_calibrated_score = fields.Float('Nilai Sesudah Kalibrasi', readonly=True, copy=False, digits=(5, 1))
    hcm_calibration_reason = fields.Char('Alasan Kalibrasi', readonly=True, copy=False)
    hcm_calibrated_by_id = fields.Many2one('res.users', 'Disesuaikan Oleh', readonly=True, copy=False)
    hcm_can_calibrate = fields.Boolean(compute='_compute_hcm_can_calibrate')

    @api.depends('hcm_line_ids.result', 'hcm_line_ids.status', 'hcm_line_ids.weight', 'hcm_line_ids.mandatory')
    def _compute_hcm_score(self):
        for record in self:
            lines = record.hcm_line_ids
            ready = lines.filtered(lambda l: l.status == 'available')
            missing = lines.filtered(lambda l: l.mandatory) - ready
            weight = sum(ready.mapped('weight'))
            record.hcm_missing = ', '.join(missing.mapped('name')) or False
            record.hcm_status = 'none' if not lines else 'insufficient' if missing or not weight else 'complete'
            record.hcm_score = sum(l.result * l.weight for l in ready) / weight if record.hcm_status == 'complete' else 0.0

    @api.depends('hcm_score', 'hcm_calibrated', 'hcm_calibrated_score')
    def _compute_hcm_final(self):
        for record in self:
            record.hcm_final = record.hcm_calibrated_score if record.hcm_calibrated else record.hcm_score

    @api.depends_context('uid')
    @api.depends('state', 'hcm_status')
    def _compute_hcm_can_calibrate(self):
        for record in self:
            record.hcm_can_calibrate = record.state == 'pending' and record.hcm_status == 'complete' and record.sudo().employee_id.user_id != self.env.user \
                and self.env['hcm.policy']._can('calibrate_review', record.company_id)

    def write(self, vals):
        if not self.env.su and any(name.startswith(('hcm_calibra', 'hcm_score', 'hcm_status', 'hcm_final')) for name in vals):
            raise UserError(self.env._('Nilai akhir berubah lewat tombolnya.'))
        return super().write(vals)

    def _hcm_hidden(self):
        """Karyawan melihat nilainya setelah penilai membagikannya atau penilaiannya selesai."""
        return not self.env.su and self._viewer_role() == 'employee' and self.state != 'done' and not self.manager_feedback_published

    def _read_format(self, fnames, load='_classic_read'):
        rows = super()._read_format(fnames, load)
        records = {a.id: a for a in self}
        for row in rows:
            record = records.get(row.get('id'))
            if record and any(name in row for name in HIDDEN) and record._hcm_hidden():
                row.update({name: False for name in HIDDEN if name in row})
        return rows

    # ------------------------------------------------------------------ mengisi
    def action_confirm(self):
        drafts = self.filtered(lambda a: a.state == 'draft')
        result = super().action_confirm()
        drafts._hcm_prepare()
        return result

    def action_done(self):
        self.filtered(lambda a: a.state != 'done')._hcm_prepare()
        return super().action_done()

    def action_reset(self):
        result = super().action_reset()
        for record in self.filtered(lambda a: a.state == 'draft').sudo():
            record.hcm_line_ids.unlink()
            record.write({'hcm_calibrated': False, 'hcm_calibrated_score': 0, 'hcm_calibration_reason': False, 'hcm_calibrated_by_id': False})
        return result

    def action_hcm_refresh(self):
        self.check_access('read')
        if any(a.state == 'done' for a in self):
            raise UserError(self.env._('Penilaian yang sudah selesai tidak dihitung ulang.'))
        if any(a._viewer_role() not in ('officer', 'appraiser') for a in self):
            raise AccessError(self.env._('Angkanya diperbarui penilai atau bagian SDM.'))
        self._hcm_prepare()
        return True

    def _hcm_prepare(self):
        """Menyalin indikator dari templat sekali, lalu membaca angkanya lagi. Nilai yang diisi orang tidak ditimpa."""
        for record in self.sudo():
            if not record.hcm_line_ids and record.template_id.hcm_indicator_ids:
                last = self.sudo().search([('employee_id', '=', record.employee_id.id), ('state', '=', 'done'), ('id', '!=', record.id), ('hcm_to', '!=', False)], order='hcm_to desc', limit=1)
                today = fields.Date.context_today(record)
                end = record.hcm_to or min(record.date_close or today, today)
                start = record.hcm_from or (last.hcm_to + relativedelta(days=1) if last and last.hcm_to < end else end - relativedelta(years=1, days=-1))
                record.write({'hcm_from': start, 'hcm_to': end, 'hcm_line_ids': [(0, 0, {
                    'sequence': i.sequence, 'name': i.name, 'source': i.source, 'weight': i.weight, 'target': i.target, 'mandatory': i.mandatory, 'min_sample': i.min_sample, 'guidance': i.guidance})
                    for i in record.template_id.hcm_indicator_ids]})
            record.hcm_line_ids._measure()

    def action_hcm_calibrate(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Sesuaikan Nilai'), 'res_model': 'hcm.review.calibrate', 'view_mode': 'form', 'target': 'new',
                'context': {'default_appraisal_id': self.id, 'default_score': self.hcm_final}}

    def action_hcm_training(self):
        self.ensure_one()
        weak = self.hcm_line_ids.filtered(lambda l: l.status == 'available').sorted('result')[:1]
        return {'type': 'ir.actions.act_window', 'name': self.env._('Rencana Pelatihan'), 'res_model': 'hcm.training', 'view_mode': 'form', 'target': 'current',
                'context': {'default_member_ids': [(0, 0, {'employee_id': self.employee_id.id})], 'default_reason': 'kpi',
                            'default_name': self.env._('Tingkatkan %s', weak.name) if weak else self.env._('Pengembangan %s', self.employee_id.name)}}


class HcmReviewLine(models.Model):
    _name = 'hcm.review.line'
    _description = 'Nilai Indikator'
    _order = 'sequence, id'

    appraisal_id = fields.Many2one('hr.appraisal', required=True, ondelete='cascade', index=True)
    employee_id = fields.Many2one(related='appraisal_id.employee_id', store=True, index=True)
    company_id = fields.Many2one(related='appraisal_id.company_id', store=True, index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char('Indikator', required=True, readonly=True)
    source = fields.Selection(SOURCES, 'Datanya dari', required=True, readonly=True)
    weight = fields.Float('Bobot (%)', readonly=True)
    target = fields.Float('Target', readonly=True)
    mandatory = fields.Boolean('Wajib', readonly=True)
    min_sample = fields.Integer(readonly=True)
    guidance = fields.Char('Penjelasan', readonly=True)
    actual = fields.Float('Hasil', readonly=True, digits=(16, 1))
    sample = fields.Integer('Jumlah Contoh', readonly=True)
    self_rating = fields.Selection(RATINGS, 'Menurut Karyawan')
    rating = fields.Selection(RATINGS, 'Menurut Penilai')
    note = fields.Char('Contoh Nyata', help='Tulis kejadiannya, bukan kesannya.')
    measured = fields.Selection(STATUS, readonly=True, default='incomplete')
    evidence = fields.Char('Bukti', readonly=True)
    formula = fields.Char('Cara Menghitung', readonly=True)
    result = fields.Float('Nilai', compute='_compute_result', store=True, digits=(5, 1), aggregator='avg')
    contribution = fields.Float('Sumbangan', compute='_compute_result', store=True, digits=(5, 1), aggregator=None)
    status = fields.Selection(STATUS, 'Data', compute='_compute_result', store=True)

    @api.depends('source', 'rating', 'measured', 'actual', 'target', 'weight')
    def _compute_result(self):
        for line in self:
            if line.source == 'behavior':
                line.status = 'available' if line.rating else 'incomplete'
                line.result = int(line.rating or 0) * 20.0
            else:
                line.status = line.measured
                line.result = min(100.0 * line.actual / line.target, 100.0) if line.measured == 'available' and line.target else 0.0
            line.contribution = line.result * line.weight / 100

    def write(self, vals):
        if not self.env.su:
            for line in self:
                record = line.appraisal_id
                role = record._viewer_role()
                allowed = {'self_rating'} if role == 'employee' else {'rating', 'note'} if role in ('officer', 'appraiser') else set()
                if record.state != 'pending' or set(vals) - allowed or line.source != 'behavior':
                    raise UserError(self.env._('Bagian ini tidak bisa Anda ubah. Karyawan mengisi penilaian dirinya, penilai mengisi nilainya, dan angka otomatis berasal dari catatan kerja.'))
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise UserError(self.env._('Indikator disalin dari templat penilaian.'))
        return super().create(vals_list)

    @api.ondelete(at_uninstall=False)
    def _unlink_system(self):
        if not self.env.su:
            raise UserError(self.env._('Indikator tidak bisa dihapus dari penilaian yang sudah berjalan.'))

    def _read_format(self, fnames, load='_classic_read'):
        rows = super()._read_format(fnames, load)
        records = {line.id: line for line in self}
        for row in rows:
            line = records.get(row.get('id'))
            if line and any(name in row for name in LINE_HIDDEN) and line.appraisal_id._hcm_hidden():
                row.update({name: False for name in LINE_HIDDEN if name in row})
        return rows

    # ------------------------------------------------------------------ membaca angka
    def _measure(self):
        for line in self.filtered(lambda l: l.source != 'behavior'):
            record = line.appraisal_id
            data = line._read_source(record.employee_id, record.hcm_from, record.hcm_to)
            status = data.get('status') or ('unavailable' if data.get('actual') is None else 'insufficient_sample' if data.get('sample', 0) < line.min_sample else 'available')
            line.sudo().write({'actual': data.get('actual') or 0.0, 'sample': data.get('sample', 0), 'measured': status, 'evidence': data.get('evidence') or False, 'formula': data.get('formula') or False})

    def _read_source(self, employee, first, last):
        """{actual, sample, evidence, formula}. Modul lain menambah sumbernya lewat super()."""
        self.ensure_one()
        if self.source == 'goals':
            return self._read_goals(employee, first, last)
        return self._read_kpi(employee, first, last) if (self.source or '').startswith('kpi_') else {'actual': None}

    def _read_kpi(self, employee, first, last):
        _, name = self.env._, self.source[4:]
        Snapshot = self.env['clickerp.kpi.snapshot'].sudo()
        found = Snapshot._latest([('employee_id', '=', employee.id), ('scope', '=', 'employee'), ('date_from', '>=', first), ('date_from', '<=', last)])
        used = found.filtered(lambda s: s[f'has_{name}'])
        if not used:
            return {'actual': None, 'evidence': _('Belum ada hasil kinerja pada periode ini.')}
        months = ', '.join(format_date(self.env, day, date_format='MMM yyyy') for day in sorted(set(used.mapped('date_from'))))
        waits = used.filtered('elapsed_seconds')
        parts = [_('%(count)s bulan: %(months)s', count=len(used), months=months)]
        if waits:
            mean = lambda field: 100 * sum(waits.mapped(field)) / len(waits)
            idle, outside, approval = mean('waiting_ratio'), mean('external_ratio'), mean('approval_ratio')
            parts.append(_('dikerjakan sendiri %(own)s%%, menunggu persetujuan %(approval)s%%, menunggu pihak luar %(outside)s%%, menunggu lainnya %(rest)s%%',
                           own=percent(100 - idle), approval=percent(approval), outside=percent(outside), rest=percent(max(idle - approval - outside, 0))))
        return {'actual': sum(used.mapped(name)) / len(used), 'sample': sum(used.mapped('sample')), 'evidence': '; '.join(parts),
                'formula': _('Rata-rata nilai bulanan. Waktu menunggu tidak mengurangi nilai pelaksananya.')}

    def _read_goals(self, employee, first, last):
        _ = self.env._
        goals = self.env['hr.appraisal.goal'].sudo().search([('employee_id', '=', employee.id), ('deadline', '>=', first), ('deadline', '<=', last)])
        if not goals:
            return {'actual': None, 'evidence': _('Tidak ada sasaran yang jatuh tempo pada periode ini.')}
        return {'actual': sum(g.progress_value for g in goals) / len(goals), 'sample': max(len(goals), self.min_sample), 'evidence': _('%s sasaran jatuh tempo pada periode ini', len(goals)),
                'formula': _('Rata-rata kemajuan sasaran.')}


class HcmReviewCalibrate(models.TransientModel):
    _name = 'hcm.review.calibrate'
    _description = 'Sesuaikan Nilai'

    appraisal_id = fields.Many2one('hr.appraisal', required=True, readonly=True)
    before = fields.Float('Nilai Sekarang', related='appraisal_id.hcm_score')
    score = fields.Float('Nilai Sesudahnya', required=True)
    reason = fields.Char('Alasan', required=True)

    def action_apply(self):
        self.ensure_one()
        record = self.appraisal_id
        record.check_access('read')
        if not record.hcm_can_calibrate:
            raise UserError(self.env._('Nilai ini tidak bisa Anda sesuaikan. Datanya harus lengkap, penilaiannya masih berjalan, dan bukan penilaian Anda sendiri.'))
        if not 0 <= self.score <= 100:
            raise UserError(self.env._('Nilai antara 0 dan 100.'))
        record.sudo().write({'hcm_calibrated': True, 'hcm_calibrated_score': self.score, 'hcm_calibration_reason': self.reason, 'hcm_calibrated_by_id': self.env.uid})
        return {'type': 'ir.actions.act_window_close'}
