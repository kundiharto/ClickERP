"""Simulasi perubahan tim. Hanya membaca; tidak ada data karyawan, gaji, atau departemen yang berubah karenanya."""
from collections import defaultdict
from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_hcm_growth.models.manpower import PRIVATE

KINDS = [('add', 'Tambah orang'), ('leave', 'Keluar tanpa pengganti'), ('replace', 'Keluar dan diganti'), ('move', 'Pindah departemen'), ('overtime', 'Kurangi lembur'), ('skill', 'Tambah orang yang menguasai keahlian'),
         ('merge', 'Gabungkan departemen')]
WEEKS, HOURS = 52 / 12, 173        # minggu per bulan; jam kerja sebulan untuk harga lembur per jam
LOOKBACK = 91


class HcmScenario(models.Model):
    _name = 'hcm.scenario'
    _description = 'Simulasi Tim'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Simulasi', required=True, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    line_ids = fields.One2many('hcm.scenario.line', 'scenario_id', 'Perubahan', copy=True)
    overtime_rate = fields.Float('Pengali Upah Lembur', default=2.0, required=True, help='Untuk memperkirakan biaya lembur per jam dari rata-rata gaji departemennya.')
    note = fields.Text('Pertimbangan')
    user_id = fields.Many2one('res.users', 'Penyusun', default=lambda s: s.env.user, readonly=True, index=True)
    state = fields.Selection([('draft', 'Draf'), ('submitted', 'Menunggu'), ('approved', 'Disetujui'), ('rejected', 'Ditolak')], 'Status', default='draft', required=True, readonly=True, tracking=True, index=True, copy=False)
    approver_ids = fields.Many2many('res.users', 'hcm_scenario_approver_rel', string='Penyetuju', readonly=True, copy=False)
    decided_by_id = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True, copy=False)
    reject_reason = fields.Char('Alasan Ditolak', copy=False, tracking=True)
    can_decide = fields.Boolean(compute='_compute_can_decide')
    frozen = fields.Json(readonly=True, copy=False)
    people_delta = fields.Integer('Selisih Orang', compute='_compute_result', compute_sudo=True)
    cost_delta = fields.Monetary('Selisih Biaya Sebulan', compute='_compute_result', compute_sudo=True)
    once_cost = fields.Monetary('Biaya Sekali', compute='_compute_result', compute_sudo=True)
    hours_delta = fields.Float('Selisih Jam Kerja Sebulan', compute='_compute_result', compute_sudo=True, digits=(16, 1))
    data_state = fields.Selection([('estimated', 'Perkiraan'), ('incomplete', 'Data Belum Lengkap')], 'Data', compute='_compute_result', compute_sudo=True)
    missing = fields.Char('Yang Belum Ada', compute='_compute_result', compute_sudo=True)
    result_html = fields.Html('Dampak', compute='_compute_result', compute_sudo=True, sanitize=False)

    @api.depends_context('uid')
    @api.depends('state', 'user_id')
    def _compute_can_decide(self):
        for record in self:
            record.can_decide = record.state == 'submitted' and record.user_id != self.env.user and self.env['hcm.policy']._can('approve_manpower', record.company_id)

    @api.depends('company_id', 'overtime_rate', 'frozen', 'line_ids.kind', 'line_ids.department_id', 'line_ids.target_department_id', 'line_ids.employee_id', 'line_ids.job_id', 'line_ids.skill_id', 'line_ids.count', 'line_ids.percent', 'line_ids.cost')
    def _compute_result(self):
        for record in self:
            data = record.frozen or record._simulate()
            record.people_delta, record.cost_delta, record.once_cost, record.hours_delta = data['people'], data['cost'], data['once'], data['hours']
            record.data_state, record.missing = 'incomplete' if data['missing'] else 'estimated', '; '.join(data['missing']) or False
            record.result_html = record._render(data)

    # ------------------------------------------------------------------ hitungan
    def _simulate(self):
        self.ensure_one()
        _, today, missing = self.env._, fields.Date.context_today(self), []
        people = self.env['hr.employee'].search([('company_id', '=', self.company_id.id)])
        info = {}
        for person in people:
            version = person.version_id
            info[person.id] = {'dept': person.department_id.id, 'wage': version.wage or 0, 'hours': (version.resource_calendar_id.hours_per_week or 0) * WEEKS}
        overtime = defaultdict(float)
        if 'hr.overtime.request' in self.env:
            rows = self.env['hr.overtime.request'].search([('employee_id', 'in', people.ids), ('state', '=', 'approved'), ('date', '>', today - timedelta(days=LOOKBACK)), ('date', '<=', today)])
            for row in rows:
                overtime[row.employee_id.department_id.id] += row.hours / (LOOKBACK / 7 / WEEKS)
        before = self._total(info, overtime)
        after = {key: dict(value) for key, value in info.items()}
        extra, later, once, skills, gone = [], dict(overtime), 0, defaultdict(int), self.env['hr.employee']
        unpaid = people.filtered(lambda e: not info[e.id]['wage'])
        if unpaid:
            missing.append(_('gaji %s orang belum diisi', len(unpaid)))
        usual = [i['hours'] for i in info.values() if i['hours']]
        hours = sum(usual) / len(usual) if usual else 40 * WEEKS
        for line in self.line_ids:
            if line._empty():
                missing.append(_('baris “%s” belum lengkap', dict(line._fields['kind']._description_selection(self.env))[line.kind]))
            elif line.kind == 'add':
                cost = line.cost or self._usual_wage(people, line.job_id)
                if not cost:
                    missing.append(_('biaya untuk %s belum diisi', line.job_id.name))
                extra += [{'dept': line.department_id.id, 'wage': cost, 'hours': hours}] * line.count
            elif line.kind in ('leave', 'replace') and line.employee_id.id in after:
                old = after.pop(line.employee_id.id)
                gone |= line.employee_id
                if line.kind == 'replace':
                    extra.append({**old, 'wage': line.cost or old['wage']})
            elif line.kind == 'move' and line.employee_id.id in after:
                after[line.employee_id.id]['dept'] = line.target_department_id.id
            elif line.kind == 'merge':
                for row in [*after.values(), *extra]:
                    if row['dept'] == line.department_id.id:
                        row['dept'] = line.target_department_id.id
                later[line.target_department_id.id] = later.get(line.target_department_id.id, 0) + later.pop(line.department_id.id, 0)
            elif line.kind == 'overtime':
                if not later.get(line.department_id.id):
                    missing.append(_('belum ada lembur disetujui di %s', line.department_id.name))
                later[line.department_id.id] = later.get(line.department_id.id, 0) * (1 - line.percent / 100)
            elif line.kind == 'skill':
                skills[line.skill_id] += line.count
                once += line.cost
        rows = {**after, **{f'new{n}': dict(row) for n, row in enumerate(extra)}}
        result = self._total(rows, later, before['rate'])
        names = {d.id: d.name for d in self.env['hr.department'].with_context(active_test=False).browse([k for k in {*before['dept'], *result['dept']} if k])}
        empty = {'people': 0, 'cost': 0, 'hours': 0}
        table = [{'name': names.get(key) or _('Tanpa departemen'), 'before': before['dept'].get(key, empty), 'after': result['dept'].get(key, empty)} for key in sorted({*before['dept'], *result['dept']}, key=lambda k: names.get(k) or '')]
        return {'people': result['people'] - before['people'], 'cost': round(result['cost'] - before['cost'], 2), 'once': once, 'hours': round(result['hours'] - before['hours'], 1), 'missing': missing,
                'total': [{k: before[k] for k in ('people', 'cost', 'hours')}, {k: result[k] for k in ('people', 'cost', 'hours')}], 'departments': table, 'skills': self._skills(gone, skills)}

    def _total(self, rows, overtime, rate=None):
        """Jumlah orang, biaya sebulan, dan jam kerja per departemen, termasuk lembur."""
        out = defaultdict(lambda: {'people': 0, 'cost': 0, 'hours': 0})
        for row in rows.values():
            part = out[row['dept']]
            part['people'] += 1
            part['cost'] += row['wage']
            part['hours'] += row['hours']
        rate = rate if rate is not None else {key: self.overtime_rate * part['cost'] / part['people'] / HOURS for key, part in out.items()}
        average = sum(rate.values()) / len(rate) if rate else 0
        for key, amount in overtime.items():
            if amount:
                out[key]['cost'] += amount * rate.get(key, average)
                out[key]['hours'] += amount
        return {'dept': dict(out), 'rate': rate, **{name: sum(part[name] for part in out.values()) for name in ('people', 'cost', 'hours')}}

    def _usual_wage(self, people, job):
        wages = [e.version_id.wage for e in people if e.job_id == job and e.version_id.wage]
        return sum(wages) / len(wages) if len(wages) >= PRIVATE else 0

    def _skills(self, gone, added):
        """Keahlian yang jumlah penguasanya berubah, dan yang penting tetapi menjadi terlalu sedikit."""
        rows = []
        holders = self.env['hr.skill']._hcm_holders(self.company_id)
        for skill in {*holders, *added}:
            have = holders.get(skill, self.env['hr.employee'])
            left = len(have - gone) + added.get(skill, 0)
            if left != len(have):
                rows.append({'name': skill.name, 'before': len(have), 'after': left, 'risk': bool(skill.hcm_critical and left < skill.hcm_min_people)})
        return sorted(rows, key=lambda r: (not r['risk'], r['name']))

    def _render(self, data):
        _ = self.env._
        money = lambda value: self.currency_id.format(value) if self.currency_id else f'{value:.0f}'  # noqa: E731
        change = lambda old, new, show: Markup('%s → %s') % (show(old), show(new)) if round(old, 2) != round(new, 2) else show(new)  # noqa: E731
        number, few = lambda value: f'{value:,.0f}'.replace(',', '.'), Markup('<span class="text-muted">%s</span>') % _('disembunyikan')

        # Biaya satu dua orang sama saja dengan gajinya. Bila yang tersembunyi masih bisa dihitung dari selisih, satu departemen lagi ikut disembunyikan.
        size = lambda d: min(filter(None, (d['before']['people'], d['after']['people'])), default=0)  # noqa: E731
        tiny = [d for d in data['departments'] if 0 < size(d) < PRIVATE]
        while tiny and sum(map(size, tiny)) < PRIVATE and len(tiny) < len(data['departments']):
            tiny.append(min((d for d in data['departments'] if d not in tiny), key=size))
        hidden = {d['name'] for d in tiny}

        def row(name, old, new, bold=False):
            private = not bold and name in hidden
            return Markup('<tr class="%s"><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>') % ('fw-bold' if bold else '', name, change(old['people'], new['people'], number), few if private else change(old['cost'], new['cost'], money),
                                                                                                 change(old['hours'], new['hours'], number))
        head = Markup('<tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr>') % (_('Departemen'), _('Orang'), _('Biaya sebulan'), _('Jam kerja sebulan'))
        html = Markup('<table class="table table-sm"><thead>%s</thead><tbody>%s%s</tbody></table>') % (head, Markup('').join(row(d['name'], d['before'], d['after']) for d in data['departments']), row(_('Seluruhnya'), *data['total'], bold=True))
        if data['skills']:
            html += Markup('<p>%s</p><ul>%s</ul>') % (_('Keahlian yang berubah:'), Markup('').join(Markup('<li>%s: %s → %s%s</li>') % (s['name'], s['before'], s['after'], _(' (di bawah batas aman)') if s['risk'] else '') for s in data['skills']))
        return html + Markup('<p class="text-muted">%s</p>') % _('Perkiraan dari gaji pokok, jam kerja terjadwal, dan rata-rata lembur tiga bulan terakhir. Belum termasuk iuran, pajak, dan tunjangan.')

    # ------------------------------------------------------------------ alur
    def write(self, vals):
        if not self.env.su:
            if {'state', 'frozen', 'approver_ids', 'decided_by_id', 'user_id'} & set(vals):
                raise UserError(self.env._('Status simulasi berubah lewat tombolnya.'))
            if {'line_ids', 'overtime_rate', 'company_id', 'name'} & set(vals) and self.filtered(lambda r: r.state != 'draft'):
                raise UserError(self.env._('Simulasi yang sudah diajukan tidak bisa diubah. Salin dulu.'))
        return super().write(vals)

    def action_submit(self):
        self.check_access('write')
        for record in self.filtered(lambda r: r.state == 'draft'):
            if not record.line_ids:
                raise UserError(self.env._('Isi perubahannya dulu.'))
            if record.data_state == 'incomplete' and record.line_ids.filtered(lambda l: l._empty()):
                raise UserError(self.env._('Lengkapi dulu: %s.', record.missing))
            people = self.env['hcm.policy']._for(record.company_id)._holders('approve_manpower') - record.user_id
            if not people:
                raise guide_error(self.env, self.env._('Belum ada orang lain yang berhak menyetujui. Atur di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.'),
                                  'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'))
            record.sudo().write({'state': 'submitted', 'frozen': record.sudo()._simulate(), 'approver_ids': [(6, 0, people.ids)]})
            for user in people:
                record.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=self.env._('Putuskan simulasi %s', record.name))
        return True

    def _decide(self, state):
        for record in self:
            record.lock_for_update()
            record.invalidate_recordset(['state'])
            if not record.can_decide:
                raise UserError(self.env._('Simulasi ini tidak bisa Anda putuskan. Penyusun tidak memutuskan simulasinya sendiri.'))
            record.sudo().write({'state': state, 'decided_by_id': self.env.uid})
            record.sudo().activity_unlink(['mail.mail_activity_data_todo'])
        return True

    def action_approve(self):
        """Menyetujui arah perubahannya. Pelaksanaannya tetap lewat dokumen masing-masing."""
        return self._decide('approved')

    def action_reject(self):
        if any(not (r.reject_reason or '').strip() for r in self):
            raise UserError(self.env._('Tulis alasan penolakannya.'))
        return self._decide('rejected')

    def action_manpower(self):
        """Draf permintaan tambahan orang dari baris “Tambah orang”. Diulang, hasilnya tetap satu per baris."""
        self.ensure_one()
        self.check_access('read')
        if self.state != 'approved':
            raise UserError(self.env._('Simulasinya disetujui dulu.'))
        lines = self.line_ids.filtered(lambda l: l.kind == 'add')
        if not lines:
            raise UserError(self.env._('Simulasi ini tidak menambah orang. Kerjakan perubahannya di data karyawan.'))
        for line in lines.filtered(lambda l: not l.request_id):
            line.sudo().request_id = self.env['hcm.manpower.request'].create({'job_id': line.job_id.id, 'department_id': line.department_id.id, 'count': line.count, 'budget': line.cost, 'kind': 'growth', 'company_id': self.company_id.id,
                                                                             'reason': self.env._('Dari simulasi %s.', self.name)})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tambahan Orang'), 'res_model': 'hcm.manpower.request', 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': [('id', 'in', lines.request_id.ids)]}


