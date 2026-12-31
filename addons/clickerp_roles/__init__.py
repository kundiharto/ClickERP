from . import action_info
from . import models


def post_init_hook(env):
    """Pilihan awal untuk perusahaan yang baru dibuat. Yang sudah punya jurnal tidak diubah, dan semuanya bisa diganti di Pengaturan."""
    for company in env['res.company'].search([]):
        if not env['account.move'].search_count([('company_id', '=', company.id)], limit=1):
            company.stock_text_confirmation = False      # bawaannya menawarkan SMS berbayar lewat layanan luar negeri untuk setiap pengiriman
            company.cost_method = 'average'             # harga beli barang dagang berubah-ubah
            company.inventory_valuation = 'real_time'    # harga pokok dan nilai stok tercatat saat itu juga, tanpa menunggu penutupan
