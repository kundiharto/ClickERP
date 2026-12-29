from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.update({'clickerp.contribution.policy', 'clickerp.contribution.kind', 'clickerp.contribution', 'clickerp.attribution', 'clickerp.attribution.share'})
MANAGER = 'sales_team.group_sale_manager'
SOURCES = [('finder', 'Pencatat pertama peluangnya'), ('qualify', 'PIC Inquiry-nya'), ('develop', 'Pemegang peluangnya, menurut lamanya'), ('demo', 'Yang meminjamkan unit demo'), ('quote', 'Pengirim penawarannya'),
           ('close', 'Penjual di pesanannya'), ('relation', 'PJ pelanggannya saat itu'), ('project', 'Penemu Proyek Pasar-nya'), ('manual', 'Dicatat orang, lalu disetujui')]
# (nama, sumber, bobot)
KINDS = [('Menemukan prospek', 'finder', 10), ('Menggali kebutuhan', 'qualify', 10), ('Konsultasi teknis', 'manual', 10), ('Demo produk', 'demo', 5), ('Mengembangkan peluang', 'develop', 15), ('Penawaran dan negosiasi', 'quote', 20),
         ('Menutup penjualan', 'close', 25), ('Hubungan pelanggan', 'relation', 5), ('Menemukan proyek', 'project', 0)]


class ContributionPolicy(models.Model):
    _name = 'clickerp.contribution.policy'
    _description = 'Aturan Kontribusi Penjualan'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    version = fields.Integer('Versi', default=1, required=True, readonly=True, help='Naik setiap kali bobot atau cara membaginya diubah. Tiap catatan menyimpan versi yang dipakainya.')
    mode = fields.Selection([('off', 'Mati'), ('record', 'Catat saja'), ('propose', 'Catat, lalu usulkan pembagian komisinya')], 'Cara Kerja', default='propose', required=True, tracking=True,
                            help='Usulannya selalu menunggu persetujuan. Tanpa persetujuan, komisi tetap untuk penjualnya.')
    since = fields.Date('Pesanan Sejak', default=lambda s: s.env.company._clickerp_local_day().replace(day=1), required=True, tracking=True, help='Pesanan yang lebih lama tidak dicatat.')
    min_other = fields.Integer('Usulkan Bila Bagian Orang Lain Paling Sedikit (%)', default=10, required=True, tracking=True, help='Di bawah ini cukup dicatat, supaya penyetuju tidak menerima usulan yang tidak berarti.')
    least = fields.Integer('Bagian Terkecil per Orang (%)', default=5, required=True, tracking=True, help='Yang lebih kecil ikut ke penjualnya.')
    who = fields.Selection([('team', 'Anggota tim penjualan'), ('all', 'Siapa pun yang tercatat di dokumennya')], 'Yang Dihitung', default='team', required=True, tracking=True,
                           help='Admin yang hanya mencatat peluang atau mengirimkan penawaran tidak dihitung ikut menjual. Penemu Proyek Pasar, unit demo, dan yang dicatat orang selalu dihitung.')
    remainder = fields.Selection([('closer', 'Untuk penjualnya'), ('spread', 'Disebar sebanding ke yang ikut')], 'Bobot Tanpa Bukti', default='closer', required=True, tracking=True, help='Misalnya tidak ada demo, atau pesanannya tidak punya peluang.')
    self_split = fields.Selection([('other', 'Harus orang lain'), ('allowed', 'Boleh')], 'Membagi Komisi yang Ikut Diterimanya', default='other', required=True, tracking=True,
                                  help='Berlaku untuk Pembagian Komisi yang diisi tangan. Usulan dari sini selalu diputuskan orang lain.')
    kind_ids = fields.One2many('clickerp.contribution.kind', 'policy_id', 'Jenis Kontribusi', default=lambda s: [(0, 0, {'sequence': 10 * n, 'name': name, 'source': source, 'weight': weight}) for n, (name, source, weight) in enumerate(KINDS, 1)])

    _company_unique = models.Constraint('unique(company_id)', 'Aturannya untuk perusahaan ini sudah ada.')
    _ranges = models.Constraint('CHECK(min_other BETWEEN 1 AND 100 AND least BETWEEN 0 AND 50)', 'Periksa lagi persennya.')

    @api.constrains('kind_ids')
    def _check_weights(self):
        for rec in self:
            total = sum(rec.kind_ids.filtered('active').mapped('weight'))
            if total != 100:
                raise ValidationError(self.env._('Jumlah bobotnya harus tepat 100%%, sekarang %s%%.', total))

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Aturan Kontribusi Penjualan')

    def _formula(self):
        self.ensure_one()
        return {'who': self.who, 'remainder': self.remainder, 'least': self.least, 'kinds': [[k.name, k.source, k.weight] for k in self.kind_ids]}

    def write(self, vals):
        before = {rec: rec._formula() for rec in self}
        res = super().write(vals)
        for rec in self.filtered(lambda r: r._formula() != before[r]):
            super(ContributionPolicy, rec).write({'version': rec.version + 1})
        return res

    @api.model
    def _for(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().create({'company_id': company.id})

    @api.model
    def _open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aturan Kontribusi Penjualan'), 'res_model': self._name, 'res_id': self._for(self.env.company).id, 'views': [(False, 'form')]}


class ContributionKind(models.Model):
    _name = 'clickerp.contribution.kind'
    _description = 'Jenis Kontribusi'
    _order = 'sequence, id'

    policy_id = fields.Many2one('clickerp.contribution.policy', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='policy_id.company_id', store=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    name = fields.Char('Kontribusi', required=True)
    source = fields.Selection(SOURCES, 'Dibaca dari', required=True, default='manual')
    weight = fields.Integer('Bobot (%)', help='0% berarti dicatat sebagai pengakuan saja, tanpa bagian komisi.')

    _range = models.Constraint('CHECK(weight BETWEEN 0 AND 100)', 'Bobot antara 0 dan 100 persen.')
    _once = models.UniqueIndex("(policy_id, source) WHERE active AND source != 'manual'", 'Tiap sumber cukup satu baris.')
