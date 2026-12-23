from odoo.exceptions import UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_asset', 'zf3')
class TestAssetStage(TransactionCase):
    def test_draft_is_free_and_confirm_names_what_is_missing(self):
        """Kelengkapan aset baru dituntut saat Konfirmasi (ZF-042)."""
        asset = self.env['account.asset'].create({'name': 'Meja ZF3', 'original_value': 1000})
        self.assertIn('Akun Aset', asset.zf_missing('confirm'))
        asset.account_asset_id = self.env['account.account'].create({'code': '999191', 'name': 'Aset ZF3', 'account_type': 'asset_fixed'})
        with self.assertRaises(UserError) as cm:
            asset.validate()
        self.assertIn('Akun Beban Penyusutan', str(cm.exception))
        self.assertNotIn('Akun Aset', str(cm.exception))

    def test_new_asset_form_with_analytic_accounting(self):
        """Aset ▸ Baru tetap terbuka saat Akuntansi Analitik menyala, dan distribusinya ikut ke jurnal."""
        user = self.env['res.users'].create({'name': 'Akuntan Analitik', 'login': 'aset_analitik', 'group_ids': [(6, 0, [
            self.env.ref(g).id for g in ('base.group_user', 'account.group_account_manager', 'account.group_account_user', 'analytic.group_analytic_accounting')])]})
        with Form(self.env['account.asset'].with_user(user)) as f:
            f.name = 'Laptop Analitik'
            f.original_value = 12000
        asset = f.save()
        self.assertIn('analytic_precision', asset._fields)
        plan = self.env['account.analytic.plan'].create({'name': 'Proyek ZF3'})
        account = self.env['account.analytic.account'].create({'name': 'Cabang ZF3', 'plan_id': plan.id})
        asset.analytic_distribution = {str(account.id): 100}
        self.assertEqual(asset.copy().analytic_distribution, {str(account.id): 100})
