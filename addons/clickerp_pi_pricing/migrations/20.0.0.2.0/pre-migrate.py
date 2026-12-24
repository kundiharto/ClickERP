"""Dua tingkat penyetuju menjadi satu peran "Penyetuju Diskon". Yang dulu ditunjuk langsung sebagai Tingkat 2 tetap menjadi penyetuju;
yang mendapatkannya otomatis dari peran lain, dan pemegang Tingkat 1, tidak lagi. Grup Tingkat 1 dihapus oleh pembaruan modul."""


def migrate(cr, version):
    cr.execute("""UPDATE ir_model_data SET name = 'group_discount_approver'
                   WHERE module = 'clickerp_pi_pricing' AND model = 'res.groups' AND name = 'group_pricing_approve_l2'""")
