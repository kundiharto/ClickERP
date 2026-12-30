from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_guide.navigation import guide_error

WRITE_DENIED_MODELS.update({'clickerp.allocation.policy', 'clickerp.allocation.curve', 'clickerp.sales.index', 'clickerp.sales.index.line', 'clickerp.sales.capacity',
                            'clickerp.allocation.rule', 'clickerp.allocation.decision', 'clickerp.allocation.candidate', 'clickerp.allocation.simulation', 'clickerp.allocation.simulation.line'})
MANAGER = 'sales_team.group_sale_manager'
REVIEW_DAYS = 14
RUNNING = ('shadow', 'assist')      # usulannya dihitung
SPLIT = ('owned_rule', 'project_rule', 'perf_push', 'least_share', 'most_share', 'daily_max', 'prefer_boost')      # ikut tersimpan di tiap keputusan
# kunci: (nama, bobot bawaan)
PARTS = {'conversion': ('Konversi Prospek', 25), 'revenue': ('Omzet terhadap Target', 20), 'response': ('Respons Pertama', 15), 'followup': ('Tindak Lanjut', 15), 'satisfaction': ('Kepuasan Pelanggan', 15),
         'compliance': ('Kepatuhan Proses', 10)}
CURVE = [(50, 100), (60, 90), (70, 80), (80, 60), (90, 30), (95, 10), (100, 0)]
FORMULA = {'share_short', 'par', 'strength', 'min_sample', 'min_coverage', 'mature_days', 'revenue_basis', 'min_evidence', 'csat_rule', *(f'w_{key}' for key in PARTS)}


