from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_payroll_id', 'zf1')
class TestIdentityNumbers(TransactionCase):
    """Nomor identitas karyawan yang salah panjang atau dipakai dua orang langsung tertangkap (ZF-031)."""

    def test_length_and_uniqueness(self):
        a = self.env['hr.employee'].create({'name': 'Karyawan ZF A'}).version_id
        b = self.env['hr.employee'].create({'name': 'Karyawan ZF B'}).version_id
        a.l10n_id_npwp = '3171.2345.6789.0001'
        for field, bad in (('l10n_id_npwp', '12345'), ('l10n_id_bpjs_kes_no', '123'), ('l10n_id_bpjs_tk_no', '123')):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                b[field] = bad
        with self.assertRaises(ValidationError), self.cr.savepoint():
            b.l10n_id_npwp = '3171234567890001'
        b.write({'l10n_id_npwp': '3171234567890002', 'l10n_id_bpjs_kes_no': '0001234567890', 'l10n_id_bpjs_tk_no': '12345678901'})
