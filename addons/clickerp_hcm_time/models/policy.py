from odoo import api, fields, models
from odoo.exceptions import ValidationError

MONTHS = [(str(i), name) for i, name in enumerate(['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'], 1)]


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    setup_step = fields.Selection(selection_add=[('onboarding',), ('attendance', 'Absensi'), ('leave', 'Cuti'), ('offboarding',)],
                                  ondelete={'attendance': 'set default', 'leave': 'set default'})

    # Absensi
    self_edit_lock = fields.Boolean('Ubah Absensi Sendiri Lewat Pengajuan', default=True, tracking=True,
                                    help='Bila menyala, karyawan tidak bisa mengubah jam absennya langsung. Ia mengajukan Koreksi Absensi yang diputuskan atasannya.')
    correction_days = fields.Integer('Batas Pengajuan Koreksi (hari)', default=14, required=True, tracking=True, help='Bagian SDM tetap bisa mengajukan untuk tanggal yang lebih lama.')
    day_cutoff = fields.Float('Pergantian Hari Kerja (jam)', default=4.0, required=True, tracking=True, help='Absen sebelum jam ini dihitung milik hari sebelumnya, misalnya pulang lewat tengah malam.')
    punch_gap = fields.Integer('Abaikan Absen Berulang (menit)', default=5, required=True, tracking=True, help='Menempelkan jari beberapa kali dalam rentang ini dihitung sekali.')
    open_hours = fields.Integer('Anggap Lupa Absen Keluar Setelah (jam)', default=16, required=True, tracking=True)
    late_repeat_count = fields.Integer('Terlambat Berulang (kali)', default=3, required=True, tracking=True, help='0 berarti tidak dipantau.')
    late_repeat_days = fields.Integer('Dalam (hari)', default=30, required=True, tracking=True)
    location_mode = fields.Selection([('off', 'Tidak dicatat'), ('record', 'Dicatat saja'), ('area', 'Dicatat dan dicocokkan dengan Area Absen')], 'Lokasi Saat Absen', default='off', required=True, tracking=True,
                                     help='Lokasi hanya dicatat pada saat menekan tombol absen, dan hanya bila karyawannya sudah menyetujui. Lokasi berasal dari perangkat karyawan, jadi bisa saja dipalsukan.')
    area_rule = fields.Selection([('warn', 'Tetap diterima, ditandai untuk diperiksa'), ('block', 'Ditolak')], 'Absen di Luar Area', default='warn', required=True, tracking=True)
    area_ids = fields.One2many('hcm.work.area', 'policy_id', 'Area Absen')
    location_notice = fields.Text('Pemberitahuan Lokasi', default=lambda s: s.env._('Lokasi perangkat dicatat hanya saat Anda menekan tombol absen masuk atau keluar, untuk memastikan tempat kerja. '
                                                                                  'Lokasi tidak dilacak di luar itu dan hanya dilihat bagian SDM serta atasan Anda. Persetujuan bisa ditarik kapan saja.'))

    # Cuti
    leave_self_approve = fields.Boolean('Boleh Menyetujui Cuti Sendiri', tracking=True, help='Bila mati, cuti selalu disetujui orang lain, juga cuti petugas SDM.')
    team_leave_rule = fields.Selection([('off', 'Tidak diperiksa'), ('warn', 'Ingatkan penyetuju'), ('block', 'Tidak bisa disetujui')], 'Terlalu Banyak yang Cuti', default='warn', required=True, tracking=True)
    team_leave_percent = fields.Integer('Batas Tim yang Cuti Bersamaan (%)', default=30, required=True, tracking=True)
    team_leave_min = fields.Integer('Berlaku untuk Tim Sedikitnya (orang)', default=4, required=True, tracking=True)
    substitute_mode = fields.Selection([('chosen_or_manager', 'Yang dipilih saat mengajukan cuti; bila kosong, atasannya'), ('manager', 'Selalu atasannya'),
                                        ('chosen_only', 'Hanya bila dipilih saat mengajukan cuti'), ('off', 'Tidak otomatis')], 'Pengganti Penyetuju Selama Cuti', default='chosen_or_manager', required=True, tracking=True)
    annual_type_id = fields.Many2one('hr.work.entry.type', 'Jenis Cuti Tahunan', domain="[('count_as', '=', 'absence'), ('requires_allocation', '=', True)]", tracking=True)
    annual_days = fields.Float('Hak Cuti Setahun (hari)', default=12, required=True, tracking=True)
    annual_after_months = fields.Integer('Didapat Setelah Bekerja (bulan)', default=12, required=True, tracking=True)
    annual_prorate = fields.Boolean('Sebanding Sisa Tahun Pertama', tracking=True, help='Bila menyala, hak pada tahun pertama dihitung sebanding bulan yang tersisa. Bila mati, langsung penuh.')
    carry_days = fields.Float('Sisa Cuti yang Dibawa (hari)', default=0, required=True, tracking=True, help='Paling banyak sekian hari dari sisa tahun lalu. 0 berarti sisa cuti hangus.')
    carry_month = fields.Selection(MONTHS, 'Sisa Cuti Berlaku Sampai Akhir', default='3', required=True, tracking=True)
    annual_auto = fields.Boolean('Beri Hak Cuti Otomatis', tracking=True, help='Diperiksa setiap hari: karyawan yang sudah berhak langsung mendapat hak cutinya untuk tahun berjalan.')
    leave_document_days = fields.Integer('Batas Menyusulkan Berkas Cuti (hari)', default=3, required=True, tracking=True,
                                         help='Untuk jenis cuti yang mewajibkan berkas, misalnya surat dokter. Dihitung dari hari pertama cutinya. Karyawan diingatkan sejak mengajukan; setelah batas ini, yang belum lengkap juga tampil di Pekerjaan Saya bagian SDM.')
    joint_leave_rule = fields.Selection([('holiday', 'Libur, tidak memotong cuti'), ('deduct', 'Libur, memotong cuti tahunan'), ('work', 'Tetap masuk')], 'Cuti Bersama', default='holiday', required=True, tracking=True)

    _time_numbers = models.Constraint(
        'CHECK(correction_days >= 1 AND day_cutoff >= 0 AND day_cutoff < 12 AND punch_gap BETWEEN 0 AND 120 AND open_hours BETWEEN 1 AND 48 AND late_repeat_count >= 0 AND late_repeat_days >= 1 '
        'AND team_leave_percent BETWEEN 1 AND 100 AND team_leave_min >= 1 AND annual_days >= 0 AND annual_after_months >= 0 AND carry_days >= 0)',
        'Periksa angka absensi dan cuti: tidak boleh negatif, pergantian hari sebelum jam 12, dan persentase antara 1 dan 100.')

    _document_days = models.Constraint('CHECK(leave_document_days BETWEEN 0 AND 90)', 'Batas menyusulkan berkas cuti antara 0 dan 90 hari.')

    @api.constrains('location_mode', 'area_rule', 'area_ids')
    def _check_area(self):
        for policy in self:
            if policy.location_mode == 'area' and policy.area_rule == 'block' and not policy.area_ids:
                raise ValidationError(self.env._('Isi sedikitnya satu Area Absen sebelum menolak absen di luar area.'))

    @api.model_create_multi
    def create(self, vals_list):
        policies = super().create(vals_list)
        for policy in policies.filtered(lambda p: not p.annual_type_id):
            policy.annual_type_id = policy._guess_annual_type()
        policies._sync_location()
        return policies

    def write(self, vals):
        res = super().write(vals)
        if 'location_mode' in vals:
            self._sync_location()
        if 'leave_document_days' in vals:
            for policy in self:
                self.env['hr.leave'].sudo()._hcm_follow_documents(policy.company_id)
        return res

    def action_leave_types(self):
        """Semua jenis untuk negara perusahaan ini, termasuk yang sedang disembunyikan: di sinilah menyalakannya lagi."""
        self.ensure_one()
        Type, country = self.env['hr.work.entry.type'], self.company_id.country_id
        own = country if country and Type.search_count([('country_id', '=', country.id)], limit=1) else country.browse()       # sama dengan pilihan yang ditawarkan saat mengajukan
        return {'type': 'ir.actions.act_window', 'name': self.env._('Jenis Cuti'), 'res_model': Type._name, 'views': [(self.env.ref('clickerp_hcm_time.view_leave_type_list').id, 'list'), (False, 'form')],
                'search_view_id': (self.env.ref('hr_work_entry.hr_work_entry_type_view_search').id, 'search'), 'domain': [('country_id', '=', own.id)], 'context': {'default_count_as': 'absence', 'default_country_id': own.id}}

    def _guess_annual_type(self):
        country = self.company_id.country_id
        types = self.env['hr.work.entry.type'].sudo().search([('code', '=', 'LEAVE100'), ('count_as', '=', 'absence'), ('country_id', 'in', (False, country.id))])
        return types.sorted(lambda t: not t.country_id)[:1]

    def _sync_location(self):
        """Peramban hanya meminta lokasi bila pengaturan absensi bawaan menyala; keduanya dijaga sama."""
        for policy in self:
            wanted = policy.location_mode != 'off'
            if policy.company_id.sudo().attendance_device_tracking != wanted:
                policy.company_id.sudo().attendance_device_tracking = wanted

    def _step_keys(self):
        keys = super()._step_keys()
        at = keys.index('offboarding')
        return [*keys[:at], 'attendance', 'leave', *keys[at:]]

    def _summary_lines(self):
        _ = self.env._
        label = lambda name: dict(self._fields[name]._description_selection(self.env))[self[name]]
        quota = _('%(days)g hari setelah %(months)s bulan bekerja', days=self.annual_days, months=self.annual_after_months)
        return super()._summary_lines() + [
            (_('Koreksi absensi'), _('diajukan karyawan paling lambat %s hari', self.correction_days) if self.self_edit_lock else _('karyawan mengubah sendiri')),
            (_('Lokasi saat absen'), label('location_mode')),
            (_('Cuti tahunan'), quota + (_(', diberikan otomatis') if self.annual_auto else '')),
            (_('Sisa cuti'), _('dibawa paling banyak %(days)g hari sampai akhir %(month)s', days=self.carry_days, month=label('carry_month')) if self.carry_days else _('hangus di akhir tahun')),
            (_('Berkas cuti'), _('disusulkan paling lambat %s hari', self.leave_document_days)),
            (_('Cuti bersama'), label('joint_leave_rule')), (_('Pengganti penyetuju'), label('substitute_mode')),
            (_('Cuti bersamaan'), label('team_leave_rule') + ('' if self.team_leave_rule == 'off' else _(' di atas %s%%', self.team_leave_percent)))]


class HcmWorkArea(models.Model):
    _name = 'hcm.work.area'
    _description = 'Area Absen'

    policy_id = fields.Many2one('hcm.policy', required=True, ondelete='cascade', index=True)
    name = fields.Char('Nama Tempat', required=True)
    latitude = fields.Float('Lintang', digits=(10, 7), required=True)
    longitude = fields.Float('Bujur', digits=(10, 7), required=True)
    radius = fields.Integer('Radius (meter)', default=150, required=True)
    department_ids = fields.Many2many('hr.department', string='Khusus Departemen', help='Kosong berarti untuk semua.')

    _numbers = models.Constraint('CHECK(latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180 AND radius BETWEEN 20 AND 100000)',
                                 'Periksa titiknya: lintang -90 sampai 90, bujur -180 sampai 180, radius 20 sampai 100.000 meter.')
