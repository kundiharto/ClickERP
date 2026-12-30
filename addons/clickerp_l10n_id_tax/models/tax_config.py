from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_guide.navigation import guide_error


class TaxConfig(models.Model):
    _name = 'clickerp.tax.config'
    _description = 'Konfigurasi Pajak Indonesia per Perusahaan'
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    journal_id = fields.Many2one('account.journal', 'Jurnal Pajak', domain="[('type', '=', 'general'), ('company_id', '=', company_id)]",
                                 help='Jurnal untuk entri utang PPh dan penutupan masa PPN. Kosong = jurnal umum pertama.')
    withholding_account_id = fields.Many2one('account.account', 'Akun Utang PPh (bawaan)', domain="[('company_ids', 'in', company_id)]",
                                             help='Dipakai bila objek pajak tidak punya akun sendiri.')
    ppn_output_account_id = fields.Many2one('account.account', 'Akun PPN Keluaran', domain="[('company_ids', 'in', company_id)]")
    ppn_input_account_id = fields.Many2one('account.account', 'Akun PPN Masukan', domain="[('company_ids', 'in', company_id)]")
    ppn_payable_account_id = fields.Many2one('account.account', 'Akun Utang PPN (Kurang Bayar)', domain="[('company_ids', 'in', company_id)]")
    ppn_overpaid_account_id = fields.Many2one('account.account', 'Akun PPN Lebih Bayar / Kompensasi', domain="[('company_ids', 'in', company_id)]")

    remind_days = fields.Integer('Ingatkan Sebelum Batas Lapor (hari)', default=10,
                                 help='Kartu Insights untuk Masa PPN dan bukti potong mulai muncul sekian hari sebelum batas lapornya.')
    urgent_days = fields.Integer('Menjadi Mendesak (hari)', default=3,
                                 help='Sekian hari terakhir sebelum batas lapor, kartunya menjadi mendesak dan tetap begitu bila terlambat.')

    _company_unique = models.Constraint('unique(company_id)', 'Konfigurasi pajak untuk perusahaan ini sudah ada.')

    @api.constrains('remind_days', 'urgent_days')
    def _check_reminder_days(self):
        for conf in self:
            if not 0 <= conf.urgent_days <= conf.remind_days:
                raise ValidationError(self.env._('Jarak mendesak tidak boleh negatif atau lebih panjang dari jarak mulai diingatkan.'))

    @api.model
    def _reminder_days(self):
        """(mulai diingatkan, menjadi mendesak) dalam hari sebelum batas lapor, menurut perusahaan yang aktif."""
        conf = self.sudo().search([('company_id', '=', self.env.company.id)], limit=1)
        return (conf.remind_days, conf.urgent_days) if conf else (10, 3)

    @api.model
    def _get(self, company=None):
        company = company or self.env.company
        conf = self.sudo().search([('company_id', '=', company.id)], limit=1)
        if not conf:
            conf = self.sudo().create({'company_id': company.id})
        return conf.with_env(self.env)

    def _journal(self):
        self.ensure_one()
        journal = self.journal_id or self.env['account.journal'].search(
            [('type', '=', 'general'), ('company_id', '=', self.company_id.id)], limit=1)
        if not journal:
            raise guide_error(self.env, self.env._('Belum ada jurnal umum untuk %s. Isi Jurnal Pajak di Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Konfigurasi.', self.company_id.name),
                              'clickerp_l10n_id_tax.action_tax_config', self.env._('Buka Konfigurasi Pajak'), res_id=self.id)
        return journal

    def _account(self, field):
        self.ensure_one()
        acc = self[field]
        if not acc:
            raise guide_error(self.env, self.env._('Akun "%(f)s" untuk %(c)s belum diisi. Isi di Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Konfigurasi.',
                                       f=self._fields[field].string, c=self.company_id.name),
                              'clickerp_l10n_id_tax.action_tax_config', self.env._('Buka Konfigurasi Pajak'), res_id=self.id)
        return acc

    def action_autofill_ppn(self):
        """Isi akun PPN keluaran/masukan dari pengaturan distribusi pajak PPN (l10n_id) bila ditemukan."""
        for conf in self:
            taxes = self.env['account.tax'].search([('company_id', '=', conf.company_id.id), ('clickerp_ppn_kind', '=', 'ppn'), ('amount', '>', 0)])
            for tax in taxes:
                accounts = tax.invoice_repartition_line_ids.filtered(lambda r: r.repartition_type == 'tax' and r.account_id).account_id[:1]
                if not accounts:
                    continue
                if tax.type_tax_use == 'sale' and not conf.ppn_output_account_id:
                    conf.ppn_output_account_id = accounts
                elif tax.type_tax_use == 'purchase' and not conf.ppn_input_account_id:
                    conf.ppn_input_account_id = accounts
        return True