class AllocationPolicy(models.Model):
    _name = 'clickerp.allocation.policy'
    _description = 'Aturan Performa dan Beban Sales'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    version = fields.Integer('Versi Rumus', default=1, required=True, readonly=True, help='Naik setiap kali rumusnya diubah. Tiap hasil menyimpan versi dan isi rumus yang dipakainya.')
    # --- indeks
    w_conversion = fields.Integer('Konversi Prospek (%)', default=25, required=True, tracking=True)
    w_revenue = fields.Integer('Omzet terhadap Target (%)', default=20, required=True, tracking=True)
    w_response = fields.Integer('Respons Pertama (%)', default=15, required=True, tracking=True)
    w_followup = fields.Integer('Tindak Lanjut (%)', default=15, required=True, tracking=True)
    w_satisfaction = fields.Integer('Kepuasan Pelanggan (%)', default=15, required=True, tracking=True)
    w_compliance = fields.Integer('Kepatuhan Proses (%)', default=10, required=True, tracking=True)
    share_short = fields.Integer('Bagian 30 Hari Terakhir (%)', default=60, required=True, tracking=True, help='Sisanya memakai 90 hari terakhir.')
    par = fields.Integer('Nilai Bila Sama dengan Rata-Rata Tim', default=70, required=True, tracking=True, help='Dipakai untuk konversi. Di atas rata-rata, nilainya naik sebanding.')
    strength = fields.Integer('Perataan Sampel Kecil', default=20, required=True, tracking=True, help='Setara berapa prospek rata-rata tim yang ditambahkan ke hitungan tiap orang. Makin besar, makin sulit nilainya melonjak karena sedikit data.')
    min_sample = fields.Integer('Sampel Minimum', default=10, required=True, tracking=True, help='Di bawah ini nilainya tetap dihitung, tetapi ditandai belum meyakinkan.')
    min_coverage = fields.Integer('Bobot Minimum yang Bisa Dinilai (%)', default=60, required=True, tracking=True, help='Di bawah ini indeksnya tidak ditampilkan, karena terlalu banyak bagian tanpa data.')
    mature_days = fields.Integer('Prospek Dinilai Setelah (hari)', default=30, required=True, tracking=True, help='Prospek yang lebih baru belum dianggap gagal.')
    revenue_basis = fields.Selection([('net_sales', 'Faktur'), ('cash_collected', 'Uang masuk')], 'Omzet Dihitung dari', default='net_sales', required=True, tracking=True)
    min_evidence = fields.Integer('Balasan Tercatat Minimum (%)', default=30, required=True, tracking=True,
                                  help='Sales yang balasannya kurang dari ini tercatat di ClickERP tidak dinilai responsnya. Balasan yang diketik langsung di OmniCRM tidak terbaca, dan tidak dianggap gagal.')
    csat_rule = fields.Selection([('seller', 'Penjual pesanannya'), ('owner', 'PJ pelanggannya'), ('off', 'Tidak dinilai')], 'Nilai Tiket Dibebankan ke', default='seller', required=True, tracking=True)
    # --- pembagian
    mode = fields.Selection([('manual', 'Mati'), ('shadow', 'Bayangan: hanya mencatat usulannya'), ('assist', 'Dibantu: usulannya tampil di Inquiry, atasan yang memutuskan')], 'Pembagian Prospek', default='shadow', required=True, tracking=True,
                            help='Dalam mode bayangan tidak ada yang berubah. Dalam mode dibantu, penanggung jawab baru berganti setelah Manajer Penjualan atau ketua timnya menyetujui.')
    shadow_since = fields.Datetime('Bayangan Sejak', readonly=True, default=fields.Datetime.now)
    assist_since = fields.Datetime('Dibantu Sejak', readonly=True, help='Usulan sebelum waktu ini tidak ikut menunggu keputusan.')
    review_on = fields.Date('Tinjau Hasilnya', tracking=True, default=lambda s: s.env.company._clickerp_local_day() + timedelta(days=REVIEW_DAYS), help='Manajer Penjualan diingatkan pada tanggal ini.')
    owned_rule = fields.Selection([('protected', 'Hanya yang masih terlindungi'), ('any', 'Semua yang sudah punya PJ')], 'Pelanggan yang Tetap ke PJ-nya', default='protected', required=True, tracking=True)
    project_rule = fields.Boolean('Permintaan dari Proyek Pasar ke PJ Proyeknya', default=True, tracking=True)
    perf_push = fields.Selection([('0', 'Tidak dipakai'), ('1', 'Ringan'), ('3', 'Sedang'), ('6', 'Kuat')], 'Pengaruh Indeks Performa', default='3', required=True, tracking=True)
    least_share = fields.Integer('Bagian Paling Sedikit (%)', default=5, required=True, tracking=True, help='Bagi setiap sales yang tersedia dan masih sanggup.')
    most_share = fields.Integer('Bagian Paling Banyak (%)', default=35, required=True, tracking=True, help='Supaya satu orang tidak menguasai sebagian besar prospek.')
    daily_max = fields.Integer('Prospek Baru per Hari, per Orang', tracking=True, help='0 berarti tanpa batas. Bisa diatur khusus per orang.')
    prefer_boost = fields.Integer('Tambahan bagi yang Didahulukan (%)', default=50, required=True, tracking=True, help='Dipakai oleh Aturan Khusus “Mereka didahulukan”.')
    # --- beban
    p_new = fields.Float('Prospek Baru', default=1, required=True, tracking=True)
    p_qualified = fields.Float('Prospek Dikerjakan', default=2, required=True, tracking=True, help='Kebutuhannya sudah dicocokkan, belum ditawarkan.')
    p_stale = fields.Float('Penawaran Lewat Masa Berlaku', default=1, required=True, tracking=True)
    stale_days = fields.Integer('Berhenti Dihitung Setelah Lewat (hari)', default=30, required=True, tracking=True, help='Sesudah itu tidak lagi menjadi beban, tetapi tampil sebagai yang perlu ditutup.')
    p_quoted = fields.Float('Sudah Ditawari', default=3, required=True, tracking=True)
    p_negotiation = fields.Float('Negosiasi', default=5, required=True, tracking=True, help='Penawarannya sudah direvisi, atau diskonnya sedang diajukan.')
    p_complex = fields.Float('Proyek atau Nilai Besar', default=8, required=True, tracking=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    complex_amount = fields.Monetary('Dianggap Besar Mulai', tracking=True, help='0 berarti hanya Proyek Pasar yang dihitung besar.')
    base_mode = fields.Selection([('auto', 'Dari beban tim yang biasa'), ('fixed', 'Angka tetap')], 'Kapasitas Penuh', default='auto', required=True, tracking=True)
    base_points = fields.Float('Poin Kapasitas Penuh', default=100, tracking=True)
    auto_points = fields.Float('Hasil Hitungan', readonly=True, help='Beban tengah tim dibagi 70%, sehingga orang dengan beban biasa berada di batas normal. Diperbarui setiap malam, paling banyak berubah 5%, supaya kenaikan beban seluruh tim tetap terlihat.')
    band_elevated = fields.Integer('Mulai Padat (%)', default=70, required=True, tracking=True)
    band_high = fields.Integer('Tinggi (%)', default=85, required=True, tracking=True)
    band_critical = fields.Integer('Kritis (%)', default=95, required=True, tracking=True)
    curve_ids = fields.One2many('clickerp.allocation.curve', 'policy_id', 'Kurva', default=lambda s: [(0, 0, {'used': used, 'factor': factor}) for used, factor in CURVE])
    absent_rule = fields.Selection([('hold', 'Dianggap tidak tersedia'), ('ignore', 'Tetap dianggap tersedia')], 'Tidak Absen Hari Ini Tanpa Cuti', default='hold', required=True, tracking=True,
                                   help='Hanya berlaku bagi yang biasanya absen.')
    leaving_days = fields.Integer('Berhenti Menerima Sebelum Keluar (hari)', default=14, required=True, tracking=True)

    _company_unique = models.Constraint('unique(company_id)', 'Aturannya untuk perusahaan ini sudah ada.')
    _ranges = models.Constraint('CHECK(share_short BETWEEN 0 AND 100 AND par BETWEEN 1 AND 100 AND strength BETWEEN 0 AND 1000 AND min_sample BETWEEN 1 AND 1000 AND min_coverage BETWEEN 1 AND 100 AND mature_days BETWEEN 1 AND 180 '
                                'AND min_evidence BETWEEN 0 AND 100 AND leaving_days BETWEEN 0 AND 90)', 'Periksa lagi angkanya.')
    _points = models.Constraint("CHECK(p_new >= 0 AND p_stale >= 0 AND stale_days BETWEEN 0 AND 365 AND p_qualified >= 0 AND p_quoted >= 0 AND p_negotiation >= 0 AND p_complex >= 0 AND (base_mode = 'auto' OR base_points > 0))", 'Poin tidak boleh minus, dan kapasitas penuh harus lebih dari nol.')
    _bands = models.Constraint('CHECK(0 < band_elevated AND band_elevated < band_high AND band_high < band_critical AND band_critical <= 100)', 'Batas keadaannya harus makin besar, paling tinggi 100%.')
    _shares = models.Constraint('CHECK(least_share BETWEEN 0 AND 50 AND most_share BETWEEN 10 AND 100 AND least_share < most_share AND daily_max >= 0 AND prefer_boost BETWEEN 0 AND 400)', 'Periksa lagi bagian prospeknya.')

    @api.constrains(*(f'w_{key}' for key in PARTS))
    def _check_weights(self):
        for rec in self:
            weights = [rec[f'w_{key}'] for key in PARTS]
            if min(weights) < 0 or sum(weights) != 100:
                raise ValidationError(self.env._('Jumlah bobotnya harus tepat 100%%, sekarang %s%%.', sum(weights)))

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Aturan Performa dan Beban')

    def write(self, vals):
        if vals.get('mode') == 'assist' and self.filtered(lambda r: r.mode != 'assist'):
            vals = {'assist_since': fields.Datetime.now(), **vals}
            if self.filtered(lambda r: r.mode == 'manual'):
                vals = {'shadow_since': fields.Datetime.now(), **vals}
        if vals.get('mode') == 'shadow' and self.filtered(lambda r: r.mode == 'manual'):
            vals = {'shadow_since': fields.Datetime.now(), 'review_on': self[:1].company_id._clickerp_local_day() + timedelta(days=REVIEW_DAYS), **vals}
        before = {rec: rec._formula() for rec in self}
        res = super().write(vals)
        if FORMULA & set(vals):
            for rec in self.filtered(lambda r: r._formula() != before[r]):
                super(AllocationPolicy, rec).write({'version': rec.version + 1})
        return res

    @api.model
    def _for(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().create({'company_id': company.id})

    @api.model
    def _open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aturan Performa dan Beban'), 'res_model': self._name, 'res_id': self._for(self.env.company).id, 'views': [(False, 'form')]}

    def _formula(self):
        """Isi rumus yang ikut disimpan di tiap hasil, supaya bisa dihitung ulang."""
        self.ensure_one()
        return {name: self[name] for name in sorted(FORMULA)}

    def _formula_used(self):
        """Ditambah angka dari luar aturan ini yang ikut menentukan hasilnya."""
        limit = self.env['clickerp.sales.measures'].sudo()._response_limit(self.company_id, self.env.cr.now())
        return {**self._formula(), 'response_hours': limit / 3600, 'not_a_prospect': self.env['crm.lost.reason'].sudo().with_context(active_test=False).search([('not_a_prospect', '=', True)]).ids}

    def _person(self):
        """Manajer Penjualan yang diingatkan. Administrator hanya bila tidak ada yang lain."""
        self.ensure_one()
        people = self.env.ref(MANAGER).all_user_ids.filtered(lambda u: u.active and not u.share and self.company_id in u.company_ids and u.id != self.env.ref('base.user_root').id)
        return people.sorted(lambda u: (u.has_group('base.group_system'), u.id))[:1]

    def _base(self):
        """Poin kapasitas penuh yang berlaku."""
        self.ensure_one()
        return self.base_points if self.base_mode == 'fixed' else self.auto_points or self.base_points or 100.0

    def action_recompute(self):
        self.ensure_one()
        self.check_access('write')
        count = self.env['clickerp.sales.index']._refresh(self.company_id)
        if not count:
            raise guide_error(self.env, self.env._('Belum ada anggota di tim penjualan. Isi dulu di CRM ▸ Konfigurasi ▸ Tim Penjualan.'),
                              'sales_team.crm_team_action_config', self.env._('Buka Tim Penjualan'))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'success', 'message': self.env._('Indeks %s sales dihitung ulang.', count)}}


class AllocationCurve(models.Model):
    _name = 'clickerp.allocation.curve'
    _description = 'Titik Kurva Kapasitas'
    _order = 'used'

    policy_id = fields.Many2one('clickerp.allocation.policy', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='policy_id.company_id', store=True)
    used = fields.Integer('Terpakai (%)', required=True)
    factor = fields.Integer('Bagian Prospek (%)', required=True, help='100% berarti menerima penuh, 0% berarti tidak menerima.')

    _once = models.Constraint('unique(policy_id, used)', 'Tiap angka pemakaian cukup satu baris.')
    _ranges = models.Constraint('CHECK(used BETWEEN 0 AND 300 AND factor BETWEEN 0 AND 100)', 'Terpakai 0 sampai 300%, dan bagian prospek 0 sampai 100%.')


class CrmLostReason(models.Model):
    _inherit = 'crm.lost.reason'

    not_a_prospect = fields.Boolean('Bukan Prospek', help='Misalnya: salah sambung, dobel, atau penawaran jasa. Tidak menurunkan konversi sales.')
