from datetime import date

from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.exceptions import AccessError
from odoo.tests import Form, new_test_user, tagged


@tagged('post_install', '-at_install', 'clickerp_account_asset', 'clickerp_asset_default')
class TestDefaultModels(AccountTestInvoicingCommon):
    """Model Penyusutan bawaan dari bagan akun Indonesia (AST-01)."""

    @classmethod
    def get_default_groups(cls):
        # Bila Product Intelligence terpasang, membuat kategori produk butuh izin Admin Produk.
        product_admin = cls.env.ref('clickerp_pi_core.group_pi_product_admin', raise_if_not_found=False)
        return super().get_default_groups() | product_admin if product_admin else super().get_default_groups()

    @classmethod
    @AccountTestInvoicingCommon.setup_country('id')
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.Asset = cls.env['account.asset']
        cls.user = new_test_user(cls.env, 'akuntan_model', groups='base.group_user,account.group_account_user', company_id=cls.company.id)

    def _account(self, code):
        return self.env['account.chart.template'].with_company(self.company).ref(f'l10n_id_{code}')

    def _models(self, **ctx):
        return self.Asset.with_context(**ctx).search([('state', '=', 'model'), ('company_id', '=', self.company.id)])

    def _bill(self, account, amount=12000000):
        bill = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': self.partner_a.id, 'invoice_date': date(2030, 5, 20), 'date': date(2030, 5, 20),
            'invoice_line_ids': [(0, 0, {'name': 'Laptop kantor', 'quantity': 1, 'price_unit': amount, 'account_id': account.id, 'tax_ids': [(5,)]})]})
        bill.action_post()
        return bill

    def test_new_company_gets_complete_models(self):
        """Perusahaan baru berbagan akun Indonesia langsung punya model yang akun dan jurnalnya lengkap."""
        models = self._models()
        by_account = {m.account_asset_id: m for m in models}
        self.assertEqual(len(by_account), len(models), 'satu model per akun aset')
        for code, months in (('12210400', 48), ('12210310', 96), ('12210610', 96), ('12210200', 240), ('12210210', 120)):
            model = by_account[self._account(code)]
            self.assertEqual((model.method, model.method_number, model.method_period, model.is_suggested), ('linear', months, '1', True))
        it = by_account[self._account('12210400')]
        self.assertEqual((it.account_depreciation_id, it.account_depreciation_expense_id), (self._account('12281400'), self._account('67100060')))
        self.assertFalse([m.name for m in models if m.zf_missing('confirm')])
        self.assertEqual(set(models.journal_id.mapped('type')), {'general'})
        self.assertNotIn(self._account('12210100'), by_account, 'tanah tidak disusutkan')

    def test_asset_from_bill_is_ready_to_confirm(self):
        """Buat Aset dari baris tagihan memilih modelnya sendiri, dan akuntan tinggal mengonfirmasi."""
        bill = self._bill(self._account('12210400'))
        line = bill.line_ids.filtered('debit').with_user(self.user)
        asset = self.Asset.with_user(self.user).browse(line.action_clickerp_create_asset()['domain'][0][2])
        self.assertEqual((asset.model_id.account_asset_id, asset.method_number, asset.account_depreciation_expense_id),
                         (self._account('12210400'), 48, self._account('67100060')))
        asset.validate()
        self.assertEqual((asset.state, len(asset.depreciation_move_ids)), ('open', 48))

    def test_automatic_asset_uses_the_model_of_its_account(self):
        account = self._account('12210310')
        account.create_asset = 'validate'
        asset = self._bill(account).line_ids.asset_ids
        self.assertEqual((asset.state, asset.model_id.account_asset_id, asset.method_number), ('open', account, 96))
        own = self._models().filtered(lambda m: m.account_asset_id == account).copy({'name': 'Mobil 5 Tahun', 'method_number': 60})
        account.asset_model_id = own
        self.assertEqual(self._bill(account).line_ids.asset_ids.model_id, own, 'pilihan di akunnya didahulukan')

    def test_account_picked_in_the_form_brings_its_model(self):
        with Form(self.Asset.with_user(self.user)) as form:
            form.name = 'Genset kecil'
            form.original_value = 9600000
            form.account_asset_id = self._account('12210610')
        asset = form.save()
        self.assertEqual((asset.model_id.account_asset_id, asset.method_number, asset.account_depreciation_id),
                         (self._account('12210610'), 96, self._account('12281610')))
        with Form(self.Asset.with_user(self.user)) as form:
            form.name = 'Sudah diisi sendiri'
            form.method_number = 7
            form.account_asset_id = self._account('12210610')
        asset = form.save()
        self.assertEqual((asset.method_number, asset.method_period), (7, '12'), 'tujuh tahun yang diketik orang tidak menjadi tujuh bulan')
        self.assertTrue(asset.account_depreciation_id)

    def test_analytic_of_the_bill_line_survives(self):
        plan = self.env['account.analytic.plan'].create({'name': 'Cabang Uji'})
        branch = self.env['account.analytic.account'].create({'name': 'Cabang A', 'plan_id': plan.id})
        line = self._bill(self._account('12210400')).line_ids.filtered('debit')
        line.analytic_distribution = {str(branch.id): 100}
        asset = self.Asset.clickerp_create_from_lines(line)
        self.assertTrue(asset.model_id)
        self.assertEqual(asset.analytic_distribution, {str(branch.id): 100})

    def test_update_keeps_what_the_company_decided(self):
        """Pembaruan tidak menggandakan, tidak menimpa yang diubah, dan tidak menghidupkan yang diarsipkan atau dihapus."""
        models = self._models()
        changed, archived, deleted = models[0], models[1], models[2]
        changed.with_user(self.user).write({'name': 'Punya Kami', 'method_number': 36})
        self.assertFalse(changed.is_suggested, 'sesudah diubah, masa manfaatnya keputusan perusahaan')
        archived.active = False
        deleted_account = deleted.account_asset_id
        deleted.unlink()
        self.Asset._create_default_models()
        after = self._models(active_test=False)
        self.assertEqual(after, models - deleted)
        self.assertEqual((changed.name, changed.method_number, archived.active), ('Punya Kami', 36, False))
        self.assertNotIn(deleted_account, after.account_asset_id)

    def test_existing_company_model_is_respected(self):
        """Database lama: akun yang sudah punya model buatan perusahaan tidak diberi model kedua."""
        self._models(active_test=False).unlink()
        self.company.asset_model_defaults = False
        account = self._account('12210400')
        own = self.Asset.create({'name': 'Laptop Kami', 'state': 'model', 'account_asset_id': account.id})
        self.Asset._create_default_models()
        self.assertEqual(self._models().filtered(lambda m: m.account_asset_id == account), own)
        self.assertTrue(self._models() - own)

    def test_missing_accounts_are_skipped_quietly(self):
        self._models(active_test=False).unlink()
        self.company.asset_model_defaults = False
        self.env['ir.model.data'].search([('module', '=', 'account'), ('name', '=', f'{self.company.id}_l10n_id_12281400')]).unlink()
        bare = self.env['res.company'].create({'name': 'Tanpa Bagan Akun'})
        self.Asset._create_default_models()
        self.assertNotIn(self._account('12210400'), self._models().account_asset_id)
        self.assertIn(self._account('12210310'), self._models().account_asset_id)
        self.assertFalse(self.Asset.search([('company_id', '=', bare.id)]))

    def test_other_company_models_are_never_used(self):
        other = self.setup_other_company()['company']
        theirs = self.Asset.search([('state', '=', 'model'), ('company_id', '=', other.id)])
        self.assertTrue(theirs)
        with self.assertRaises(AccessError):
            theirs[0].with_user(self.user).with_company(self.company).read(['name'])
        account = self._account('12210400')
        self._models().filtered(lambda m: m.account_asset_id == account).active = False
        self.assertFalse(self.Asset._model_for(account, self.company))
