"""Jenis jaminan dan aturannya per perusahaan. Akun dan jurnalnya dipilih Keuangan."""
from odoo import api, fields, models

BOOKS = 'account.group_account_user,account.group_account_readonly'


class BondType(models.Model):
    _name = 'clickerp.tender.bond.type'
    _description = 'Jenis Jaminan'
    _order = 'sequence, id'

    name = fields.Char('Jenis', required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    percent = fields.Float('Persentase Biasanya (%)', digits=(16, 4), help='Terisi di jaminan baru, dihitung dari nilai proyek atau pesanannya. Kosong berarti nilainya diketik.')
    release_on = fields.Selection([('decided', 'Tender sudah diputuskan'), ('done', 'Pekerjaan selesai atau semua barang terkirim'), ('manual', 'Ditentukan sendiri')], 'Boleh Ditarik Bila',
                                  default='manual', required=True, help='Bila proyek, peluang, atau pesanannya batal, jaminannya selalu ditandai boleh ditarik.')

    _percent_range = models.Constraint('CHECK(percent BETWEEN 0 AND 100)', 'Persentasenya antara 0 dan 100.')


class BondRule(models.Model):
    _name = 'clickerp.tender.bond.rule'
    _description = 'Aturan Jaminan Tender'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    remind_first = fields.Integer('Ingatkan Pertama (hari)', default=30, required=True, tracking=True, help='Sebelum masa berlakunya habis.')
    remind_last = fields.Integer('Ingatkan Lagi (hari)', default=7, required=True, tracking=True)
    remind_again = fields.Integer('Ulangi Selama Uang Belum Kembali (hari)', default=14, required=True, tracking=True, help='Bila pengingatnya sudah ditutup tetapi jaminannya belum ditarik atau uangnya belum kembali. 0 berarti tidak diulang.')
    finance_user_id = fields.Many2one('res.users', 'Keuangan yang Diingatkan', tracking=True, domain="[('share', '=', False), ('company_ids', 'in', company_id)]", help='Kosong berarti Manajer Keuangan.')
    auto_release = fields.Boolean('Tandai Boleh Ditarik Sendiri', default=True, tracking=True, help='Mengikuti proyek, peluang, dan pesanannya, menurut jenis jaminannya.')
    base_tax = fields.Selection([('total', 'Nilai termasuk PPN'), ('untaxed', 'Nilai sebelum PPN')], 'Persentase Dihitung dari', default='total', required=True, tracking=True, help='Berlaku untuk jaminan yang dihitung dari pesanan.')
    back_days = fields.Integer('Perkiraan Uang Kembali (hari)', default=14, required=True, tracking=True, help='Sesudah boleh ditarik. Dipakai di Prakiraan Arus Kas sebagai keterangan, tidak ikut dihitung.')
    journal_id = fields.Many2one('account.journal', 'Jurnal', tracking=True, groups=BOOKS, domain="[('company_id', '=', company_id), ('type', 'in', ('general', 'bank', 'cash'))]")
    deposit_account_id = fields.Many2one('account.account', 'Akun Uang Jaminan', tracking=True, groups=BOOKS, domain="[('company_ids', 'in', company_id), ('account_type', 'in', ('asset_current', 'asset_non_current', 'asset_prepayments'))]",
                                         help='Aset. Uang tunai dan setoran jaminan yang nanti kembali.')
    fee_account_id = fields.Many2one('account.account', 'Akun Biaya Provisi', tracking=True, groups=BOOKS, domain="[('company_ids', 'in', company_id), ('internal_group', '=', 'expense')]")
    payment_account_id = fields.Many2one('account.account', 'Akun Pembayarannya', tracking=True, groups=BOOKS, domain="[('company_ids', 'in', company_id), ('internal_group', '=', 'asset')]",
                                         help='Lawan jurnalnya. Pakai akun pembayaran dalam perjalanan bila rekeningnya dicocokkan dengan mutasi bank, atau langsung akun bank atau kasnya bila tidak.')
    loss_account_id = fields.Many2one('account.account', 'Akun Jaminan yang Dicairkan', tracking=True, groups=BOOKS, domain="[('company_ids', 'in', company_id), ('internal_group', '=', 'expense')]", help='Kerugian bila pemilik pekerjaan mencairkan jaminannya.')

    _company_unique = models.Constraint('unique(company_id)', 'Aturan jaminan perusahaan ini sudah ada.')
    _ranges = models.Constraint('CHECK(remind_first >= remind_last AND remind_last >= 0 AND remind_first <= 365 AND remind_again BETWEEN 0 AND 365 AND back_days BETWEEN 0 AND 365)',
                                'Periksa lagi jumlah harinya. Pengingat pertama tidak boleh lebih dekat dari pengingat kedua.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Aturan Jaminan Tender')

    @api.model
    def _for(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().create({'company_id': company.id})

    @api.model
    def _open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aturan Jaminan Tender'), 'res_model': self._name, 'res_id': self._for(self.env.company).id, 'views': [(False, 'form')]}
