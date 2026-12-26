from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

KINDS = [('internal', 'Pelatihan Internal'), ('external', 'Pelatihan atau Sertifikasi Luar'), ('mentoring', 'Pendampingan'), ('reading', 'Panduan di Pusat Panduan')]
REASONS = [('skill', 'Keahlian yang Kurang'), ('kpi', 'Hasil Penilaian'), ('certificate', 'Sertifikat Segera Habis'), ('product', 'Produk Baru'), ('lost', 'Alasan Penawaran Kalah'), ('change', 'Perubahan Organisasi'),
           ('other', 'Lainnya')]


class HcmTraining(models.Model):
    _name = 'hcm.training'
    _description = 'Pelatihan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'state, date_start desc, id desc'

    name = fields.Char('Pelatihan', required=True, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    kind = fields.Selection(KINDS, 'Bentuk', default='internal', required=True, tracking=True)
    reason = fields.Selection(REASONS, 'Karena', default='other', required=True, tracking=True)
    why = fields.Char('Dasarnya', help='Angka atau kejadian yang membuat pelatihan ini diperlukan.')
    skill_id = fields.Many2one('hr.skill', 'Keahlian')
    skill_type_id = fields.Many2one(related='skill_id.skill_type_id')
    level_id = fields.Many2one('hr.skill.level', 'Tingkat yang Dituju', domain="[('skill_type_id', '=', skill_type_id)]")
    mentor_id = fields.Many2one('hr.employee', 'Pengajar atau Pendamping')
    provider = fields.Char('Penyelenggara')
    cost = fields.Monetary('Biaya', tracking=True)
    link = fields.Char('Tautan Materi', help='Misalnya alamat panduan di Pusat Panduan.')
    date_start = fields.Date('Mulai', tracking=True)
    date_end = fields.Date('Selesai', tracking=True)
    state = fields.Selection([('suggested', 'Usulan'), ('planned', 'Direncanakan'), ('done', 'Selesai'), ('cancelled', 'Dibatalkan')], 'Status', default='planned', required=True, readonly=True, tracking=True, index=True)
    member_ids = fields.One2many('hcm.training.member', 'training_id', 'Peserta', copy=True)
    member_count = fields.Integer('Jumlah Peserta', compute='_compute_member_count')
    step_ids = fields.One2many('hcm.training.step', 'training_id', 'Yang Dipelajari', copy=True)
    result_note = fields.Text('Evaluasi')
    key = fields.Char(readonly=True, copy=False)

    _key_once = models.UniqueIndex('(key) WHERE key IS NOT NULL', 'Usulan yang sama sudah ada.')
    _dates = models.Constraint('CHECK(date_end IS NULL OR date_start IS NULL OR date_end >= date_start)', 'Tanggal selesai tidak boleh sebelum mulai.')

    @api.depends('member_ids')
    def _compute_member_count(self):
        for training in self:
            training.member_count = len(training.member_ids)

    def write(self, vals):
        if not self.env.su and 'state' in vals:
            raise UserError(self.env._('Status pelatihan berubah lewat tombolnya.'))
        return super().write(vals)

    def action_plan(self):
        self.check_access('write')
        self.filtered(lambda t: t.state in ('suggested', 'cancelled')).sudo().state = 'planned'
        return True

    def action_cancel(self):
        self.check_access('write')
        self.filtered(lambda t: t.state != 'done').sudo().state = 'cancelled'
        return True

    def action_done(self):
        """Mencatat hasilnya di riwayat karyawan, lalu menaikkan tingkat keahlian yang lulus."""
        self.check_access('write')
        for training in self.filtered(lambda t: t.state == 'planned'):
            if not training.member_ids:
                raise UserError(self.env._('Isi pesertanya dulu.'))
            waiting = training.member_ids.filtered(lambda m: m.state == 'registered')
            if waiting:
                raise UserError(self.env._('Isi hasil untuk: %s.', ', '.join(waiting.employee_id.mapped('name'))))
            training.member_ids.sudo()._record_result()
            training.sudo().state = 'done'
        return True

    # ------------------------------------------------------------------ usulan
    @api.model
    def _propose(self, key, company, employees, **vals):
        """Satu alasan satu usulan, berapa kali pun diperiksa. Yang dibatalkan orang tidak diusulkan lagi."""
        if self.search_count([('key', '=', key)], limit=1):
            return self.browse()
        return self.create({'key': key, 'company_id': company.id, 'state': 'suggested', 'member_ids': [(0, 0, {'employee_id': e.id}) for e in employees], **vals})

    @api.model
    def _suggest(self, company):
        _, today, policy = self.env._, fields.Date.context_today(self), self.env['hcm.policy']._for(company)
        staff = [('employee_id.active', '=', True), ('employee_id.company_id', '=', company.id)]
        for row in self.env['hr.employee.skill'].search([*staff, ('valid_to', '>=', today), ('valid_to', '<=', today + timedelta(days=policy.certificate_days)), ('skill_type_id.is_certification', '=', True)]):
            self._propose(f'certificate:{row.id}', company, row.employee_id, name=_('Perbarui %s', row.skill_id.name), kind='external', reason='certificate', skill_id=row.skill_id.id, level_id=row.skill_level_id.id,
                          date_end=row.valid_to, why=_('Sertifikatnya berlaku sampai %s.', row.valid_to))
        holders = self.env['hr.skill']._hcm_holders(company)
        for skill in self.env['hr.skill'].search([('hcm_critical', '=', True)]):
            have = len(holders.get(skill, []))
            if have < skill.hcm_min_people:
                self._propose(f'skill:{company.id}:{skill.id}:{have}', company, [], name=_('Tambah orang yang menguasai %s', skill.name), reason='skill', skill_id=skill.id, mentor_id=holders[skill][:1].id if have else False,
                              why=_('Baru dikuasai %(have)s orang, sebaiknya %(need)s.', have=have, need=skill.hcm_min_people))
        for need in self.env['hr.job.skill'].search([('job_id.company_id', 'in', (company.id, False))]):
            if need.valid_to and need.valid_to < today:
                continue
            people = self.env['hr.employee'].search([('job_id', '=', need.job_id.id), ('company_id', '=', company.id)])
            short = people.filtered(lambda e: max((s.level_progress for s in e.employee_skill_ids if s.skill_id == need.skill_id and (not s.valid_to or s.valid_to >= today)), default=0) < need.level_progress)
            for person in short:
                self._propose(f'job:{person.id}:{need.skill_id.id}:{need.skill_level_id.id}', company, person, name=_('%(skill)s untuk %(who)s', skill=need.skill_id.name, who=person.name), reason='skill', skill_id=need.skill_id.id,
                              level_id=need.skill_level_id.id, why=_('Jabatannya meminta tingkat %s.', need.skill_level_id.name))
        latest = self.env['clickerp.kpi.snapshot']._latest([('company_id', '=', company.id), ('scope', '=', 'employee'), ('date_from', '>=', today - timedelta(days=70)), ('primary_classification', '=', 'coaching_needed')])
        for snapshot in latest:
            self._propose(f'kpi:{snapshot.employee_id.id}:{snapshot.date_from}', company, snapshot.employee_id, name=_('Pendampingan untuk %s', snapshot.employee_id.name), kind='mentoring', reason='kpi',
                          mentor_id=snapshot.employee_id.parent_id.id, why=snapshot.classification_reason)

    @api.model
    def _cron_suggest(self):
        for company in self.env['res.company'].search([]):
            self._suggest(company)


class HcmTrainingMember(models.Model):
    _name = 'hcm.training.member'
    _description = 'Peserta Pelatihan'

    training_id = fields.Many2one('hcm.training', 'Pelatihan', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='training_id.company_id', store=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, ondelete='cascade')
    state = fields.Selection([('registered', 'Terdaftar'), ('passed', 'Lulus'), ('failed', 'Belum Lulus'), ('absent', 'Tidak Hadir')], 'Hasil', default='registered', required=True)
    score = fields.Float('Nilai')
    note = fields.Char('Catatan')
    valid_to = fields.Date('Sertifikat Berlaku Sampai')
    resume_line_id = fields.Many2one('hr.resume.line', readonly=True, copy=False)

    _once = models.Constraint('unique(training_id, employee_id)', 'Karyawan yang sama cukup satu kali.')

    def _record_result(self):
        kind = self.env.ref('hr_skills.resume_type_training', raise_if_not_found=False)
        today = fields.Date.context_today(self)
        for member in self.filtered(lambda m: m.state == 'passed' and not m.resume_line_id):
            training, person = member.training_id, member.employee_id
            end = training.date_end or today
            member.resume_line_id = self.env['hr.resume.line'].create({'employee_id': person.id, 'name': training.name, 'line_type_id': kind.id if kind else False,
                                                                       'date_start': min(training.date_start or end, end), 'date_end': end, 'description': member.note or training.provider or False})
            if not (training.skill_id and training.level_id):
                continue
            certificate = training.skill_id.skill_type_id.is_certification
            now = person.employee_skill_ids.filtered(lambda s: s.skill_id == training.skill_id and (not s.valid_to or s.valid_to >= today))
            vals = {'skill_type_id': training.skill_type_id.id, 'skill_id': training.skill_id.id, 'skill_level_id': training.level_id.id, 'hcm_evidence': training.name}
            if certificate:
                person.write({'employee_skill_ids': [(0, 0, {**vals, 'valid_from': end, 'valid_to': member.valid_to})]})
            elif not now:
                person.write({'employee_skill_ids': [(0, 0, vals)]})
            elif max(now.mapped('level_progress')) < training.level_id.level_progress:       # pelatihan tidak pernah menurunkan tingkat
                person.write({'employee_skill_ids': [(1, now[0].id, {'skill_level_id': training.level_id.id, 'hcm_evidence': training.name})]})


class HcmTrainingStep(models.Model):
    _name = 'hcm.training.step'
    _description = 'Materi Pelatihan'
    _order = 'sequence, id'

    training_id = fields.Many2one('hcm.training', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char('Materi', required=True)
    done = fields.Boolean('Selesai')
