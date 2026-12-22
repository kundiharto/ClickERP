from odoo.exceptions import UserError
from odoo.tests import tagged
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
