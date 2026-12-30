"""Survei tanpa nama.

Yang tersimpan terpisah: tanda sudah mengisi (tanpa jawaban) dan jawaban (tanpa orang, tanpa waktu, tanpa penanda satu pengisian).
Setiap kiriman menulis ulang seluruh jawaban dalam urutan acak dan seluruh tanda dalam satu transaksi, jadi urutan nomor, letak baris, dan
nomor transaksi tidak bisa dipakai mencocokkan keduanya. Hasil baru dihitung saat survei ditutup; sesudah itu jawaban mentah dan tandanya dihapus."""
import random

from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from odoo.addons.clickerp_guide.navigation import guide_error

LIMIT = 5       # batas terkecil, tidak bisa diturunkan dari pengaturan
SCALE = {'1': 'Sangat tidak setuju', '2': 'Tidak setuju', '3': 'Biasa saja', '4': 'Setuju', '5': 'Sangat setuju'}
STARTERS = ['Saya tahu apa yang diharapkan dari pekerjaan saya.', 'Beban kerja saya wajar.', 'Atasan saya mendengarkan bila ada masalah.', 'Saya bersedia menyarankan perusahaan ini kepada teman.']


class HcmPulse(models.Model):
    _name = 'hcm.pulse'
    _description = 'Survei Karyawan'
    _order = 'id desc'

    name = fields.Char('Survei', required=True, default=lambda s: s.env._('Kabar tim %s', format_date(s.env, fields.Date.context_today(s), date_format='MMMM y')))
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, index=True)
    date_end = fields.Date('Ditutup Tanggal', required=True, default=lambda s: fields.Date.add(fields.Date.context_today(s), days=14))
    by_department = fields.Boolean('Hasil per Departemen', default=True, help='Departemen yang terlalu kecil digabung sejak awal.')
    question_ids = fields.One2many('hcm.pulse.question', 'pulse_id', 'Pertanyaan', copy=True, default=lambda s: [(0, 0, {'name': name, 'sequence': i}) for i, name in enumerate(STARTERS)]
                                   + [(0, 0, {'name': 'Apa satu hal yang sebaiknya kita perbaiki?', 'kind': 'text', 'sequence': 90})])
    state = fields.Selection([('draft', 'Draf'), ('open', 'Dibuka'), ('closed', 'Ditutup')], 'Status', default='draft', required=True, readonly=True, copy=False, index=True)
    min_group = fields.Integer('Penjawab Paling Sedikit', readonly=True, copy=False)
    invited = fields.Integer('Diundang', readonly=True, copy=False)
    answered = fields.Integer('Sudah Mengisi', compute='_compute_answered', compute_sudo=True)
    final_answered = fields.Integer(readonly=True, copy=False)
    closed_on = fields.Date('Ditutup Pada', readonly=True, copy=False)
    result_ids = fields.One2many('hcm.pulse.result', 'pulse_id', 'Hasil', readonly=True)
    result_state = fields.Selection([('waiting', 'Menunggu Ditutup'), ('hidden', 'Penjawab Terlalu Sedikit'), ('ready', 'Tersedia')], 'Keadaan Hasil', readonly=True, copy=False, default='waiting')
    can_read_comment = fields.Boolean(compute='_compute_comments')
    comments_html = fields.Html('Komentar', compute='_compute_comments', sanitize=False)
    summary = fields.Text('Ringkasan Komentar', copy=False)

    def _compute_answered(self):
        for pulse in self:
            pulse.answered = pulse.final_answered if pulse.state == 'closed' else self.env['hcm.pulse.ticket'].search_count([('pulse_id', '=', pulse.id), ('done', '=', True)])

    @api.depends_context('uid')
    def _compute_comments(self):
        for pulse in self:
            pulse.can_read_comment = self.env['hcm.policy']._can('read_pulse_comment', pulse.company_id)
            texts = pulse._comments() if pulse.can_read_comment else []
            pulse.comments_html = Markup('').join(Markup('<p>“%s”</p>') % escape(text) for text in texts) or False

    def _comments(self):
        self.ensure_one()
        if self.state != 'closed' or self.result_state != 'ready':
            return []
        rows = self.env['hcm.pulse.answer'].sudo().search([('pulse_id', '=', self.id), ('comment', '!=', False)]).mapped('comment')
        return sorted(rows)         # urut abjad, bukan urutan masuk

    # ------------------------------------------------------------------ perubahan
    def write(self, vals):
        if not self.env.su:
            if {'state', 'min_group', 'invited', 'final_answered', 'closed_on', 'result_state'} & set(vals):
                raise UserError(self.env._('Status survei berubah lewat tombolnya.'))
            if {'company_id', 'by_department', 'question_ids'} & set(vals) and self.filtered(lambda p: p.state != 'draft'):
                raise UserError(self.env._('Pertanyaan survei yang sudah dibuka tidak bisa diubah.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_not_open(self):
        if self.filtered(lambda p: p.state == 'open'):
            raise UserError(self.env._('Tutup surveinya dulu.'))

    def action_open(self):
        """Kelompok ditetapkan sekali di awal, supaya tidak bisa disaring sampai tinggal beberapa orang."""
        self.check_access('write')
        self, _ = self.sudo(), self.env._       # kelompok dan tanda pengisian tidak bisa disentuh siapa pun secara langsung
        for pulse in self.filtered(lambda p: p.state == 'draft'):
            if not pulse.question_ids.filtered(lambda q: q.kind == 'scale'):
                raise UserError(_('Isi paling sedikit satu pertanyaan berskala.'))
            if pulse.date_end < fields.Date.context_today(self):
                raise UserError(_('Tanggal tutupnya sudah lewat.'))
            minimum = max(LIMIT, self.env['hcm.policy']._for(pulse.company_id).pulse_min)
            people = self.env['hr.employee'].search([('company_id', '=', pulse.company_id.id), ('user_id', '!=', False)])
            if len(people) < minimum:
                raise UserError(_('Perlu paling sedikit %(need)s karyawan yang punya akun. Sekarang %(have)s.', need=minimum, have=len(people)))
            for name, members in pulse._split(people, minimum):
                group = self.env['hcm.pulse.group'].create({'pulse_id': pulse.id, 'name': name})
                self.env['hcm.pulse.ticket'].create([{'pulse_id': pulse.id, 'group_id': group.id, 'employee_id': person.id} for person in members])
            pulse.write({'state': 'open', 'min_group': minimum, 'invited': len(people)})
        return True

    def _split(self, people, minimum):
        """[(nama, karyawan)]. Tidak ada kelompok yang lebih kecil dari batasnya."""
        _ = self.env._
        if not self.by_department:
            return [(_('Seluruh perusahaan'), people)]
        groups, rest = [], self.env['hr.employee']
        for department in people.department_id.sorted('name'):
            members = people.filtered(lambda e: e.department_id == department)      # noqa: B023
            if len(members) >= minimum:
                groups.append((department.name, members))
            else:
                rest |= members
        rest |= people.filtered(lambda e: not e.department_id)
        if not groups:
            return [(_('Seluruh perusahaan'), people)]
        if len(rest) >= minimum:
            groups.append((_('Departemen lain'), rest))
        elif rest:
            groups.sort(key=lambda g: len(g[1]))
            groups[0] = (_('%s dan departemen lain', groups[0][0]), groups[0][1] | rest)
        return groups

    # ------------------------------------------------------------------ mengisi
    @api.model
    def _mine(self):
        """Survei yang masih menunggu pemakai ini."""
        today = fields.Date.context_today(self)
        return self.env['hcm.pulse.ticket'].sudo().search([('employee_id', 'in', self.env.user.employee_ids.ids), ('done', '=', False), ('pulse_id.state', '=', 'open'), ('pulse_id.date_end', '>=', today)]).pulse_id

    @api.model
    def get_form(self, pulse_id):
        pulse = self._mine().filtered(lambda p: p.id == pulse_id)
        if not pulse:
            return {'done': True}
        return {'done': False, 'name': pulse.name, 'minimum': pulse.min_group, 'days': self.env['hcm.policy']._for(pulse.company_id).pulse_comment_days,
                'scale': [{'value': value, 'label': label} for value, label in SCALE.items()], 'questions': [{'id': q.id, 'name': q.name, 'kind': q.kind} for q in pulse.question_ids]}

    @api.model
    def submit(self, pulse_id, answers):
        """`answers`: {id pertanyaan: nilai atau teks}. Tidak ada yang dicatat tentang siapa, kapan, dan dari mana."""
        _ = self.env._
        self.env.flush_all()
        self.env.cr.execute("SELECT id FROM hcm_pulse WHERE id = %s AND state = 'open' FOR UPDATE", [int(pulse_id)])
        pulse = self._mine().filtered(lambda p: p.id == int(pulse_id)) if self.env.cr.fetchone() else self.browse()
        ticket = self.env['hcm.pulse.ticket'].sudo().search([('pulse_id', '=', pulse.id), ('employee_id', 'in', self.env.user.employee_ids.ids), ('done', '=', False)], limit=1) if pulse else None
        if not ticket:
            raise UserError(_('Survei ini sudah Anda isi atau sudah ditutup.'))
        rows = []
        for question in pulse.question_ids:
            value = (answers or {}).get(str(question.id))
            if question.kind == 'scale':
                if str(value) not in SCALE:
                    raise UserError(_('Jawab dulu: %s', question.name))
                rows.append((ticket.group_id.id, question.id, int(value), None))
            elif isinstance(value, str) and value.strip():
                rows.append((ticket.group_id.id, question.id, None, value.strip()[:1000]))
        cr = self.env.cr
        cr.execute('DELETE FROM hcm_pulse_answer WHERE pulse_id = %s RETURNING group_id, question_id, score, comment', [pulse.id])
        rows += cr.fetchall()
        random.SystemRandom().shuffle(rows)
        cr.executemany('INSERT INTO hcm_pulse_answer (pulse_id, group_id, question_id, score, comment) VALUES (%s, %s, %s, %s, %s)', [(pulse.id, *row) for row in rows])
        cr.execute('UPDATE hcm_pulse_ticket SET done = (COALESCE(done, FALSE) OR id = %s) WHERE pulse_id = %s', [ticket.id, pulse.id])
        self.env.invalidate_all()
        return True

    # ------------------------------------------------------------------ menutup
    def action_close(self):
        self.check_access('write')
        self.sudo()._close()
        return True

    def _close(self):
        for pulse in self.filtered(lambda p: p.state == 'open'):
            pulse.lock_for_update()
            pulse._summarize()

    def _summarize(self):
        self.ensure_one()
        self.env.flush_all()
        self.env.cr.execute("""SELECT group_id, question_id, COUNT(score), AVG(score)::float, 100.0 * COUNT(*) FILTER (WHERE score >= 4) / COUNT(score)
                               FROM hcm_pulse_answer WHERE pulse_id = %s AND score IS NOT NULL GROUP BY group_id, question_id""", [self.id])
        data = {(group, question): (count, mean, float(good)) for group, question, count, mean, good in self.env.cr.fetchall()}
        scales, groups = self.question_ids.filtered(lambda q: q.kind == 'scale'), self.env['hcm.pulse.group'].search([('pulse_id', '=', self.id)])
        sizes = {g: data.get((g.id, scales[0].id), (0,))[0] for g in groups}
        total, ready = sum(sizes.values()), sum(sizes.values()) >= self.min_group
        shown = self._visible(sizes, self.min_group) if ready else set()
        rows = []
        if ready:
            for question in scales:
                found = [data[g.id, question.id] for g in groups if (g.id, question.id) in data]
                rows.append({'question_id': question.id, 'average': sum(n * mean for n, mean, _g in found) / total, 'favorable': sum(n * good for n, _m, good in found) / total, 'count': total, 'status': 'available'})
                if len(groups) > 1:
                    rows += [{'question_id': question.id, 'group_name': g.name, **({'average': data[g.id, question.id][1], 'favorable': data[g.id, question.id][2], 'count': sizes[g], 'status': 'available'}
                                                                                  if g in shown else {'status': 'hidden'})} for g in groups]
        self.env['hcm.pulse.result'].create([{'pulse_id': self.id, **row} for row in rows])
        # Jawaban mentah dan tanda pengisian tidak dibutuhkan lagi. Komentar tinggal sampai masa simpannya habis, tanpa kelompoknya.
        self.env.cr.execute('DELETE FROM hcm_pulse_answer WHERE pulse_id = %s' + (' AND comment IS NULL' if ready else ''), [self.id])
        self.env.cr.execute('UPDATE hcm_pulse_answer SET group_id = NULL WHERE pulse_id = %s', [self.id])
        self.env.cr.execute('DELETE FROM hcm_pulse_ticket WHERE pulse_id = %s', [self.id])
        self.env.invalidate_all()
        self.write({'state': 'closed', 'closed_on': fields.Date.context_today(self), 'final_answered': total, 'result_state': 'ready' if ready else 'hidden'})
        groups.unlink()

    @api.model
    def _visible(self, sizes, minimum):
        """Kelompok yang boleh tampil. Bila sisanya bisa dihitung dari selisih dan jumlahnya kecil, satu kelompok lagi ikut disembunyikan."""
        shown = {g for g, count in sizes.items() if count >= minimum}
        while shown and 0 < sum(count for g, count in sizes.items() if g not in shown) < minimum:
            shown.remove(min(shown, key=lambda g: (sizes[g], g.id)))
        return shown

    @api.model
    def _cron_pulse(self):
        today = fields.Date.context_today(self)
        self.search([('state', '=', 'open'), ('date_end', '<', today)])._close()
        for company in self.env['res.company'].search([]):
            old = self.search([('company_id', '=', company.id), ('state', '=', 'closed'), ('closed_on', '<', fields.Date.subtract(today, days=self.env['hcm.policy']._for(company).pulse_comment_days))])
            if old:
                self.env['hcm.pulse.answer'].search([('pulse_id', 'in', old.ids)]).unlink()
                old.filtered('summary').summary = False

    # ------------------------------------------------------------------ bantuan AI
    def action_summarize_comments(self):
        """Draf ringkasan. Hanya komentar yang memang sudah boleh dibaca pemakainya, dan hanya bila cukup banyak."""
        self.ensure_one()
        if not self.can_read_comment:
            raise guide_error(self.env, self.env._('Komentar survei dibaca orang yang ditunjuk di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.'),
                              'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'), record=self, kind=AccessError)
        texts = self._comments()
        if len(texts) < self.min_group:
            raise UserError(self.env._('Komentarnya kurang dari %s, jadi tidak diringkas.', self.min_group))
        names = self.env['hr.employee'].sudo().search([('company_id', '=', self.company_id.id)]).mapped('name')
        data = self.env['hcm.ai.assist']._draft('pulse', 'Kelompokkan komentar survei ini menjadi beberapa tema tanpa mengutip kalimat aslinya.', '\n'.join(texts), {'tema': 'list', 'usulan': 'list'}, names, self.company_id)
        lines = [f'- {item}' for key in ('tema', 'usulan') for item in data[key]]
        if not lines:
            raise UserError(self.env._('AI tidak menghasilkan ringkasan yang bisa dipakai.'))
        self.summary = self.env._('Draf AI, periksa sebelum dipakai.') + '\n' + '\n'.join(lines)
        return True


class HcmPulseQuestion(models.Model):
    _name = 'hcm.pulse.question'
    _description = 'Pertanyaan Survei'
    _order = 'sequence, id'

    pulse_id = fields.Many2one('hcm.pulse', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char('Pertanyaan', required=True)
    kind = fields.Selection([('scale', 'Skala 1 sampai 5'), ('text', 'Komentar')], 'Jawaban', default='scale', required=True)

    @api.model_create_multi
    def create(self, vals_list):
        questions = super().create(vals_list)
        questions._check_draft()
        return questions

    def write(self, vals):
        self._check_draft()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _check_draft(self):
        if self.pulse_id.filtered(lambda p: p.state == 'open'):
            raise UserError(self.env._('Pertanyaan survei yang sudah dibuka tidak bisa diubah.'))


class HcmPulseGroup(models.Model):
    _name = 'hcm.pulse.group'
    _description = 'Kelompok Survei'
    _log_access = False

    pulse_id = fields.Many2one('hcm.pulse', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True)


class HcmPulseTicket(models.Model):
    _name = 'hcm.pulse.ticket'
    _description = 'Tanda Sudah Mengisi'
    _log_access = False

    pulse_id = fields.Many2one('hcm.pulse', required=True, ondelete='cascade', index=True)
    group_id = fields.Many2one('hcm.pulse.group', required=True, ondelete='cascade')
    employee_id = fields.Many2one('hr.employee', required=True, ondelete='cascade', index=True)
    done = fields.Boolean()

    _once = models.Constraint('unique(pulse_id, employee_id)', 'Satu orang satu undangan.')


class HcmPulseAnswer(models.Model):
    """Sengaja tanpa karyawan, pengguna, waktu, dan penanda yang menyatukan jawaban satu orang."""
    _name = 'hcm.pulse.answer'
    _description = 'Jawaban Tanpa Nama'
    _log_access = False

    pulse_id = fields.Many2one('hcm.pulse', required=True, ondelete='cascade', index=True)
    group_id = fields.Many2one('hcm.pulse.group', ondelete='set null')
    question_id = fields.Many2one('hcm.pulse.question', required=True, ondelete='cascade')
    score = fields.Integer()
    comment = fields.Text()


class HcmPulseResult(models.Model):
    _name = 'hcm.pulse.result'
    _description = 'Hasil Survei'
    _order = 'pulse_id desc, question_id, group_name nulls first, id'

    pulse_id = fields.Many2one('hcm.pulse', 'Survei', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='pulse_id.company_id', store=True, index=True)
    question_id = fields.Many2one('hcm.pulse.question', 'Pertanyaan', required=True, readonly=True, ondelete='cascade')
    group_name = fields.Char('Kelompok', readonly=True)
    average = fields.Float('Rata-rata', readonly=True, digits=(3, 1), aggregator=None)
    favorable = fields.Float('Setuju (%)', readonly=True, digits=(5, 0), aggregator=None)
    count = fields.Integer('Penjawab', readonly=True, aggregator=None)
    status = fields.Selection([('available', 'Tersedia'), ('hidden', 'Disembunyikan')], 'Data', readonly=True, required=True)
