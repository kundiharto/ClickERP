"""Model Penyusutan bawaan, supaya aset dari tagihan tidak diisi akun demi akun.

Akunnya diambil dari bagan akun Indonesia (`l10n_id`): tiap akun aset di sana sudah punya pasangan akumulasi dan bebannya. Masa manfaatnya usulan umum
menurut kelompok harta di aturan pajak (kelompok 1 = 4 tahun, kelompok 2 = 8 tahun, bangunan permanen 20 dan tidak permanen 10 tahun), jadi layarnya
meminta perusahaan memastikannya ke konsultan pajak. Tanah tidak disusutkan, dan alat berat kelompok 3–4 dibiarkan dipilih sendiri."""
from odoo import api, fields, models

# (akun aset, akun akumulasi, akun beban, nama, tahun)
DEFAULT_MODELS = [
    ('12210400', '12281400', '67100060', 'Komputer dan Perlengkapan IT', 4),
    ('12210410', '12281410', '67100070', 'Alat Komunikasi', 4),
    ('12210420', '12281420', '67100080', 'Elektronik Kantor', 8),
    ('12210430', '12281430', '67100090', 'Peralatan Pantry', 4),
    ('12210500', '12281500', '67100100', 'Perabot Kayu atau Rotan', 4),
    ('12210510', '12281510', '67100110', 'Perabot Logam atau Campuran', 8),
    ('12210300', '12281300', '67100030', 'Sepeda Motor', 4),
    ('12210310', '12281310', '67100040', 'Kendaraan Operasional', 8),
    ('12210320', '12281320', '67100050', 'Truk, Bus, dan Forklift', 8),
    ('12210610', '12281610', '67100130', 'Alat Kerja dan Mesin Ringan', 8),
    ('12210600', '12281600', '67100120', 'Instalasi Gedung', 8),
    ('12210200', '12281200', '67100010', 'Bangunan Permanen', 20),
    ('12210210', '12281210', '67100020', 'Bangunan Tidak Permanen', 10),
]


class ResCompany(models.Model):
    _inherit = 'res.company'

    # Akun yang modelnya sudah pernah disediakan. Tanpa catatan ini, model yang dihapus perusahaan muncul lagi di setiap pembaruan.
    asset_model_defaults = fields.Char(copy=False)


class AccountAsset(models.Model):
    _inherit = 'account.asset'

    is_suggested = fields.Boolean('Masa Manfaat Masih Usulan', copy=False, readonly=True)
    model_is_suggested = fields.Boolean(related='model_id.is_suggested')

    @api.model
    def _create_default_models(self, companies=None):
        """Lengkapi model bawaan yang belum pernah disediakan. Aman diulang: yang sudah ada, diubah, diarsipkan, atau dihapus tidak disentuh."""
        vals_list = []
        for company in (companies or self.env['res.company'].sudo().search([])).sudo():
            chart = self.env['account.chart.template'].sudo().with_company(company)
            given = set((company.asset_model_defaults or '').split(','))
            journal = chart.ref('general', raise_if_not_found=False) or self.env['account.journal'].sudo().search(
                [('type', '=', 'general'), ('company_id', '=', company.id)], limit=1)
            have = self.sudo().with_context(active_test=False).search([('state', '=', 'model'), ('company_id', '=', company.id)]).account_asset_id
            for codes in DEFAULT_MODELS:
                accounts = [chart.ref(f'l10n_id_{code}', raise_if_not_found=False) for code in codes[:3]]
                if codes[0] in given or not journal or not all(accounts):
                    continue
                given.add(codes[0])
                if accounts[0] in have:
                    continue
                vals_list.append({
                    'name': f'{codes[3]} ({codes[4]} tahun)', 'state': 'model', 'company_id': company.id, 'is_suggested': True,
                    'method': 'linear', 'method_number': codes[4] * 12, 'method_period': '1', 'journal_id': journal.id, 'account_asset_id': accounts[0].id,
                    'account_depreciation_id': accounts[1].id, 'account_depreciation_expense_id': accounts[2].id})
            if given - {''}:
                company.asset_model_defaults = ','.join(sorted(given - {''}))
        return self.sudo().create(vals_list)

    def write(self, vals):
        if {'method', 'method_number', 'method_period', 'method_progress_factor'} & set(vals) and 'is_suggested' not in vals:
            self.filtered('is_suggested').is_suggested = False   # masa manfaatnya sudah diputuskan perusahaan
        return super().write(vals)

    @api.model
    def _model_for(self, account, company):
        """Model untuk akun aset ini: yang dipilih di akunnya, lalu yang terakhir dipakai untuk akun itu, lalu yang pertama dibuat."""
        chosen = account.asset_model_id   # akun bisa dipakai bersama beberapa perusahaan, modelnya tidak
        if chosen and chosen.sudo().active and chosen.sudo().company_id == company:
            return chosen
        found = self.search([('state', '=', 'model'), ('account_asset_id', '=', account.id), ('company_id', '=', company.id)], order='id') if account else self.browse()
        if len(found) > 1:
            found = self.search([('model_id', 'in', found.ids), ('state', '!=', 'model')], order='id desc', limit=1).model_id or found
        return found[:1]

    @api.onchange('account_asset_id')
    def _onchange_account_asset_id(self):
        if self.state != 'model' and self.account_asset_id and not self.model_id:
            self.model_id = self._model_for(self.account_asset_id, self.company_id)
            self._onchange_model_id()


class AccountChartTemplate(models.AbstractModel):
    _inherit = 'account.chart.template'

    def _post_load_data(self, template_code, company, template_data):
        super()._post_load_data(template_code, company, template_data)
        self.env['account.asset']._create_default_models(company or self.env.company)
