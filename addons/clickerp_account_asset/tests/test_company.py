from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_account_asset')
class TestAssetCompany(TransactionCase):

    def test_asset_of_another_company_is_hidden(self):
        """Nilai perolehan dan nilai buku hanya terbaca di perusahaan pemilik asetnya."""
        other = self.env['res.company'].create({'name': 'Perusahaan Aset Lain'})
        ours, theirs = self.env['account.asset'].create([{'name': 'Aset Uji', 'original_value': 1000, 'company_id': c.id} for c in (self.env.company, other)])
        user = new_test_user(self.env, 'aset_a', groups='base.group_user,account.group_account_user')
        Asset = self.env['account.asset'].with_user(user)
        self.assertEqual(Asset.search([('id', 'in', (ours | theirs).ids)]), ours)
        with self.assertRaises(AccessError):
            Asset.browse(theirs.id).read(['original_value'])
