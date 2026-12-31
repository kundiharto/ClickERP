"""Pembukuan: yang menentukan benar tidaknya angka sejak transaksi pertama."""
from ..registry import DONE, MISSING, OFF, REVIEW, names, step

MANAGER = dict(who='Manajer Keuangan', groups=['account.group_account_manager'])


def posted(env, company, *domain):
    return env['account.move.line'].search_count([('company_id', '=', company.id), ('parent_state', '=', 'posted'), *domain], limit=1)


@step('finance.chart', 'finance', 'Mata uang, bagan akun, dan pajak', level='must', why='Semua dokumen dan pajaknya salah sejak awal, dan sulit diganti setelah ada transaksi.', who='Administrator',
      groups=['base.group_system'], needs=['account.move'], open='account.action_account_config')
def _(env, company):
    if not company.chart_template:
        return MISSING, 'Bagan akun belum dipilih.'
    country = env['account.chart.template']._get_chart_template_mapping().get(company.chart_template, {}).get('country_id')
    if company.country_id and country and country != company.country_id.id:
        return MISSING, f'Bagan akunnya bukan untuk {company.country_id.name}.'
    if company.country_id.code == 'ID' and company.currency_id.name != 'IDR':
        return REVIEW, f'Mata uangnya {company.currency_id.name}.'
    if not company.account_sale_tax_id:
        return REVIEW, 'Pajak penjualan bawaan belum dipilih.'
    return DONE, f'{company.currency_id.name}, {company.account_sale_tax_id.name}'


@step('finance.bank', 'finance', 'Rekening bank dan nomornya', level='must', why='Faktur tidak menyebut ke mana pelanggan membayar.', needs=['account.journal'], open='account.action_account_journal_form', **MANAGER)
def _(env, company):
    banks = env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', company.id)])
    numbered = banks.filtered('bank_account_id')
    if not numbered:
        return MISSING, 'Belum ada nomor rekening.'
    return (REVIEW, 'Tanpa nomor: %s.' % names(banks - numbered)) if banks - numbered else (DONE, names(banks))


@step('finance.valuation', 'finance', 'Cara menilai persediaan', level='must', why='Harga pokok dan laba bisa tercatat salah, dan caranya sebaiknya tidak diganti di tengah tahun.', who='Administrator',
      groups=['base.group_system'], needs=['stock.quant', 'account.move'], open='stock.action_stock_config_settings', setting=('stock', 'clickerp_inventory_value'))
def _(env, company):
    if company.inventory_valuation == 'periodic':
        return REVIEW, 'Periodik: labanya baru benar setelah persediaan ditutup.' if company.inventory_period != 'manual' else 'Periodik, dan penutupannya masih manual.'
    if company.cost_method == 'standard':
        return REVIEW, 'Harga pokoknya standar, jadi tidak mengikuti harga beli.'
    return DONE


@step('finance.opening', 'finance', 'Saldo awal', level='must', why='Neraca tidak menunjukkan kekayaan perusahaan yang sebenarnya.', needs=['account.move'], open='account.action_move_journal_line', **MANAGER)
def _(env, company):
    return DONE if posted(env, company, ('account_id.account_type', '=', 'equity')) else (MISSING, 'Belum ada jurnal ke akun modal.')


@step('finance.opening_stock', 'finance', 'Persediaan di pembukuan sama dengan stoknya', level='must', why='Stok awal tidak membuat jurnal sendiri. Bila saldonya berbeda, nilai persediaan di neraca salah.',
      needs=['stock.quant', 'account.move'], open='account.action_move_journal_line', **MANAGER)
def _(env, company):
    if company.inventory_valuation != 'real_time':
        return OFF
    accounts = company.account_stock_valuation_id | env['product.category'].with_company(company).search([]).property_stock_valuation_account_id
    if not accounts:
        return MISSING, 'Akun persediaan belum dipilih.'
    # Setelah berdagang, barang yang sudah diterima tetapi belum ditagih wajar membuat selisih. Yang bisa dipastikan hanya saldo awalnya sudah dijurnal.
    if env['account.move'].search_count([('company_id', '=', company.id), ('state', '=', 'posted'), ('move_type', '!=', 'entry')], limit=1):
        return DONE if posted(env, company, ('account_id', 'in', accounts.ids), ('move_id.move_type', '=', 'entry')) else (MISSING, 'Jurnal saldo awal belum memuat Persediaan.')
    [[value]] = env['stock.quant'].with_company(company)._read_group([('company_id', '=', company.id), ('location_id.usage', 'in', ('internal', 'transit'))], [], ['value:sum'])
    [[balance]] = env['account.move.line']._read_group([('company_id', '=', company.id), ('parent_state', '=', 'posted'), ('account_id', 'in', accounts.ids)], [], ['balance:sum'])
    value, balance = value or 0, balance or 0
    if not value and not balance:
        return MISSING, 'Belum ada stok awal.'
    if abs(value - balance) > max(abs(value), abs(balance)) * 0.01:
        return MISSING, 'Selisihnya lebih dari 1%.'
    return DONE


@step('finance.control', 'finance', 'Persetujuan uang keluar', why='Pembayaran berapa pun bisa dicatat satu orang tanpa diperiksa orang lain.', needs=['clickerp.finance.control'],
      open='clickerp_finance_control.action_finance_control', **MANAGER)
def _(env, company):
    control = env['clickerp.finance.control'].search([('company_id', '=', company.id)], limit=1)
    return DONE if control and not control.all_off else MISSING


@step('finance.incoming', 'finance', 'Uang masuk yang belum dikenali', why='Uang yang tidak cocok dengan faktur tidak ada yang menelusuri.', needs=['clickerp.money.setup'],
      open='clickerp_money_control.action_setup_open', **MANAGER)
def _(env, company):
    return DONE if company.money_user_id else (MISSING, 'Penanggung jawabnya belum dipilih.')
