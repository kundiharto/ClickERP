from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import AccessError

from odoo.addons.clickerp_performance.lib import intervals
from odoo.addons.clickerp_pi_core.models.util import pi_timezone

from ..lib import scoring
from .index import CONFIDENCE
from .policy import MANAGER
from .workload import STEPS

BANDS = [('normal', 'Normal'), ('elevated', 'Mulai Padat'), ('high', 'Tinggi'), ('critical', 'Kritis'), ('over', 'Melebihi Kapasitas')]
PRESENCE = [('ready', 'Tersedia'), ('leave', 'Cuti'), ('absent', 'Belum Absen'), ('leaving', 'Akan Keluar'), ('paused', 'Dihentikan Sementara'), ('off', 'Tidak Ada Jam Kerja'), ('gone', 'Akunnya Nonaktif')]
HORIZON = 7
SET_BY_MANAGER = {'base_points', 'paused_until', 'pause_reason', 'receives', 'daily_max'}


class SalesCapacity(models.Model):
    """Keadaan seorang sales sekarang: berapa bebannya, berapa kapasitasnya, dan apakah ia bisa menerima prospek. Angkanya dihitung saat dibuka."""
    _name = 'clickerp.sales.capacity'
    _description = 'Performa dan Beban Sales'
    _inherit = ['mail.thread']
    _order = 'company_id, user_name, id'
    _rec_name = 'user_id'

    user_id = fields.Many2one('res.users', 'Sales', required=True, readonly=True, index=True, ondelete='cascade')
    user_name = fields.Char(related='user_id.name', store=True, related_sudo=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True, ondelete='cascade')
    active = fields.Boolean(default=True, readonly=True)
    base_points = fields.Float('Kapasitas Khusus (poin)', tracking=True, help='Kosong berarti mengikuti aturan perusahaan. Isi lebih kecil untuk sales baru atau yang merangkap tugas lain.')
    paused_until = fields.Date('Tidak Menerima Prospek Sampai', tracking=True)
    pause_reason = fields.Char('Sebabnya', tracking=True)
    receives = fields.Boolean('Ikut Menerima Prospek', default=True, tracking=True, help='Matikan untuk ketua tim atau orang yang tidak lagi menerima prospek baru.')
    daily_max = fields.Integer('Prospek Baru per Hari', tracking=True, help='0 berarti mengikuti aturan perusahaan.')
    credit = fields.Float('Jatah', readonly=True, copy=False, groups=MANAGER, help='Jatah giliran yang terkumpul. Yang paling besar dipilih berikutnya.')
    last_picked = fields.Datetime('Terakhir Diusulkan', readonly=True, copy=False, groups=MANAGER)
    # --- beban sekarang
    points = fields.Float('Beban (poin)', compute='_compute_now', digits=(8, 1))
    count_dead = fields.Integer('Perlu Ditutup', compute='_compute_now', help='Penawaran tanpa peluang yang sudah lama lewat masa berlakunya. Tidak lagi dihitung sebagai beban.')
    count_stale = fields.Integer('Penawaran Lewat Masa Berlaku', compute='_compute_now')
    count_new = fields.Integer('Prospek Baru', compute='_compute_now')
    count_qualified = fields.Integer('Prospek Dikerjakan', compute='_compute_now')
    count_quoted = fields.Integer('Sudah Ditawari', compute='_compute_now')
    count_negotiation = fields.Integer('Negosiasi', compute='_compute_now')
    count_complex = fields.Integer('Proyek atau Nilai Besar', compute='_compute_now')
    full_points = fields.Float('Kapasitas (poin)', compute='_compute_now', digits=(8, 1))
    hours_share = fields.Float('Jam Kerja Tersedia (%)', compute='_compute_now', digits=(5, 0), help='Tujuh hari ke depan, setelah dikurangi cuti dan alokasinya di Kinerja Kerja.')
    used = fields.Float('Terpakai (%)', compute='_compute_now', digits=(6, 0))
    band = fields.Selection(BANDS, 'Tingkat Beban', compute='_compute_now')
    presence = fields.Selection(PRESENCE, 'Ketersediaan', compute='_compute_now')
    presence_note = fields.Char(compute='_compute_now')
    factor = fields.Float('Bagian Prospek (%)', compute='_compute_now', digits=(5, 0), help='Seberapa penuh orang ini bisa menerima prospek baru. Dipakai Pembagian Prospek.')
    overdue_count = fields.Integer('Tindak Lanjut Terlambat', compute='_compute_now')
    # --- hasil terakhir
    index_id = fields.Many2one('clickerp.sales.index', compute='_compute_index_id', search='_search_index_id')
    scored = fields.Boolean(related='index_id.scored')
    score = fields.Float('Indeks', related='index_id.score')
    score_30 = fields.Float('30 Hari', related='index_id.score_30')
    score_90 = fields.Float('90 Hari', related='index_id.score_90')
    coverage = fields.Float(related='index_id.coverage')
    confidence = fields.Selection(CONFIDENCE, 'Keyakinan', related='index_id.confidence')
    index_date = fields.Date('Dihitung', related='index_id.date')
    line_ids = fields.One2many(related='index_id.line_ids')
    advice = fields.Char(related='index_id.advice')
    flags = fields.Text(related='index_id.flags', groups=MANAGER)

    _once = models.Constraint('unique(user_id, company_id)', 'Sales ini sudah ada di daftar.')
    _base = models.Constraint('CHECK(base_points >= 0 AND daily_max >= 0)', 'Kapasitas dan batas hariannya tidak boleh minus.')

    # ------------------------------------------------------------------ isi daftar
    @api.model
    def _ensure(self, company):
        """Daftarnya mengikuti anggota tim penjualan. Yang keluar dari tim disembunyikan, bukan dihapus."""
        members = self.env['crm.team.member'].sudo().search([('active', '=', True), '|', ('crm_team_id.company_id', '=', company.id), ('crm_team_id.company_id', '=', False)])
        users = members.user_id.filtered(lambda u: company in u.company_ids and not u.share)
        leaders = members.crm_team_id.user_id        # ketua tim membagi, bukan menerima; bisa dinyalakan per orang
        rows = self.sudo().with_context(active_test=False).search([('company_id', '=', company.id)])
        self.sudo().with_context(mail_create_nosubscribe=True, mail_create_nolog=True).create([{'user_id': user.id, 'company_id': company.id, 'receives': user not in leaders} for user in users - rows.user_id])
        for row in rows:
            if row.active != (row.user_id in users):
                row.active = row.user_id in users
        return self.sudo().search([('company_id', '=', company.id)])

    @api.model
    def _open(self):
        """Sales langsung melihat miliknya. Ketua dan manajer melihat daftar orang yang dipimpinnya."""
        self._ensure(self.env.company)
        mine = self.search([('company_id', '=', self.env.company.id)])
        action = {'type': 'ir.actions.act_window', 'name': self.env._('Performa dan Beban'), 'res_model': self._name}
        if len(mine) == 1 and mine.user_id == self.env.user:
            return {**action, 'name': self.env._('Performa dan Beban Saya'), 'res_id': mine.id, 'views': [(False, 'form')]}
        return {**action, 'domain': [('company_id', '=', self.env.company.id)], 'views': [(False, 'list'), (False, 'form')]}

    def write(self, vals):
        if not self.env.su:
            if set(vals) & {'user_id', 'company_id', 'active', 'credit', 'last_picked'}:
                raise AccessError(self.env._('Daftarnya mengikuti anggota tim penjualan.'))
            if SET_BY_MANAGER & set(vals) and (not self.env.user.has_group(MANAGER) or self.env.user in self.user_id):
                raise AccessError(self.env._('Kapasitas diatur Manajer Penjualan, dan bukan untuk dirinya sendiri.'))
        return super().write(vals)

    # ------------------------------------------------------------------ sekarang
    @api.depends_context('uid', 'company')
    def _compute_index_id(self):
        Index = self.env['clickerp.sales.index'].sudo()
        for rec in self:
            rec.index_id = Index.search([('user_id', '=', rec.user_id.id), ('company_id', '=', rec.company_id.id)], limit=1).with_env(self.env)

    def _search_index_id(self, operator, value):
        if operator != 'in':
            return NotImplemented
        return [('user_id', 'in', self.env['clickerp.sales.index'].sudo().browse(value).user_id.ids)]

    @api.depends('base_points', 'paused_until')
    def _compute_now(self):
        for company, group in self.grouped('company_id').items():
            policy = self.env['clickerp.allocation.policy']._for(company) if company else None
            work = self.env['clickerp.sales.workload'].sudo()._measure(company, group.user_id.ids) if company else {}
            late = dict(self.env['mail.activity'].sudo()._read_group([('user_id', 'in', group.user_id.ids), ('res_model', 'in', ('crm.lead', 'pi.inquiry', 'sale.order', 'res.partner')),
                                                                      ('date_deadline', '<', company._clickerp_local_day() if company else fields.Date.today())], ['user_id'], ['__count'])) if company else {}
            for rec in group:
                now = work.get(rec.user_id.id) or {'points': 0.0, 'counts': dict.fromkeys(STEPS, 0), 'dead': 0}
                share = rec.sudo()._hours_share() if company else 1.0
                presence, note = rec.sudo()._presence(policy, share) if company else ('ready', False)
                full = (rec.base_points or policy._base()) * share if company else 0.0
                rec.points, rec.full_points, rec.hours_share = now['points'], full, 100 * share
                rec.count_dead = now['dead']
                for step in STEPS:
                    rec[f'count_{step}'] = now['counts'][step]
                rec.used = 100 * now['points'] / full if full else 100.0 if now['points'] else 0.0
                rec.band = 'normal' if not policy or rec.used < policy.band_elevated else 'elevated' if rec.used < policy.band_high else 'high' if rec.used < policy.band_critical else 'critical' if rec.used <= 100 else 'over'
                rec.presence, rec.presence_note = presence, note
                rec.factor = scoring.on_curve([(p.used, p.factor) for p in policy.sudo().curve_ids], rec.used) if policy and presence == 'ready' else 0.0
                rec.overdue_count = late.get(rec.user_id, 0)

    def _hours_share(self):
        """Jam tersedia tujuh hari ke depan dibanding jam kerja penuh perusahaan."""
        self.ensure_one()
        hours = self.env['clickerp.work.hours']
        employee = hours._employee(self.user_id, self.company_id)
        if not employee:
            return 1.0
        now = hours._now()
        calendar = self.company_id.sudo().resource_calendar_id
        if not calendar:
            return 1.0
        full = hours._seconds(calendar, now, now + timedelta(days=HORIZON))
        available, _evidence = self.env['clickerp.work.capacity.service']._available(employee, now, now + timedelta(days=HORIZON))
        return min(available / full, 1.0) if full else 0.0      # seminggu penuh libur

    def _presence(self, policy, share):
        """(keadaan, keterangan). Akun yang sedang daring tidak dianggap bukti hadir."""
        self.ensure_one()
        _, user, company, today = self.env._, self.user_id, self.company_id, self.company_id._clickerp_local_day()
        if not user.active:
            return 'gone', False
        if self.paused_until and self.paused_until >= today:
            return 'paused', _('Sampai %(d)s. %(r)s', d=fields.Date.to_string(self.paused_until), r=self.pause_reason or '')
        employee = self.env['clickerp.work.hours']._employee(user, company)
        if not employee and self.env['hr.employee'].with_context(active_test=False).search_count([('user_id', '=', user.id), ('active', '=', False)], limit=1):
            return 'gone', _('Data karyawannya sudah diarsipkan.')
        if not employee:
            return 'ready', _('Akunnya belum terhubung ke data karyawan, jadi cuti dan jam kerjanya tidak terbaca.')
        last = self._last_day(employee, today)
        if last and last - timedelta(days=policy.leaving_days) <= today:
            return 'leaving', _('Hari terakhirnya %s.', fields.Date.to_string(last))
        if self.env['clickerp.work.capacity.service']._absent(user, company):
            return 'leave', False
        if share <= 0:
            return 'off', _('Tidak ada jam kerja tujuh hari ke depan.')
        if policy.absent_rule == 'hold' and self._missing_today(employee, today):
            return 'absent', _('Biasanya absen, tetapi hari ini belum.')
        return 'ready', False

    def _last_day(self, employee, today):
        """Tanggal keluar yang akan datang. Yang sudah lewat milik karyawan aktif berarti ia pernah keluar lalu kembali."""
        days = self.env['hr.employee.departure'].search([('employee_id', '=', employee.id), ('departure_date', '>=', today)]).mapped('departure_date')
        if 'hcm.offboarding' in self.env:
            days += self.env['hcm.offboarding'].search([('employee_id', '=', employee.id), ('state', '=', 'scheduled'), ('last_day', '>=', today)]).mapped('last_day')
        return min(filter(None, days), default=None)

    def _missing_today(self, employee, today):
        """Jam kerjanya sudah berjalan satu jam, ia biasa absen, tetapi belum absen hari ini."""
        zone, hours = ZoneInfo(str(pi_timezone(self.env, self.company_id))), self.env['clickerp.work.hours']
        start = datetime.combine(today, time.min, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)
        Attendance = self.env['hr.attendance'].sudo()
        if Attendance.search_count([('employee_id', '=', employee.id), '|', ('check_in', '>=', start), ('check_out', '=', False)], limit=1):
            return False
        if not Attendance.search_count([('employee_id', '=', employee.id), ('check_in', '>=', start - timedelta(days=14))], limit=1):
            return False
        if not Attendance.search_count([('employee_id.company_id', '=', self.company_id.id), ('check_in', '>=', start)], limit=1):
            return False        # belum seorang pun absen: hari libur, atau mesin absennya belum disinkronkan
        now = hours._now()
        planned = hours._windows(employee.resource_calendar_id or self.company_id.sudo().resource_calendar_id, start, now)
        away = self.env['clickerp.work.capacity.service']._absences(employee, start, now)
        return intervals.seconds(intervals.subtract(planned, away)) >= 3600

    # ------------------------------------------------------------------ kapasitas penuh yang wajar
    @api.model
    def _learn_base(self, company):
        """Beban tengah tim menjadi titik 70%. Orang yang bebannya biasa berada di batas normal."""
        policy = self.env['clickerp.allocation.policy']._for(company)
        rows = self.sudo().search([('company_id', '=', company.id)])
        loads = [row['points'] for row in self.env['clickerp.sales.workload'].sudo()._measure(company, rows.user_id.ids).values() if row['points'] > 0]
        if len(loads) >= 3:
            target, old = max(round(scoring.middle(loads) / 0.7), 10), policy.auto_points
            policy.auto_points = target if not old else round(min(max(target, old * 0.95), old * 1.05), 1)

    def action_history(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Riwayat Indeks'), 'res_model': 'clickerp.sales.index', 'domain': [('user_id', '=', self.user_id.id), ('company_id', '=', self.company_id.id), ('scored', '=', True)],
                'views': [(False, 'graph'), (False, 'list'), (False, 'form')], 'context': {'create': False}}

    def action_open_leads(self):
        self.ensure_one()
        return self._open_docs('crm.lead', self.env._('Peluang Terbuka'), [('user_id', '=', self.user_id.id), ('won_status', '=', 'pending'), ('company_id', 'in', (False, self.company_id.id))])

    def action_open_offers(self):
        self.ensure_one()
        return self._open_docs('sale.order', self.env._('Penawaran Terbuka'), [('user_id', '=', self.user_id.id), ('state', 'in', ('draft', 'sent')), ('company_id', '=', self.company_id.id)])

    def action_open_dead(self):
        self.ensure_one()
        limit = self.company_id._clickerp_local_day() - timedelta(days=self.env['clickerp.allocation.policy']._for(self.company_id).stale_days)
        return self._open_docs('sale.order', self.env._('Penawaran yang Perlu Ditutup'), [('user_id', '=', self.user_id.id), ('state', 'in', ('draft', 'sent')), ('company_id', '=', self.company_id.id), ('opportunity_id', '=', False), ('validity_date', '<', limit)])

    def action_open_inquiries(self):
        self.ensure_one()
        return self._open_docs('pi.inquiry', self.env._('Inquiry Terbuka'), [('owner_id', '=', self.user_id.id), ('state', 'not in', ('won', 'lost', 'cancelled')), ('company_id', '=', self.company_id.id)])

    def _open_docs(self, model, name, domain):
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'domain': domain, 'views': [(False, 'list'), (False, 'form')]}
