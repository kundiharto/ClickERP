"""Kebijakan perhitungan per perusahaan. Setiap perubahan menaikkan versinya, dan laporan terkunci menyimpan salinannya."""
import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..lib.periods import ROMAWI

FORMAT = 'SM.{seq:03d}/A1/{company_code}/{roman_month}/{year}'
PLACEHOLDER = re.compile(r'\{(seq(?::0\d+d)?|company_code|roman_month|year)\}')


class SalesReportPolicy(models.Model):
    _name = 'clickerp.sales.report.policy'
    _description = 'Pengaturan Laporan Penjualan'
    _inherit = ['mail.thread']
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    version = fields.Integer('Versi', default=1, readonly=True, copy=False)
    number_format = fields.Char('Format Nomor', required=True, default=FORMAT, tracking=True,
                                help='Bagian yang terisi otomatis: {seq:03d} nomor urut, {company_code} kode perusahaan, {roman_month} bulan Romawi, {year} tahun.')
    company_code = fields.Char('Kode Perusahaan', tracking=True, help='Singkatan perusahaan yang tercetak di nomor laporan.')
    number_example = fields.Char('Contoh Nomor', compute='_compute_number_example')
    score_cap = fields.Integer('Pencapaian Maksimum (%)', default=120, tracking=True, help='Pencapaian satu metrik dihitung paling tinggi sebesar ini.')
    min_coverage = fields.Integer('Bobot Minimum yang Bisa Dinilai (%)', default=60, tracking=True, help='Di bawah nilai ini skor tidak ditampilkan karena terlalu banyak metrik tanpa data.')
    retention_months = fields.Integer('Jendela Retensi (bulan)', default=12, tracking=True)
    churn_factor = fields.Float('Batas Risiko Berhenti (kali siklus)', default=1.5, digits=(4, 2), tracking=True, help='1,5 berarti: siklus belinya 30 hari, dan sudah lebih dari 45 hari tidak membeli.')
    accessory_category_ids = fields.Many2many('product.category', 'clickerp_sales_policy_accessory_rel', 'policy_id', 'category_id', 'Kategori Aksesori')
    calibration_category_ids = fields.Many2many('product.category', 'clickerp_sales_policy_calibration_rel', 'policy_id', 'category_id', 'Kategori Jasa Kalibrasi')
    manager_id = fields.Many2one('res.users', 'Penanda Tangan: Manajer', domain="[('share', '=', False)]", tracking=True)
    director_id = fields.Many2one('res.users', 'Penanda Tangan: Direktur', domain="[('share', '=', False)]", tracking=True)

    target_remind_day = fields.Integer('Ingatkan Target Mulai Tanggal', default=25, tracking=True,
                                       help='Mulai tanggal ini, Manajer Penjualan melihat pengingat di Pekerjaan Saya selama target bulan depan masih kosong. 0 berarti tidak diingatkan.')

    _company_unique = models.Constraint('unique(company_id)', 'Pengaturan untuk perusahaan ini sudah ada.')
    _ranges = models.Constraint('CHECK(score_cap BETWEEN 100 AND 300 AND min_coverage BETWEEN 1 AND 100 AND retention_months BETWEEN 1 AND 36 AND churn_factor BETWEEN 1 AND 10)',
                                'Nilai pengaturan di luar batas: pencapaian 100–300%, bobot 1–100%, retensi 1–36 bulan, risiko 1–10 kali.')
    _remind_day = models.Constraint('CHECK(target_remind_day BETWEEN 0 AND 31)', 'Tanggal pengingat target harus 1–31, atau 0 untuk mematikannya.')

    @api.depends('number_format', 'company_code')
    def _compute_number_example(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.number_example = rec._number(1, today.year, today.month) if rec._format_problem() is None else False

    def _format_problem(self):
        self.ensure_one()
        text = self.number_format or ''
        if not re.search(r'\{seq(:0\d+d)?\}', text) or '{year}' not in text:
            return self.env._('Format nomor harus memuat {seq:03d} dan {year} supaya tidak kembar.')
        if '{' in PLACEHOLDER.sub('', text) or '}' in PLACEHOLDER.sub('', text):
            return self.env._('Format nomor hanya boleh memakai {seq:03d}, {company_code}, {roman_month}, dan {year}.')
        return None

    @api.constrains('number_format')
    def _check_number_format(self):
        for rec in self:
            problem = rec._format_problem()
            if problem:
                raise ValidationError(problem)

    def _number(self, seq, year, month):
        self.ensure_one()

        def fill(match):
            name = match.group(1)
            if name.startswith('seq'):
                width = re.search(r':0(\d+)d', name)
                return str(seq).zfill(int(width.group(1)) if width else 1)
            return {'company_code': self.company_code or '…', 'roman_month': ROMAWI[month - 1], 'year': str(year)}[name]
        return PLACEHOLDER.sub(fill, self.number_format)

    @api.model
    def _for(self, company):
        policy = self.sudo().search([('company_id', '=', company.id)], limit=1)
        return policy or self.sudo().create({'company_id': company.id})

    def _values(self):
        """Salinan kebijakan yang dipakai mesin dan disimpan di laporan terkunci."""
        self.ensure_one()
        return {'version': self.version, 'score_cap': self.score_cap, 'min_coverage': self.min_coverage, 'retention_months': self.retention_months, 'churn_factor': str(self.churn_factor),
                'accessory_category_ids': sorted(self.accessory_category_ids.ids), 'calibration_category_ids': sorted(self.calibration_category_ids.ids)}

    def write(self, vals):
        real = [k for k in vals if k in self._fields and not k.startswith(('message_', 'activity_')) and k != 'version']
        for rec in self if real else ():
            super(SalesReportPolicy, rec).write({**vals, 'version': rec.version + 1})
            self.env['clickerp.sales.report.log']._note('policy', self.env._('Pengaturan versi %s: %s', rec.version, ', '.join(rec._fields[k].string for k in real)), rec.company_id)
        return True if real else super().write(vals)

    @api.model
    def _open(self):
        """Pengaturan perusahaan aktif langsung terbuka, tanpa daftar."""
        policy = self._for(self.env.company)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pengaturan Laporan'), 'res_model': self._name, 'res_id': policy.id, 'view_mode': 'form', 'views': [(False, 'form')]}
