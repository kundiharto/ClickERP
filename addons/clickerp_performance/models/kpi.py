"""Tata kelola KPI: profil berversi, penetapan, dan target."""
from odoo import api, fields, models
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal
from odoo.exceptions import AccessError, UserError, ValidationError

from ..lib.scoring import CLASSES

CLASS_LABELS = [('insufficient_sample', 'Data Belum Cukup'), ('process_wait', 'Proses Menunggu'), ('overload_risk', 'Risiko Beban Berlebih'),
                ('coaching_needed', 'Perlu Pendampingan'), ('healthy', 'Sehat')]
QUALITY = [('reopen_rate', 'Dibuka Lagi'), ('rework_rate', 'Dikerjakan Ulang'), ('rejection_rate', 'Ditolak'), ('validated_rate', 'Penyelesaian Tervalidasi'),
           ('omni_resolution_rate', 'Percakapan Terselesaikan (OmniCRM)')]
HIGHER = {'validated_rate', 'omni_resolution_rate'}


class KpiProfile(models.Model):
    _name = 'clickerp.kpi.profile'
    _description = 'Profil KPI'
    _inherit = ['mail.thread']
    _order = 'sequence, id'

    name = fields.Char('Profil', required=True, tracking=True)
    code = fields.Char('Kode', copy=False)
    sequence = fields.Integer(default=10)
    active = fields.Boolean('Aktif', default=True, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', help='Kosong = semua perusahaan.')
    description = fields.Text('Untuk Siapa')
    version_ids = fields.One2many('clickerp.kpi.profile.version', 'profile_id', 'Versi')
    assignment_ids = fields.One2many('clickerp.kpi.assignment', 'profile_id', 'Penetapan')
    current_version_id = fields.Many2one('clickerp.kpi.profile.version', 'Versi Berlaku', compute='_compute_current')

    _code = models.UniqueIndex('(code) WHERE code IS NOT NULL', 'Kode profil harus unik.')

    @api.depends('version_ids.state')
    def _compute_current(self):
        for rec in self:
            rec.current_version_id = rec.version_ids.filtered(lambda v: v.state == 'active')[:1]

    def action_new_version(self):
        self.ensure_one()
        draft = self.version_ids.filtered(lambda v: v.state in ('draft', 'submitted'))[:1]
        if not draft:
            draft = self.current_version_id.copy({}) if self.current_version_id else self.version_ids.create({'profile_id': self.id})
        return {'type': 'ir.actions.act_window', 'res_model': draft._name, 'res_id': draft.id, 'view_mode': 'form'}

    @api.model
    def _fallback_code(self, employee):
        """Kode profil bila tidak ada penetapan. Modul peran mengisinya menurut peran pengguna."""
        return 'umum'

    @api.model
    def _profile_for(self, employee, day):
        """Karyawan → jabatan → departemen dan induknya → menurut peran."""
        Assignment = self.env['clickerp.kpi.assignment'].sudo()
        dates = [('profile_id.active', '=', True), ('company_id', 'in', (employee.company_id.id, False)), ('date_from', '<=', day), '|', ('date_to', '=', False), ('date_to', '>=', day)]
        targets = [('employee_id', employee.id)] if employee else []
        if employee.job_id:
            targets.append(('job_id', employee.job_id.id))
        node = employee.department_id
        while node:
            targets.append(('department_id', node.id))
            node = node.parent_id
        for field, value in targets:
            found = Assignment.search([*dates, (field, '=', value)], limit=1)
            if found:
                return found.profile_id
        return self.sudo().search([('code', '=', self._fallback_code(employee))], limit=1)

    @api.model
    def _version_for(self, employee, day):
        return self._profile_for(employee.sudo(), day)._version_at(day)

    def _version_at(self, day):
        return self.sudo().version_ids.filtered(lambda v: v.state in ('active', 'retired') and v.date_from <= day and (not v.date_to or v.date_to > day))[:1]


class KpiProfileVersion(models.Model):
    _name = 'clickerp.kpi.profile.version'
    _description = 'Versi Profil KPI'
    _inherit = ['mail.thread']
    _order = 'profile_id, version desc'

    profile_id = fields.Many2one('clickerp.kpi.profile', 'Profil', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='profile_id.company_id', store=True)
    version = fields.Integer('Versi', readonly=True, copy=False)
    state = fields.Selection([('draft', 'Draf'), ('submitted', 'Menunggu Persetujuan'), ('active', 'Berlaku'), ('retired', 'Digantikan')], 'Status', default='draft', required=True,
                             readonly=True, copy=False, tracking=True)
    date_from = fields.Date('Berlaku Mulai', readonly=True, copy=False)
    date_to = fields.Date('Berlaku Sampai', readonly=True, copy=False)
    speed_weight = fields.Float('Bobot Kecepatan (%)', default=40)
    throughput_weight = fields.Float('Bobot Produktivitas (%)', default=30)
    quality_weight = fields.Float('Bobot Kualitas (%)', default=30)
    speed_target = fields.Float('Target Kecepatan (%)', default=80, help='Di bawah ini muncul tanda "Perlu Pendampingan".')
    utilization_target = fields.Float('Target Pemakaian Kapasitas (%)', default=70, help='Output penuh = kapasitas × persen ini. Sisanya untuk hal tak terduga.')
    min_sample = fields.Integer('Sampel Minimum', default=5, help='Di bawah jumlah ini median, P90, dan nilai gabungan tidak ditampilkan.')
    overload_threshold = fields.Float('Batas Beban', default=1.25, help='Beban berlebih bila indeks beban di atas angka ini.')
    waiting_threshold = fields.Float('Batas Menunggu (%)', default=50, help='Proses dianggap menunggu bila rasionya di atas angka ini.')
    horizon_days = fields.Integer('Cakrawala Beban (hari)', default=7)
    missing_rule = fields.Selection([('withhold', 'Tahan nilai gabungan'), ('renormalize', 'Bagi ulang bobotnya, dan catat')], 'Bila Ada Komponen Kosong', default='withhold', required=True)
    classification_order = fields.Char('Urutan Klasifikasi', default=','.join(CLASSES), help='Yang disebut lebih dulu menjadi klasifikasi utama. Sinyal lain tetap disimpan.')
    process_ids = fields.Many2many('clickerp.work.process', 'clickerp_kpi_version_process_rel', 'version_id', 'process_id', 'Proses yang Dinilai', help='Kosong = semua proses.')
    quality_line_ids = fields.One2many('clickerp.kpi.quality.line', 'version_id', 'Indikator Kualitas', copy=True, default=lambda s: s._default_quality())
    note = fields.Text('Alasan Perubahan')
    submitted_by_id = fields.Many2one('res.users', 'Diajukan Oleh', readonly=True, copy=False)
    approved_by_id = fields.Many2one('res.users', 'Disetujui Oleh', readonly=True, copy=False)

    _version = models.Constraint('unique(profile_id, version)', 'Nomor versi harus unik.')
    _weights = models.Constraint('CHECK(speed_weight > 0 AND throughput_weight > 0 AND quality_weight > 0 AND abs(speed_weight + throughput_weight + quality_weight - 100) < 0.001)',
                                 'Bobot kecepatan, produktivitas, dan kualitas harus terisi dan berjumlah 100%.')
    _limits = models.Constraint('CHECK(min_sample > 0 AND overload_threshold > 0 AND horizon_days BETWEEN 1 AND 60 AND utilization_target > 0 AND utilization_target <= 100 '
                                'AND speed_target BETWEEN 0 AND 100 AND waiting_threshold BETWEEN 0 AND 100)', 'Periksa batasnya: ada yang nol, negatif, atau lebih dari 100%.')
    _one_active = models.UniqueIndex("(profile_id) WHERE state = 'active'", 'Hanya satu versi yang boleh berlaku.')

    @api.model
    def _default_quality(self):
        return [(0, 0, {'metric': 'reopen_rate', 'weight': 1, 'limit': 20}), (0, 0, {'metric': 'rework_rate', 'weight': 1, 'limit': 30}), (0, 0, {'metric': 'rejection_rate', 'weight': 1, 'limit': 30})]

    @api.depends('profile_id.name', 'version')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.profile_id.name or ""} v{rec.version}'

    @api.constrains('classification_order')
    def _check_order(self):
        for rec in self:
            unknown = set(rec._order_list()) - set(CLASSES)
            if unknown:
                raise ValidationError(self.env._('Klasifikasi tidak dikenal: %(u)s. Pilihan: %(c)s.', u=', '.join(sorted(unknown)), c=', '.join(CLASSES)))

    def _order_list(self):
        return [c.strip() for c in (self.classification_order or '').split(',') if c.strip()]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            last = self.sudo().search([('profile_id', '=', vals.get('profile_id'))], order='version desc', limit=1)
            vals['version'] = last.version + 1
            if not is_internal(self.env):
                vals['state'] = 'draft'
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env) and ('state' in vals or any(v.state != 'draft' for v in self)):
            raise UserError(self.env._('Versi yang sudah diajukan atau berlaku tidak dapat diubah. Klik "Buat Versi Baru".'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_draft_only(self):
        if any(v.state != 'draft' for v in self):
            raise UserError(self.env._('Hanya draf yang dapat dihapus.'))

    def action_submit(self):
        self.check_access('write')
        for rec in self.filtered(lambda v: v.state == 'draft'):
            if not rec.quality_line_ids:
                raise UserError(self.env._('Tambahkan minimal satu indikator kualitas.'))
            internal(rec).write({'state': 'submitted', 'submitted_by_id': self.env.uid})
        return True

    def action_back_to_draft(self):
        self.check_access('write')
        internal(self.filtered(lambda v: v.state == 'submitted')).write({'state': 'draft'})
        return True

    def action_approve(self):
        if not self.env.user.has_group('clickerp_performance.group_kpi_policies'):
            raise AccessError(self.env._('Hanya Direktur atau pengelola kebijakan yang dapat menyetujui profil KPI.'))
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.state != 'submitted':
                raise UserError(self.env._('Ajukan dulu versinya.'))
            old = rec.profile_id.version_ids.filtered(lambda v: v.state == 'active')
            internal(old).write({'state': 'retired', 'date_to': today})
            old.flush_recordset()
            internal(rec).write({'state': 'active', 'date_from': today, 'approved_by_id': self.env.uid})
            rec.profile_id.message_post(body=self.env._('Versi %(v)s disetujui dan berlaku. %(n)s', v=rec.version, n=rec.note or ''))
        return True


class KpiQualityLine(models.Model):
    _name = 'clickerp.kpi.quality.line'
    _description = 'Indikator Kualitas'
    _order = 'sequence, id'

    version_id = fields.Many2one('clickerp.kpi.profile.version', required=True, index=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    metric = fields.Selection(QUALITY, 'Indikator', required=True)
    direction = fields.Selection([('lower', 'Makin kecil makin baik'), ('higher', 'Makin besar makin baik')], 'Arah', compute='_compute_direction', store=True)
    weight = fields.Float('Bobot', default=1)
    limit = fields.Float('Batas (%)', default=20, help='Makin kecil makin baik: pada angka ini nilainya 0. Makin besar makin baik: pada angka ini nilainya 100.')

    _metric = models.Constraint('unique(version_id, metric)', 'Indikator yang sama cukup sekali.')
    _positive = models.Constraint('CHECK(weight > 0 AND "limit" > 0)', 'Bobot dan batas harus lebih dari nol.')

    @api.depends('metric')
    def _compute_direction(self):
        for rec in self:
            rec.direction = 'higher' if rec.metric in HIGHER else 'lower'

    def _guard(self):
        if not is_internal(self.env) and any(line.version_id.state != 'draft' for line in self):
            raise UserError(self.env._('Indikator versi yang sudah diajukan atau berlaku tidak dapat diubah.'))

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._guard()
        return lines

    def write(self, vals):
        self._guard()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_guard(self):
        self._guard()


class KpiAssignment(models.Model):
    _name = 'clickerp.kpi.assignment'
    _description = 'Penetapan Profil KPI'
    _inherit = ['mail.thread']
    _order = 'date_from desc, id desc'
    _rec_name = 'profile_id'

    profile_id = fields.Many2one('clickerp.kpi.profile', 'Profil KPI', required=True, index=True, ondelete='cascade', tracking=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', index='btree_not_null', tracking=True)
    job_id = fields.Many2one('hr.job', 'Jabatan', index='btree_not_null', tracking=True)
    department_id = fields.Many2one('hr.department', 'Departemen', index='btree_not_null', tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)
    date_from = fields.Date('Mulai', required=True, default=fields.Date.context_today, tracking=True)
    date_to = fields.Date('Sampai', tracking=True)

    _one_target = models.Constraint('CHECK((employee_id IS NOT NULL)::int + (job_id IS NOT NULL)::int + (department_id IS NOT NULL)::int = 1)',
                                    'Isi tepat satu: karyawan, jabatan, atau departemen.')
    _dates = models.Constraint('CHECK(date_to IS NULL OR date_to >= date_from)', 'Tanggal sampai tidak boleh sebelum mulai.')


class KpiTarget(models.Model):
    _name = 'clickerp.kpi.target'
    _description = 'Target Kinerja'
    _inherit = ['mail.thread']
    _order = 'date_from desc, id desc'

    name = fields.Char(compute='_compute_name')
    metric = fields.Selection([('speed', 'Kecepatan (%)'), ('utilization', 'Pemakaian Kapasitas (%)'), ('quality', 'Kualitas'), ('composite', 'Nilai Gabungan')], 'Ukuran', required=True, default='speed', tracking=True)
    value = fields.Float('Target', required=True, tracking=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', index='btree_not_null', tracking=True)
    job_id = fields.Many2one('hr.job', 'Jabatan', index='btree_not_null', tracking=True)
    department_id = fields.Many2one('hr.department', 'Departemen', index='btree_not_null', tracking=True, help='Karyawan, jabatan, dan departemen kosong = seluruh perusahaan.')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    date_from = fields.Date('Berlaku Mulai', required=True, default=fields.Date.context_today, tracking=True, help='Tidak bisa berlaku mundur.')
    date_to = fields.Date('Berlaku Sampai', readonly=True)
    state = fields.Selection([('proposed', 'Diusulkan'), ('approved', 'Berlaku'), ('rejected', 'Ditolak'), ('retired', 'Digantikan')], 'Status', default='proposed', required=True, readonly=True, tracking=True, copy=False)
    reason = fields.Char('Alasan')
    decided_by_id = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True, copy=False)

    _value = models.Constraint('CHECK(value > 0 AND value <= 100)', 'Target harus di antara 0 dan 100.')
    _scope = models.Constraint('CHECK((employee_id IS NOT NULL)::int + (job_id IS NOT NULL)::int + (department_id IS NOT NULL)::int <= 1)', 'Isi paling banyak satu: karyawan, jabatan, atau departemen.')

    @api.depends('metric', 'employee_id', 'job_id', 'department_id')
    def _compute_name(self):
        labels = dict(self._fields['metric'].selection)
        for rec in self:
            rec.name = f'{labels.get(rec.metric, "")} · {rec.employee_id.name or rec.job_id.name or rec.department_id.name or self.env._("Seluruh perusahaan")}'

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            for vals in vals_list:
                vals['state'] = 'proposed'
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env) and ('state' in vals or any(t.state != 'proposed' for t in self)):
            raise UserError(self.env._('Target yang sudah diputuskan tidak dapat diubah. Usulkan target baru.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_proposed_only(self):
        if any(t.state != 'proposed' for t in self):
            raise UserError(self.env._('Target yang sudah diputuskan tidak dapat dihapus.'))

    def _check_right(self):
        if not self.env.user.has_group('clickerp_performance.group_kpi_targets'):
            raise AccessError(self.env._('Anda tidak berhak memutuskan target.'))
        if any(t.state != 'proposed' for t in self):
            raise UserError(self.env._('Target ini sudah diputuskan.'))

    def action_approve(self):
        self._check_right()
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.employee_id.user_id == self.env.user and not self.env.user.has_group('clickerp_performance.group_kpi_policies'):
                raise UserError(self.env._('Target untuk diri sendiri diputuskan orang lain.'))
            start = max(rec.date_from, today)
            same = self.sudo().search([('state', '=', 'approved'), ('metric', '=', rec.metric), ('employee_id', '=', rec.employee_id.id), ('job_id', '=', rec.job_id.id),
                                       ('department_id', '=', rec.department_id.id), ('company_id', '=', rec.company_id.id)])
            internal(same).write({'state': 'retired', 'date_to': start})
            internal(rec).write({'state': 'approved', 'date_from': start, 'decided_by_id': self.env.uid})
        return True

    def action_reject(self):
        self._check_right()
        internal(self).write({'state': 'rejected', 'decided_by_id': self.env.uid})
        return True

    @api.model
    def _value_for(self, metric, employee, day, default, department=None):
        domain = [('state', 'in', ('approved', 'retired')), ('metric', '=', metric), ('company_id', '=', (employee.company_id or self.env.company).id), ('date_from', '<=', day),
                  '|', ('date_to', '=', False), ('date_to', '>', day)]
        scopes = [('employee_id', employee.id)] if employee else []
        if employee.job_id:
            scopes.append(('job_id', employee.job_id.id))
        node = department or employee.department_id
        while node:
            scopes.append(('department_id', node.id))
            node = node.parent_id
        for field, value in scopes:
            found = self.sudo().search([*domain, (field, '=', value)], limit=1)
            if found:
                return found.value
        found = self.sudo().search([*domain, ('employee_id', '=', False), ('job_id', '=', False), ('department_id', '=', False)], limit=1)
        return found.value or default
