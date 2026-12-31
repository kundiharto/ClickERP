"""Penjelasan tombol kemampuan produk."""
from odoo.addons.clickerp_guide.action_info import describe

describe(['product.template', 'product.product'], 'action_pi_prepare_capabilities', 'medium',
         'Menambah baris kosong parameter kemampuan sesuai kategori produk, tinggal diisi angkanya.',
         effects=['Parameter yang sudah ada tidak diubah.'], undo='Baris yang tidak diperlukan dapat dihapus.')
