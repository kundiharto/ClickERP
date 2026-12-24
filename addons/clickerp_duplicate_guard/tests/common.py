from odoo.tests import Form
from odoo.tests.common import TransactionCase


class GuardCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Tes ini menguji penjaga ganda, bukan kebijakan modul lain
        cls.env['ir.config_parameter'].sudo().set_str('clickerp_pi.enforcement_mode', 'observe')
        cls.company = cls.env.company
        Partner = cls.env['res.partner'].with_context(skip_dedupe_check=True)
        cls.vendor = Partner.create({'name': 'PT Pemasok Uji Ganda'})
        cls.other_vendor = Partner.create({'name': 'PT Pemasok Lain Uji'})
        cls.customer = Partner.create({'name': 'PT Pelanggan Uji Ganda', 'is_company': True})
        cls.contact = Partner.create({'name': 'Bagian Pembelian Uji', 'parent_id': cls.customer.id})
        cls.product = cls.env['product.product'].create({'name': 'Barang Uji Ganda', 'type': 'consu', 'list_price': 100000.0, 'taxes_id': False,
                                                         'supplier_taxes_id': False})
        # Superuser dan proses otomatis tidak ditahan, jadi tes berjalan sebagai staf biasa
        staff = cls.new_user('staf_ganda', 'base.group_system', 'account.group_account_user', 'account.group_account_manager',
                             'sales_team.group_sale_manager', 'hr.group_hr_manager', 'clickerp_pi_core.group_pi_sales')
        cls.env = cls.env(user=staff)
        for name in ('vendor', 'other_vendor', 'customer', 'contact', 'product'):
            setattr(cls, name, getattr(cls, name).with_env(cls.env))

    def save(self, record_or_model, vals):
        """Simpan seperti tombol Simpan di layar."""
        rows = record_or_model.web_save(vals, {})
        return record_or_model.browse(rows[0]['id'])

    def found(self, record):
        """Nama data serupa yang ditampilkan di atas formulir."""
        record.invalidate_recordset(['clickerp_duplicates'])
        return [item['name'] for item in (record.clickerp_duplicates or {}).get('items', [])]

    @classmethod
    def new_user(cls, login, *groups):
        return cls.env['res.users'].sudo().with_context(no_reset_password=True, skip_dedupe_check=True).create({
            'name': login, 'login': login, 'email': f'{login}@uji.test',
            'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})


__all__ = ['Form', 'GuardCommon']
