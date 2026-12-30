from odoo import fields, models

KINDS = [('pph21', 'PPh Pasal 21 (bukan pegawai)'), ('pph22', 'PPh Pasal 22'), ('pph23', 'PPh Pasal 23'),
         ('pph4a2', 'PPh Pasal 4 ayat (2) — final')]


class TaxObject(models.Model):
    _name = 'clickerp.tax.object'
    _description = 'Objek Pajak Penghasilan'
    _order = 'kind, sequence, code'

    name = fields.Char('Nama Objek Pajak', required=True, translate=False)
    code = fields.Char('Kode Objek Pajak', help='Kode objek pajak pada e-Bupot/Coretax (mis. 24-104-01). Verifikasi terhadap daftar terbaru DJP.')
    kind = fields.Selection(KINDS, 'Jenis Pajak', required=True)
    sequence = fields.Integer('Urutan', default=10)
    rate = fields.Float('Tarif (%)', digits=(6, 4), required=True, help='Tarif pada DPP bila penerima penghasilan punya NPWP/NIK valid.')
    rate_no_npwp = fields.Float('Tarif tanpa NPWP (%)', digits=(6, 4),
                                help='Tarif bila penerima penghasilan tidak punya NPWP/NIK. Kosong/0 = sama dengan tarif normal.')
    dpp_percent = fields.Float('DPP (% dari Bruto)', digits=(6, 2), default=100.0,
                               help='Mis. 50 untuk PPh 21 tenaga ahli (DPP = 50% dari penghasilan bruto).')
    legal_basis = fields.Char('Dasar Hukum')
    note = fields.Text('Catatan')
    active = fields.Boolean('Aktif', default=True)
    payable_account_id = fields.Many2one('account.account', 'Akun Utang Pajak', company_dependent=True,
                                         help='Akun utang pajak khusus objek ini (per perusahaan). Kosong = akun bawaan di Pajak Indonesia ▸ Konfigurasi.')

    def _rate_for(self, has_npwp):
        self.ensure_one()
        if not has_npwp and self.rate_no_npwp:
            return self.rate_no_npwp
        return self.rate

    def _compute_amounts(self, gross, has_npwp, currency=None):
        """(dpp, tarif, pajak) untuk penghasilan bruto `gross`."""
        self.ensure_one()
        dpp = gross * self.dpp_percent / 100.0
        rate = self._rate_for(has_npwp)
        tax = dpp * rate / 100.0
        if currency:
            dpp, tax = currency.round(dpp), currency.round(tax)
        return dpp, rate, tax
