"""Lembar wawancara: kriteria yang sama untuk semua pelamar satu jabatan. Tidak ada yang ditolak atau diterima karena nilainya."""
from odoo import api, fields, models
from odoo.exceptions import UserError

RATINGS = [('1', '1 · Tidak terlihat'), ('2', '2 · Kurang'), ('3', '3 · Cukup'), ('4', '4 · Baik'), ('5', '5 · Sangat baik')]


class HcmRecruitCriterion(models.Model):
    _name = 'hcm.recruit.criterion'
    _description = 'Kriteria Wawancara'
    _order = 'sequence, id'

    job_id = fields.Many2one('hr.job', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char('Kriteria', required=True)
    weight = fields.Integer('Bobot', default=1, required=True)
    guidance = fields.Char('Yang Dicari')

    _weight = models.Constraint('CHECK(weight BETWEEN 1 AND 100)', 'Bobot kriteria antara 1 dan 100.')


class HcmInterviewScorecard(models.Model):
    _name = 'hcm.interview.scorecard'
    _description = 'Lembar Wawancara'
    _order = 'id desc'

    applicant_id = fields.Many2one('hr.applicant', 'Pelamar', required=True, readonly=True, ondelete='cascade', index=True)
    job_id = fields.Many2one(related='applicant_id.job_id', string='Jabatan')
    company_id = fields.Many2one(related='applicant_id.company_id', store=True, index=True)
    user_id = fields.Many2one('res.users', 'Pewawancara', required=True, readonly=True, default=lambda s: s.env.user, index=True)
    kind = fields.Selection([('interview', 'Wawancara'), ('technical_test', 'Tes Teknis')], 'Untuk', default='interview', required=True, readonly=True)
    line_ids = fields.One2many('hcm.interview.scorecard.line', 'scorecard_id', 'Kriteria')
    recommendation = fields.Selection([('yes', 'Disarankan'), ('unsure', 'Ragu'), ('no', 'Tidak disarankan')], 'Saran')
    summary = fields.Text('Kesimpulan')
    score = fields.Float('Nilai', compute='_compute_score', store=True, digits=(5, 1), aggregator='avg')
    state = fields.Selection([('draft', 'Diisi'), ('submitted', 'Terkirim')], 'Status', default='draft', required=True, readonly=True, index=True)
    submitted_at = fields.Datetime('Dikirim Pada', readonly=True)

    _once = models.UniqueIndex('(applicant_id, user_id, kind)', 'Anda sudah punya lembar untuk pelamar ini.')

    @api.depends('applicant_id', 'user_id')
    def _compute_display_name(self):
        for card in self:
            card.display_name = self.env._('%(who)s oleh %(by)s', who=card.applicant_id.sudo().partner_name or '', by=card.user_id.name or '')

    @api.depends('line_ids.rating', 'line_ids.weight')
    def _compute_score(self):
        for card in self:
            rated = card.line_ids.filtered('rating')
            weight = sum(rated.mapped('weight'))
            card.score = sum(int(line.rating) * 20 * line.weight for line in rated) / weight if weight else 0.0

    @api.model
    def _criteria(self, job):
        _ = self.env._
        own = [{'sequence': c.sequence, 'name': c.name, 'weight': c.weight, 'guidance': c.guidance} for c in job.sudo().hcm_criterion_ids]
        return own or [{'sequence': i, 'name': name, 'weight': 1, 'guidance': hint} for i, (name, hint) in enumerate([
            (_('Kemampuan kerja'), _('Bisa menjelaskan cara mengerjakan tugas utamanya')), (_('Pengalaman yang sesuai'), _('Contoh pekerjaan yang pernah diselesaikan')),
            (_('Cara berkomunikasi'), _('Jelas, dan mendengarkan pertanyaan')), (_('Kerja sama'), _('Contoh menyelesaikan perbedaan pendapat'))])]

    @api.model
    def _for_me(self, applicant, kind):
        """Lembar milik pemakai. Dibuat sekali, dengan kriteria yang sama untuk semua pelamar jabatan itu."""
        card = self.search([('applicant_id', '=', applicant.id), ('user_id', '=', self.env.uid), ('kind', '=', kind)], limit=1)
        if card:
            return card
        applicant.check_access('read')
        return self.sudo().create({'applicant_id': applicant.id, 'user_id': self.env.uid, 'kind': kind, 'line_ids': [(0, 0, vals) for vals in self._criteria(applicant.job_id)]}).sudo(False)

    def write(self, vals):
        if not self.env.su:
            if {'state', 'submitted_at', 'user_id', 'applicant_id', 'kind'} & set(vals):
                raise UserError(self.env._('Status lembar berubah lewat tombolnya.'))
            if self.filtered(lambda c: c.state == 'submitted'):
                raise UserError(self.env._('Lembar yang sudah dikirim tidak bisa diubah.'))
        return super().write(vals)

    def action_submit(self):
        self.check_access('write')
        for card in self.filtered(lambda c: c.state == 'draft'):
            if card.user_id != self.env.user:
                raise UserError(self.env._('Lembar ini milik %s.', card.user_id.name))
            empty = card.line_ids.filtered(lambda l: not l.rating)
            if empty or not card.recommendation:
                raise UserError(self.env._('Lengkapi dulu: %s.', ', '.join([*empty.mapped('name'), *([] if card.recommendation else [self.env._('Saran')])])))
            card.sudo().write({'state': 'submitted', 'submitted_at': fields.Datetime.now()})
        return True


class HcmInterviewScorecardLine(models.Model):
    _name = 'hcm.interview.scorecard.line'
    _description = 'Nilai Kriteria Wawancara'
    _order = 'sequence, id'

    scorecard_id = fields.Many2one('hcm.interview.scorecard', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char('Kriteria', required=True, readonly=True)
    guidance = fields.Char('Yang Dicari', readonly=True)
    weight = fields.Integer('Bobot', default=1, readonly=True)
    rating = fields.Selection(RATINGS, 'Nilai')
    evidence = fields.Char('Yang Dikatakan atau Dikerjakan')

    def write(self, vals):
        if not self.env.su:
            if set(vals) - {'rating', 'evidence'}:
                raise UserError(self.env._('Kriterianya sama untuk semua pelamar, jadi hanya nilai dan contohnya yang diisi.'))
            if self.scorecard_id.filtered(lambda c: c.state == 'submitted'):
                raise UserError(self.env._('Lembar yang sudah dikirim tidak bisa diubah.'))
        return super().write(vals)
