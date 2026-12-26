"""Lima hal terpenting tiap minggu. Setiap hal membawa bukti dan daftar yang bisa dibuka; yang datanya tidak ada tidak ikut diperingkat."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_hcm.lib.text import plain

TOP = 5


class HcmBriefItem(models.Model):
    _name = 'hcm.brief.item'
    _description = 'Lima Hal Minggu Ini'
    _order = 'week desc, rank, id'
    _rec_name = 'what'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True)
    week = fields.Date('Minggu', required=True, readonly=True, index=True)
    rank = fields.Integer('Urutan', readonly=True, aggregator=None)
    code = fields.Char(required=True, readonly=True)
    what = fields.Char('Yang Terjadi', required=True, readonly=True)
    why = fields.Char('Mengapa Penting', readonly=True)
    evidence = fields.Char('Bukti', readonly=True)
    impact = fields.Char('Dampaknya', readonly=True)
    advice = fields.Char('Saran', readonly=True)
    priority = fields.Selection([('high', 'Segera'), ('medium', 'Minggu Ini'), ('low', 'Bila Sempat')], 'Prioritas', readonly=True, required=True)
    target_model = fields.Char(readonly=True)
    target_ids = fields.Json(readonly=True)
    owner_id = fields.Many2one('res.users', 'Penanggung Jawab', readonly=True, index=True)
    state = fields.Selection([('new', 'Baru'), ('doing', 'Dikerjakan'), ('done', 'Selesai'), ('dismissed', 'Dilewati')], 'Status', default='new', required=True, readonly=True, index=True)

    _once = models.Constraint('unique(company_id, week, code)', 'Hal yang sama cukup sekali seminggu.')

    # ------------------------------------------------------------------ tombol
    def action_open(self):
        self.ensure_one()
        if self.target_model not in self.env:
            raise UserError(self.env._('Datanya sudah tidak ada.'))
        return {'type': 'ir.actions.act_window', 'name': self.what, 'res_model': self.target_model, 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': [('id', 'in', self.target_ids or [])]}

    def _move(self, state, **vals):
        self.check_access('read')
        self.sudo().write({'state': state, **vals})
        return True

    def action_take(self):
        return self._move('doing', owner_id=self.env.uid)

    def action_done(self):
        return self._move('done', owner_id=self.env.uid)

    def action_dismiss(self):
        return self._move('dismissed', owner_id=self.env.uid)

    # ------------------------------------------------------------------ menyusun
    @api.model
    def _cron_prepare(self):
        for company in self.env['res.company'].search([]):
            if self.env['hcm.policy']._for(company).brief_on:
                self._prepare(company)

    @api.model
    def _prepare(self, company, day=None):
        """Dihitung ulang kapan saja: hal yang sudah diambil orang tidak ditimpa, dan yang masih dikerjakan terbawa dengan penanggung jawabnya."""
        day = day or fields.Date.context_today(self)
        week = day - timedelta(days=day.weekday())
        found = sorted((item for name in self._sources() if (item := getattr(self, f'_find_{name}')(company, day))), key=lambda item: -item['score'])[:TOP]
        now = self.search([('company_id', '=', company.id), ('week', '=', week)])
        now.filtered(lambda i: i.state == 'new').unlink()
        kept = {i.code: i for i in now.exists()}
        for rank, item in enumerate(found, 1):
            score, records = item.pop('score'), item.pop('records')
            if item['code'] in kept:
                kept[item['code']].rank = rank
                continue
            if len(kept) >= TOP:
                break
            last = self.search([('company_id', '=', company.id), ('week', '<', week), ('week', '>=', week - timedelta(days=14)), ('code', '=', item['code']), ('state', '=', 'doing')], limit=1)
            kept[item['code']] = self.create({**item, 'company_id': company.id, 'week': week, 'rank': rank, 'priority': 'high' if score >= 80 else 'medium' if score >= 50 else 'low', 'target_model': records._name,
                                              'target_ids': records.ids, 'owner_id': last.owner_id.id, 'state': 'doing' if last else 'new'})
        return self.browse([i.id for i in kept.values()])

    @api.model
    def _sources(self):
        return ['ending', 'load', 'skill', 'attendance', 'overtime', 'leaving', 'late_start', 'assets', 'certificate', 'offers', 'pulse']

    def _find_ending(self, company, day):
        _, last = self.env._, day + timedelta(days=30)
        people = self.env['hr.employee'].search([('company_id', '=', company.id), '|', '&', ('contract_date_end', '>=', day), ('contract_date_end', '<=', last), '&', ('trial_date_end', '>=', day), ('trial_date_end', '<=', last)])
        if not people:
            return None
        nearest = min(d for p in people for d in (p.contract_date_end, p.trial_date_end) if d and day <= d <= last)
        return {'code': 'ending', 'score': 95 if (nearest - day).days <= 7 else 75, 'records': people, 'what': _('%s kontrak atau masa percobaan berakhir dalam 30 hari', len(people)),
                'why': _('Kontrak yang lewat tanpa keputusan membuat status karyawannya tidak jelas.'), 'evidence': _('Yang terdekat %(day)s: %(who)s', day=nearest.strftime('%d/%m/%Y'), who=', '.join(people[:3].mapped('name'))),
                'impact': _('%s orang menunggu kepastian', len(people)), 'advice': _('Putuskan perpanjangan atau hasil masa percobaannya bersama atasan.')}

    def _find_load(self, company, day):
        _ = self.env._
        rows = self.env['hcm.workload.signal'].search([('company_id', '=', company.id), ('is_latest', '=', True)])
        heavy = rows.filtered(lambda r: r.overload_level in ('high', 'critical') and not r.handled_by_id)
        if not heavy:
            return None
        worst = heavy.sorted('score', reverse=True)[0]
        return {'code': 'load', 'score': 90 if 'critical' in heavy.mapped('overload_level') else 65, 'records': heavy, 'what': _('%(high)s dari %(all)s orang berbeban tinggi', high=len(heavy), all=len(rows)),
                'why': _('Beban tinggi yang lama biasanya diikuti pekerjaan terlambat dan lembur.'), 'evidence': _('Tertinggi: %(who)s, terutama karena %(why)s', who=worst.employee_id.name, why=(worst.main_driver or '-').lower()),
                'impact': _('Pekerjaan mereka berisiko lewat target'), 'advice': _('Bagi ulang pekerjaannya, atau ajukan tambahan orang bila seluruh timnya penuh.')}

    def _find_skill(self, company, day):
        _ = self.env._
        holders = self.env['hr.skill']._hcm_holders(company)
        thin = self.env['hr.skill'].search([('hcm_critical', '=', True)]).filtered(lambda s: len(holders.get(s, [])) < s.hcm_min_people)
        if not thin:
            return None
        single = thin.filtered(lambda s: len(holders.get(s, [])) <= 1)
        return {'code': 'skill', 'score': 70 if single else 50, 'records': thin, 'what': _('%s keahlian penting dikuasai terlalu sedikit orang', len(thin)), 'why': _('Bila orangnya cuti atau keluar, pekerjaannya berhenti.'),
                'evidence': ', '.join(_('%(skill)s: %(count)s orang', skill=s.name, count=len(holders.get(s, []))) for s in thin[:3]), 'impact': _('%s keahlian hanya bergantung pada satu orang atau kurang', len(single)),
                'advice': _('Jadwalkan pendampingan dengan orang yang sudah menguasainya.')}

    def _find_attendance(self, company, day):
        _ = self.env._
        rows = self.env['hcm.attendance.issue'].search([('company_id', '=', company.id), ('state', '=', 'open')])
        if len(rows) < 3:
            return None
        return {'code': 'attendance', 'score': min(40 + len(rows), 85), 'records': rows, 'what': _('%s masalah absensi belum diselesaikan', len(rows)), 'why': _('Potongan dan lembur dihitung dari absensi.'),
                'evidence': _('%(people)s karyawan, tertua %(day)s', people=len(rows.employee_id), day=min(rows.mapped('date')).strftime('%d/%m/%Y')), 'impact': _('Gaji bulan ini bisa keliru'), 'advice': _('Selesaikan sebelum penggajian disiapkan.')}

    def _find_overtime(self, company, day):
        if 'hr.overtime.request' not in self.env:
            return None
        _ = self.env._
        read = lambda start, end: self.env['hr.overtime.request'].search([('employee_id.company_id', '=', company.id), ('state', '=', 'approved'), ('date', '>', start), ('date', '<=', end)])  # noqa: E731
        now, before = read(day - timedelta(days=28), day), read(day - timedelta(days=56), day - timedelta(days=28))
        have, had = sum(now.mapped('hours')), sum(before.mapped('hours'))
        if not had or have < had * 1.25 or have < 10:
            return None
        return {'code': 'overtime', 'score': 60 if have < had * 2 else 75, 'records': now, 'what': _('Lembur naik %s%% dalam empat minggu', f'{100 * (have - had) / had:.0f}'), 'why': _('Kenaikan yang menetap berarti kapasitasnya kurang.'),
                'evidence': _('%(now)s jam, sebelumnya %(before)s jam', now=plain(have), before=plain(had)), 'impact': _('%s orang mengambil lembur', len(now.employee_id)), 'advice': _('Periksa departemen yang paling banyak lembur, lalu coba di Simulasi Tim.')}

    def _find_leaving(self, company, day):
        _ = self.env._
        rows = self.env['hcm.offboarding'].search([('company_id', '=', company.id), ('state', 'in', ('draft', 'scheduled')), ('last_day', '!=', False), ('last_day', '<=', day + timedelta(days=30))])
        if not rows:
            return None
        nearest = min(rows.mapped('last_day'))
        return {'code': 'leaving', 'score': 88 if nearest <= day + timedelta(days=7) else 68, 'records': rows, 'what': _('%s karyawan segera keluar', len(rows)), 'why': _('Pekerjaan dan pelanggannya perlu penerima sebelum hari terakhir.'),
                'evidence': _('Terdekat %(day)s: %(who)s', day=nearest.strftime('%d/%m/%Y'), who=', '.join(rows[:3].employee_id.mapped('name'))), 'impact': _('Pekerjaan yang belum dialihkan bisa terhenti'), 'advice': _('Selesaikan pengalihan di Keluar Kerja.')}

    def _find_late_start(self, company, day):
        _ = self.env._
        rows = self.env['hcm.onboarding'].search([('company_id', '=', company.id), ('state', '=', 'open'), ('date_due', '<', day)])
        if not rows:
            return None
        return {'code': 'late_start', 'score': 55, 'records': rows, 'what': _('%s karyawan baru belum selesai langkah masuk kerjanya', len(rows)), 'why': _('Data dan akses yang belum lengkap menahan pekerjaan dan gajinya.'),
                'evidence': ', '.join(f'{r.employee_id.name} {r.progress}%' for r in rows[:3]), 'impact': _('Lewat dari target selesainya'), 'advice': _('Buka langkah yang tersisa dan tagih penanggung jawabnya.')}

    def _find_assets(self, company, day):
        _ = self.env._
        rows = self.env['hcm.asset.handover'].search([('company_id', '=', company.id), ('state', '=', 'held'), ('date_due', '<', day)])
        if not rows:
            return None
        return {'code': 'assets', 'score': 58, 'records': rows, 'what': _('%s barang kantor terlambat dikembalikan', len(rows)), 'why': _('Makin lama, makin sulit ditagih.'), 'evidence': ', '.join(f'{r.equipment_id.name} ({r.employee_id.name})' for r in rows[:3]),
                'impact': _('%s orang masih memegangnya', len(rows.employee_id)), 'advice': _('Hubungi pemegangnya dan catat pengembaliannya.')}

    def _find_certificate(self, company, day):
        _, days = self.env._, self.env['hcm.policy']._for(company).certificate_days
        rows = self.env['hr.employee.skill'].search([('employee_id.company_id', '=', company.id), ('employee_id.active', '=', True), ('skill_type_id.is_certification', '=', True), ('valid_to', '>=', day), ('valid_to', '<=', day + timedelta(days=days))])
        if not rows:
            return None
        return {'code': 'certificate', 'score': 52, 'records': rows, 'what': _('%(count)s sertifikat habis dalam %(days)s hari', count=len(rows), days=days), 'why': _('Pekerjaan yang mensyaratkannya tidak boleh dikerjakan setelah habis.'),
                'evidence': ', '.join(f'{r.skill_id.name} ({r.employee_id.name})' for r in rows[:3]), 'impact': _('%s orang perlu memperbarui', len(rows.employee_id)), 'advice': _('Setujui usulan pelatihannya dan jadwalkan perpanjangan.')}

    def _find_offers(self, company, day):
        _ = self.env._
        rows = self.env['hr.applicant'].search([('company_id', '=', company.id), ('hcm_state', '=', 'offering'), ('date_last_stage_update', '<', day - timedelta(days=7))])
        if not rows:
            return None
        return {'code': 'offers', 'score': 62, 'records': rows, 'what': _('%s penawaran kerja belum dijawab lebih dari seminggu', len(rows)), 'why': _('Pelamar yang menunggu lama biasanya menerima tawaran lain.'), 'evidence': ', '.join(filter(None, rows[:3].mapped('partner_name'))),
                'impact': _('Posisi: %s', ', '.join(rows.job_id.mapped('name')) or '-'), 'advice': _('Hubungi pelamarnya, lalu isi jawabannya.')}

    def _find_pulse(self, company, day):
        _ = self.env._
        pulse = self.env['hcm.pulse'].search([('company_id', '=', company.id), ('state', '=', 'closed'), ('result_state', '=', 'ready'), ('closed_on', '>=', day - timedelta(days=28))], limit=1)
        rows = pulse.result_ids.filtered(lambda r: not r.group_name and r.status == 'available').sorted('favorable')
        if not rows or rows[0].favorable >= 60:
            return None
        return {'code': 'pulse', 'score': 72, 'records': pulse, 'what': _('Hanya %(rate)s%% setuju: “%(question)s”', rate=f'{rows[0].favorable:.0f}', question=rows[0].question_id.name), 'why': _('Ini jawaban terendah di survei terakhir.'),
                'evidence': _('%(count)s penjawab, rata-rata %(mean)s dari 5', count=rows[0].count, mean=plain(rows[0].average, 1)), 'impact': _('Berlaku untuk seluruh perusahaan'), 'advice': _('Bahas bersama para atasan, lalu sampaikan tindak lanjutnya kepada karyawan.')}
