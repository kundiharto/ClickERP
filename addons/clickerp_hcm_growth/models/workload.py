"""Radar beban kerja: indeks mingguan dari catatan yang sudah berjalan. Petunjuk pekerjaan, bukan penilaian kesehatan atau kinerja seseorang.

Setiap faktor bernilai 0 sampai 100 atau None (tidak tersedia). Yang tidak tersedia tidak dianggap nol: bobotnya dibagi ke faktor lain, dan indeksnya ditahan bila yang tersedia kurang dari separuh bobot."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.tools import format_date

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_hcm.lib.text import plain

from .policy import LOAD

VERSION = 1
LEVELS = [('incomplete', 'Data Belum Cukup'), ('normal', 'Wajar'), ('watch', 'Perlu Diperhatikan'), ('high', 'Tinggi'), ('critical', 'Kritis')]
LEAVE_FULL, LATE_FULL = 24, 4       # sisa cuti (hari) dan jumlah masalah sebulan yang dihitung 100


def bounded(value):
    return max(0.0, min(100.0, value))


class HcmWorkloadSignal(models.Model):
    _name = 'hcm.workload.signal'
    _description = 'Beban Kerja Mingguan'
    _order = 'date_from desc, score desc, id'
    _rec_name = 'employee_id'

    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True)
    department_id = fields.Many2one('hr.department', 'Departemen', readonly=True, index=True)
    date_from = fields.Date('Minggu', required=True, readonly=True, index=True)
    date_to = fields.Date('Sampai', readonly=True)
    score = fields.Float('Indeks', readonly=True, digits=(5, 1), aggregator='avg')
    overload_level = fields.Selection(LEVELS, 'Beban', required=True, readonly=True, index=True)
    drivers_json = fields.Json('Faktor', readonly=True)
    drivers_text = fields.Text('Penyebab', compute='_compute_drivers_text')
    main_driver = fields.Char('Penyebab Terbesar', readonly=True)
    advice = fields.Char('Saran', readonly=True)
    version = fields.Integer('Versi Hitungan', readonly=True)
    handled_by_id = fields.Many2one('res.users', 'Ditangani Oleh', readonly=True)
    handled_note = fields.Char('Tindakan', readonly=True)
    is_latest = fields.Boolean('Terbaru', readonly=True, index=True)

    _week = models.Constraint('unique(employee_id, date_from)', 'Beban karyawan ini pada minggu itu sudah dihitung.')

    @api.depends('drivers_json')
    def _compute_drivers_text(self):
        for row in self:
            row.drivers_text = '\n'.join('%s (%s): %s' % (d['label'], self.env._('bobot %s', d['weight']) if d['value'] is not None else self.env._('tidak tersedia'), d['evidence']) for d in row.drivers_json or [])

    # ------------------------------------------------------------------ menghitung
    @api.model
    def _index(self, factors, weights):
        """→ (indeks atau None, bobot yang tersedia). Murni hitungan, supaya mudah diuji."""
        ready = {code: value for code, value in factors.items() if value is not None and weights.get(code)}
        total = sum(weights[code] for code in ready)
        if total * 2 < sum(weights.values()):
            return None, total
        return sum(value * weights[code] for code, value in ready.items()) / total, total

    @api.model
    def _level(self, score, policy):
        if score is None:
            return 'incomplete'
        return 'critical' if score >= policy.load_critical else 'high' if score >= policy.load_high else 'watch' if score >= policy.load_watch else 'normal'

    @api.model
    def _factors(self, employee, first, last, policy, team):
        """{kode: (nilai 0–100 atau None, bukti)}."""
        _, out = self.env._, {}
        mine = team.get(employee.id)
        if mine:
            out['wpi'] = bounded(100 * (mine['wpi'] - 0.5) / 1.0) if mine['wpi'] is not None else None, \
                _('rata-rata %s%% dari kapasitas', f'{mine["wpi"] * 100:.0f}') if mine['wpi'] is not None else _('kapasitasnya belum bisa dihitung')
            jobs = mine['active'] + mine['overdue']
            out['overdue'] = (bounded(100 * mine['overdue'] / max(mine['active'], 1)) if jobs else 0.0), _('%(late)s dari %(all)s pekerjaan lewat target', late=mine['overdue'], all=max(mine['active'], mine['overdue']))
            peers = [t for t in team.values() if t['department'] == employee.department_id.id]
            total = sum(t['load'] for t in peers)
            if employee.department_id and len(peers) >= 2 and total:
                ratio = mine['load'] / total * len(peers)
                out['share'] = bounded(100 * (ratio - 1)), _('memegang %(share)s%% beban timnya yang berisi %(people)s orang', share=f'{100 * mine["load"] / total:.0f}', people=len(peers))
        month = last - timedelta(days=27)
        planned = self._planned_hours(employee, month, last)
        if planned:
            hours = sum(self.env['hr.overtime.request'].search([('employee_id', '=', employee.id), ('state', '=', 'approved'), ('date', '>=', month), ('date', '<=', last)]).mapped('hours')) if 'hr.overtime.request' in self.env else 0
            out['overtime'] = bounded(100 * (100 * hours / planned) / policy.load_overtime_full), _('%(hours)s jam lembur dari %(planned)s jam kerja empat minggu', hours=plain(hours), planned=f'{planned:.0f}')
        left = self._leave_left(employee)
        if left is not None:
            out['leave'] = bounded(100 * left / LEAVE_FULL), _('sisa cuti %s hari', plain(left))
        late = self.env['hcm.attendance.issue'].search_count([('employee_id', '=', employee.id), ('kind', '=', 'late'), ('date', '>=', month), ('date', '<=', last)])
        out['late'] = bounded(100 * late / LATE_FULL), _('%s kali ditandai terlambat berulang dalam empat minggu', late)
        alone = [skill.name for skill, people in self.env.context.get('hcm_holders', {}).items() if people == employee]
        out['skill'] = 100.0 if alone else 0.0, _('hanya ia yang menguasai %s', ', '.join(alone[:3])) if alone else _('tidak ada keahlian penting yang hanya ia kuasai')
        return out

    @api.model
    def _planned_hours(self, employee, first, last):
        return (employee.resource_calendar_id.hours_per_week or 0) * ((last - first).days + 1) / 7

    @api.model
    def _leave_left(self, employee):
        kinds = self.env['hr.leave.allocation'].search([('employee_id', '=', employee.id), ('state', '=', 'validate'), ('hcm_kind', '!=', False)])
        if not kinds:
            return None
        taken = self.env['hr.leave'].search([('employee_id', '=', employee.id), ('state', '=', 'validate'), ('work_entry_type_id', 'in', kinds.work_entry_type_id.ids), ('request_date_from', '>=', min(kinds.mapped('date_from')))])
        return max(sum(kinds.mapped('number_of_days')) - sum(taken.mapped('number_of_days')), 0)

    @api.model
    def _team(self, company, first, last):
        """Rekaman beban harian minggu itu, dirata-ratakan per orang."""
        rows = self.env['clickerp.workload.snapshot'].search([('company_id', '=', company.id), ('date', '>=', first), ('date', '<=', last)])
        out = {}
        for employee, mine in rows.grouped('employee_id').items():
            known = mine.filtered(lambda r: r.wpi_status == 'ok')
            count = len(mine)
            out[employee.id] = {'wpi': sum(known.mapped('wpi')) / len(known) if known else None, 'load': sum(mine.mapped('load_seconds')) / count, 'department': employee.department_id.id,
                                'active': round(sum(mine.mapped('active_count')) / count), 'overdue': round(sum(mine.mapped('overdue_count')) / count)}
        return out

    @api.model
    def _measure(self, company, day=None):
        """Minggu lengkap terakhir sebelum `day`. Boleh diulang; yang sudah ditangani tidak kehilangan catatannya."""
        _ = self.env._
        self = self.sudo()
        policy = self.env['hcm.policy']._for(company)
        day = day or fields.Date.context_today(self)
        first = day - timedelta(days=day.weekday() + 7)
        last = first + timedelta(days=6)
        weights = {code: policy[f'load_{code}'] for code, _w, _l in LOAD}
        critical = self.env['hr.skill'].search([('hcm_critical', '=', True)])
        self = self.with_context(hcm_holders=self.env['hr.skill']._hcm_holders(company, critical) if critical else {})
        team = self._team(company, first, last)
        advice = {'wpi': _('Alihkan sebagian pekerjaannya ke rekan yang lebih longgar.'), 'share': _('Bagi pekerjaan timnya lebih merata.'), 'overtime': _('Kurangi lembur, atau ajukan tambahan orang.'),
                  'overdue': _('Tinjau pekerjaan yang lewat target bersama orangnya.'), 'leave': _('Tawarkan jadwal cuti.'), 'late': _('Tanyakan kendala jam masuknya.'), 'skill': _('Siapkan orang kedua yang menguasai keahliannya.')}
        labels = {code: label for code, _w, label in LOAD}
        for employee in self.env['hr.employee'].search([('company_id', '=', company.id), ('contract_date_start', '<=', last)]):
            found = self._factors(employee, first, last, policy, team)
            score, _known = self._index({code: value[0] for code, value in found.items()}, weights)
            rows = [{'code': code, 'label': labels[code], 'weight': weights[code], 'value': None if found.get(code, (None,))[0] is None else round(found[code][0], 1),
                     'evidence': found[code][1] if code in found else _('datanya belum ada')} for code, _w, _l in LOAD if weights[code]]
            top = max((r for r in rows if r['value']), key=lambda r: r['value'] * r['weight'], default=None)
            level = self._level(score, policy)
            vals = {'company_id': company.id, 'department_id': employee.department_id.id, 'date_to': last, 'score': score or 0.0, 'overload_level': level, 'drivers_json': rows, 'version': VERSION, 'is_latest': True,
                    'main_driver': f'{top["label"]}: {top["evidence"]}' if top else False, 'advice': advice[top['code']] if top and level not in ('normal', 'incomplete') else False}
            self.search([('employee_id', '=', employee.id), ('is_latest', '=', True), ('date_from', '!=', first)]).write({'is_latest': False})
            existing = self.search([('employee_id', '=', employee.id), ('date_from', '=', first)])
            existing.write(vals) if existing else self.create({**vals, 'employee_id': employee.id, 'date_from': first})

    @api.model
    def _cron_measure(self):
        for company in self.env['res.company'].search([]):
            if self.env['hcm.policy']._for(company).load_on:
                self._measure(company)

    # ------------------------------------------------------------------ tindakan
    def action_open_work(self):
        self.ensure_one()
        user = self.employee_id.sudo().user_id
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pekerjaan %s', self.employee_id.name), 'res_model': 'clickerp.sla.instance', 'view_mode': 'list,form',
                'domain': [('credited_user_id', '=', user.id), ('is_open', '=', True)]}

    def action_manpower(self):
        self.ensure_one()
        person = self.employee_id
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ajukan Tambahan Orang'), 'res_model': 'hcm.manpower.request', 'view_mode': 'form', 'target': 'current',
                'context': {'default_job_id': person.job_id.id, 'default_department_id': person.department_id.id, 'default_kind': 'load', 'default_reason': f'{person.name}: {self.main_driver or ""}'}}

    def action_tell_manager(self):
        self._handle(self.env._('Atasan diminta meninjau.'))
        for row in self.sudo():
            manager = row.employee_id.parent_id.user_id
            if not manager:
                raise guide_error(self.env, self.env._('Atasan %s belum diisi atau belum punya akun. Lengkapi di data karyawannya.', row.employee_id.name),
                                  'hr.open_view_employee_list_my', self.env._('Buka Data Karyawan'), res_id=row.employee_id.id)
            row.employee_id.activity_schedule('mail.mail_activity_data_todo', user_id=manager.id, date_deadline=fields.Date.add(fields.Date.context_today(self), days=3),
                                              summary=self.env._('Tinjau beban kerja %s', row.employee_id.name), note=row.advice or '')
        return True

    def action_done(self):
        self._handle(self.env._('Sudah ditinjau.'))
        return True

    def _handle(self, note):
        self.check_access('read')
        for row in self.sudo():
            row.write({'handled_by_id': self.env.uid, 'handled_note': f'{format_date(self.env, fields.Date.context_today(self))}: {note}'})
