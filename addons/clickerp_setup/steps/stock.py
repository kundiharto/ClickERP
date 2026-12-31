"""Gudang dan isinya."""
from ..registry import DONE, MISSING, OFF, REVIEW, names, step
from .identity import DEFAULT_NAMES

MANAGER = dict(who='Manajer Gudang', groups=['stock.group_stock_manager'])


@step('stock.warehouse', 'stock', 'Nama dan alamat gudang', why='Surat jalan dan daftar transfer menyebut nama yang salah.', needs=['stock.warehouse'], open='stock.action_warehouse_form', **MANAGER)
def _(env, company):
    houses = env['stock.warehouse'].search([('company_id', '=', company.id)])
    default = houses.filtered(lambda house: house.name in DEFAULT_NAMES)
    if default:
        return REVIEW, 'Masih bernama “%s”.' % default[0].name
    return (DONE, names(houses)) if houses else MISSING


@step('stock.opening', 'stock', 'Stok awal', level='must', why='Semua barang terbaca Indent walau ada di rak.', needs=['stock.quant'], open='stock.action_view_inventory_tree', **MANAGER)
def _(env, company):
    waiting = env['stock.quant'].search_count([('company_id', '=', company.id), ('inventory_quantity_set', '=', True)])
    if waiting:
        return REVIEW, f'{waiting} hitungan belum diterapkan.'
    return DONE if env['stock.quant'].search_count([('company_id', '=', company.id), ('location_id.usage', '=', 'internal'), ('quantity', '>', 0)], limit=1) else MISSING


@step('stock.negative', 'stock', 'Tidak ada stok minus', why='Barangnya tercatat keluar sebelum masuk, jadi nilai dan harga pokoknya meleset.', needs=['stock.quant'], open='stock.action_view_inventory_tree', **MANAGER)
def _(env, company):
    count = env['stock.quant'].search_count([('company_id', '=', company.id), ('location_id.usage', '=', 'internal'), ('quantity', '<', 0)])
    return (REVIEW, f'{count} baris stok minus.') if count else DONE


@step('stock.serial', 'stock', 'Kapan nomor seri diminta', why='Garansi dan kalibrasi tidak bisa ditelusuri ke unitnya.', needs=['clickerp.serial.policy'], open='clickerp_serial.action_serial_policy', **MANAGER)
def _(env, company):
    policy = env['clickerp.serial.policy'].search([('company_id', '=', company.id)], limit=1)
    return DONE if policy.running else (MISSING, 'Belum dimulai.')


@step('stock.regions', 'stock', 'Daftar kota dan kecamatan', why='Kota diketik sendiri, jadi ejaannya berbeda-beda.', who='Administrator', groups=['base.group_system'], needs=['clickerp.address.service'],
      open='clickerp_address.action_address_settings')
def _(env, company):
    if company.country_id.code != 'ID':
        return OFF
    count = env['res.city'].search_count([('country_id', '=', company.country_id.id)])
    return (DONE, f'{count} kota dan kabupaten') if count > 400 else MISSING
