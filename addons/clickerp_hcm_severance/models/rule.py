from odoo import api, fields, models


class SeveranceRule(models.Model):
    """Satu perangkat aturan yang berlaku sejak tanggalnya. Aturan baru dibuat dengan menggandakan yang lama, jadi hitungan lama tetap bisa dijelaskan."""
    _name = 'hcm.severance.rule'
    _description = 'Aturan Hak Akhir'
    _inherit = ['mail.thread']
    _order = 'date_from desc, company_id, id desc'

    name = fields.Char('Dasar Aturan', required=True, tracking=True, help='Misalnya PP 35/2021, atau Peraturan Perusahaan 2027.')
    company_id = fields.Many2one('res.company', 'Perusahaan', tracking=True, help='Kosong = berlaku untuk semua perusahaan yang tidak punya aturan sendiri.')
    date_from = fields.Date('Berlaku Mulai', required=True, tracking=True, help='Dibandingkan dengan hari terakhir bekerja.')
    active = fields.Boolean(default=True)
    checked_note = fields.Char('Sudah Diperiksa Oleh', copy=False, tracking=True, help='Nama konsultan dan tanggalnya. Selama kosong, setiap hitungan memuat pengingat.')
    tier_ids = fields.One2many('hcm.severance.tier', 'rule_id', 'Tabel Masa Kerja', copy=True)
    reason_ids = fields.One2many('hcm.severance.reason', 'rule_id', 'Alasan Berhenti', copy=True)
    tax_ids = fields.One2many('hcm.severance.tax', 'rule_id', 'Lapisan Pajak Final', copy=True)
    divisor_five = fields.Integer('Upah Sehari: Dibagi (5 Hari Kerja)', default=21, required=True, tracking=True)
    divisor_six = fields.Integer('Upah Sehari: Dibagi (6 Hari Kerja)', default=25, required=True, tracking=True)
    contract_min_months = fields.Integer('Kompensasi Kontrak Setelah (bulan)', default=1, required=True, tracking=True)
    contract_taxed = fields.Boolean('Kompensasi Kontrak Kena Pajak Final', tracking=True, help='Mati: pajaknya tidak dihitung, dan hitungannya mengingatkan untuk bertanya ke konsultan pajak.')

    _start_unique = models.UniqueIndex('(COALESCE(company_id, 0), date_from) WHERE active', 'Sudah ada aturan yang berlaku mulai tanggal itu.')
    _sane = models.Constraint('CHECK(divisor_five > 0 AND divisor_six > 0 AND contract_min_months >= 0)', 'Pembagi upah sehari harus lebih dari nol.')

    @api.model
    def _for(self, company, day):
        rules = self.sudo().search([('company_id', 'in', (False, company.id)), ('date_from', '<=', day)])
        return (rules.filtered('company_id') or rules)[:1]

    def _months(self, kind, years):
        """Berapa bulan upah untuk masa kerja `years` tahun penuh."""
        return self.tier_ids.filtered(lambda t: t.kind == kind and t.years_from <= years).sorted('years_from')[-1:].months or 0

    def _tax(self, amount):
        """Pajak berlapis: tiap tarif hanya untuk bagian di atas batasnya."""
        layers, total = self.tax_ids.sorted('above'), 0.0
        for layer, following in zip(layers, [*layers[1:], None]):
            total += max(min(amount, following.above if following else amount) - layer.above, 0.0) * layer.rate / 100
        return total


class SeveranceTier(models.Model):
    _name = 'hcm.severance.tier'
    _description = 'Tabel Masa Kerja Hak Akhir'
    _order = 'kind, years_from'

    rule_id = fields.Many2one('hcm.severance.rule', required=True, ondelete='cascade', index=True)
    kind = fields.Selection([('severance', 'Pesangon'), ('service', 'Penghargaan Masa Kerja')], 'Untuk', required=True)
    years_from = fields.Integer('Mulai Masa Kerja (tahun)', required=True)
    months = fields.Float('Bulan Upah', required=True, digits=(6, 2))

    _once = models.Constraint('unique(rule_id, kind, years_from)', 'Masa kerja ini sudah ada di tabelnya.')
    _positive = models.Constraint('CHECK(years_from >= 0 AND months >= 0)', 'Masa kerja dan bulan upah tidak boleh minus.')


class SeveranceReason(models.Model):
    _name = 'hcm.severance.reason'
    _description = 'Alasan Berhenti'
    _order = 'sequence, id'

    rule_id = fields.Many2one('hcm.severance.rule', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char('Alasan', required=True)
    article = fields.Char('Pasal')
    severance_factor = fields.Float('Pengali Pesangon', digits=(6, 2))
    service_factor = fields.Float('Pengali Penghargaan', digits=(6, 2))
    departure_reason_id = fields.Many2one('hr.departure.reason', 'Terpilih Sendiri Untuk', help='Bila alasan ini sudah dipilih di Keluar Kerja, alasan berhentinya langsung terisi.')
    parting = fields.Boolean('Mendapat Uang Pisah', help='Besarnya mengikuti perjanjian kerja atau peraturan perusahaan, jadi diisi sendiri di hitungannya.')

    _positive = models.Constraint('CHECK(severance_factor >= 0 AND service_factor >= 0)', 'Pengali tidak boleh minus.')


class SeveranceTax(models.Model):
    _name = 'hcm.severance.tax'
    _description = 'Lapisan Pajak Hak Akhir'
    _order = 'above'

    rule_id = fields.Many2one('hcm.severance.rule', required=True, ondelete='cascade', index=True)
    above = fields.Float('Bagian di Atas (Rp)', digits=(16, 0), required=True)
    rate = fields.Float('Tarif (%)', digits=(6, 2), required=True)

    _once = models.Constraint('unique(rule_id, above)', 'Lapisan ini sudah ada.')
    _sane = models.Constraint('CHECK(above >= 0 AND rate BETWEEN 0 AND 100)', 'Tarif antara 0 dan 100 persen.')