class HcmScenarioLine(models.Model):
    _name = 'hcm.scenario.line'
    _description = 'Perubahan dalam Simulasi'
    _order = 'sequence, id'

    scenario_id = fields.Many2one('hcm.scenario', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='scenario_id.company_id')
    currency_id = fields.Many2one(related='scenario_id.currency_id')
    sequence = fields.Integer(default=10)
    kind = fields.Selection(KINDS, 'Perubahan', default='add', required=True)
    department_id = fields.Many2one('hr.department', 'Departemen')
    target_department_id = fields.Many2one('hr.department', 'Ke Departemen')
    employee_id = fields.Many2one('hr.employee', 'Karyawan')
    job_id = fields.Many2one('hr.job', 'Jabatan')
    skill_id = fields.Many2one('hr.skill', 'Keahlian')
    count = fields.Integer('Orang', default=1)
    percent = fields.Integer('Dikurangi (%)', default=50)
    cost = fields.Monetary('Biaya', help='Sebulan per orang. Untuk keahlian: biaya pelatihan sekali.')
    request_id = fields.Many2one('hcm.manpower.request', 'Permintaan', readonly=True, copy=False)
    summary = fields.Char('Rincian', compute='_compute_summary')

    _numbers = models.Constraint('CHECK("count" BETWEEN 1 AND 100 AND percent BETWEEN 1 AND 100 AND cost >= 0)', 'Jumlah orang dan persen antara 1 dan 100, dan biayanya tidak negatif.')

    @api.depends('kind', 'department_id', 'target_department_id', 'employee_id', 'job_id', 'skill_id', 'count', 'percent')
    def _compute_summary(self):
        _ = self.env._
        for line in self:
            name = lambda field: line[field].name or '…'        # noqa: B023, E731
            line.summary = {
                'add': _('%(count)s orang %(job)s di %(team)s', count=line.count, job=name('job_id'), team=name('department_id')),
                'move': _('%(who)s ke %(team)s', who=name('employee_id'), team=name('target_department_id')),
                'overtime': _('%(team)s, berkurang %(percent)s%%', team=name('department_id'), percent=line.percent),
                'skill': _('%(skill)s, tambah %(count)s orang', skill=name('skill_id'), count=line.count),
                'merge': _('%(team)s ke %(to)s', team=name('department_id'), to=name('target_department_id')),
            }.get(line.kind, name('employee_id'))

    def _empty(self):
        need = {'add': ('department_id', 'job_id'), 'leave': ('employee_id',), 'replace': ('employee_id',), 'move': ('employee_id', 'target_department_id'), 'overtime': ('department_id',), 'skill': ('skill_id',),
                'merge': ('department_id', 'target_department_id')}[self.kind]
        return any(not self[name] for name in need)
