"""Produk yang siap ditawarkan."""
from ..registry import DONE, MISSING, OFF, REVIEW, step

OWNER = dict(who='Administrator atau Admin Produk', groups=['base.group_system', 'clickerp_pi_core.group_pi_product_admin'], needs=['stock.quant', 'sale.order'], open='sale.product_template_action')
GOODS = [('type', '=', 'consu'), ('sale_ok', '=', True)]


def share(env, *domain):
    """(yang bermasalah, semua barang yang dijual)"""
    Product = env['product.template']
    return Product.search_count([*GOODS, *domain]), Product.search_count(GOODS)


def told(bad, total, text):
    if not total:
        return OFF
    return (REVIEW, f'{bad} dari {total} {text}') if bad else DONE


@step('products.exist', 'products', 'Daftar barang', level='must', why='Belum ada yang bisa ditawarkan.', **OWNER)
def _(env, company):
    _bad, total = share(env)
    return (DONE, f'{total} barang dijual') if total else MISSING


@step('products.tracked', 'products', 'Stoknya dilacak', why='Barangnya bisa terkirim terus tanpa stoknya berkurang.', **OWNER)
def _(env, company):
    return told(*share(env, ('is_storable', '=', False)), 'barang belum dilacak.')


@step('products.price', 'products', 'Harga jual', why='Penawaran keluar dengan harga nol bila tidak diperhatikan.', **OWNER)
def _(env, company):
    return told(*share(env, ('list_price', '<=', 1)), 'barang belum punya harga jual.')


@step('products.category', 'products', 'Kategori', why='Laporan dan aturan per kategori tidak menghitungnya.', **OWNER)
def _(env, company):
    return told(*share(env, ('categ_id', '=', False)), 'barang belum berkategori.')
