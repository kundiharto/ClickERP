"""Bagian yang bisa diisi dari profil. Urutannya urutan penerapan: yang dirujuk lebih dulu daripada yang merujuk.

    policy('sales.warranty', 'service', 'Aturan garansi', 'clickerp.warranty.policy')          satu aturan per perusahaan
    rows('stock.warehouses', 'stock', 'Gudang', 'stock.warehouse', ('code',), ('name', ...))    daftar, dikenali dari kuncinya

Isian aturan dibaca dari modelnya, jadi pilihan baru ikut tanpa mengubah berkas ini. Hak menerapkannya mengikuti hak tulis atas modelnya.
Penggajian sengaja tidak ada: angkanya harus dimasukkan dan diperiksa di halamannya sendiri.
"""
from typing import NamedTuple

from ..steps.identity import DEFAULT_NAMES
from .codec import Trouble

PARTS = {}


class Extra(NamedTuple):
    """Isian yang tidak tersimpan sebagai satu kolom, misalnya peran seorang pengguna."""
    label: str
    get: object             # record → nilai seperti di profil
    set: object             # record, nilai → menulis
    check: object           # env, nilai → nilai rapi, atau Trouble
    refs: str = ''          # model yang dirujuk isinya, bila berupa daftar nama


class Part(NamedTuple):
    key: str
    section: str
    title: str
    model: str
    keys: tuple = ()        # kosong = satu data; berisi = daftar yang dikenali dari isian ini
    names: tuple = ()       # isian yang boleh; kosong = semua pilihan di modelnya
    skip: tuple = ()        # isian yang harus diubah di halamannya sendiri
    gate: str = ''          # model yang hak tulisnya menentukan siapa yang boleh menerapkan, bila bukan `model`
    save: str = ''          # untuk halaman yang datanya bukan miliknya sendiri: tombol yang menyimpannya
    extras: dict = {}
    company_wide: bool = True       # False = satu untuk seluruh database
    create: bool = True
    adopt: object = None    # env, company → data bawaan yang belum dipakai, supaya tidak tertinggal di samping yang baru
    guard: object = None    # env, company → kalimat bila bagian ini tidak boleh lagi diubah dari profil
    check: object = None    # data sekarang, nama isian, nilai → kalimat bila nilainya berbahaya
    context: dict = {}


def _add(part):
    if part.key in PARTS:
        raise ValueError(f'{part.key}: bagian ini sudah didaftarkan')
    PARTS[part.key] = part


def policy(key, section, title, model, **options):
    _add(Part(key, section, title, model, **options))


def rows(key, section, title, model, keys, names, **options):
    _add(Part(key, section, title, model, keys=keys, names=names, **options))


# ---------------------------------------------------------------------- isian khusus
def _text(label):
    def check(env, value):
        if not isinstance(value, str):
            raise Trouble(f'{label}: harus berupa teks.')
        return value.strip()
    return check


def _texts(label, value):
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise Trouble(f'{label}: harus berupa daftar nama.')
    return sorted({item.strip() for item in value if item.strip()})


def _roles(env):
    privilege = env.ref('clickerp_roles.privilege_roles', raise_if_not_found=False)
    return privilege.sudo().group_ids if privilege else env['res.groups'].sudo()


def _check_roles(env, value):
    names, known = _texts('Peran', value), set(_roles(env).mapped('name'))
    if strange := [name for name in names if name not in known]:
        raise Trouble(f'Peran: “{strange[0]}” tidak ada.')
    return names


def _set_roles(user, value):
    roles = _roles(user.env)
    wanted = roles.filtered(lambda group: group.name in value)
    held = roles & user.sudo().group_ids
    user.write({'group_ids': [(3, group.id) for group in held - wanted] + [(4, group.id) for group in wanted - held]})


ROLES = Extra('Peran', lambda user: sorted((_roles(user.env) & user.sudo().group_ids).mapped('name')), _set_roles, _check_roles)


def _bank_number(journal, value):
    if value:
        journal.set_bank_account(value)
    else:
        journal.bank_account_id = False


def approvers(label, xmlid):
    """Orang yang memegang sebuah wewenang. Yang mendapatkannya dari perannya tidak ikut dihitung dan tidak dicabut."""
    def direct(env):
        group = env.ref(xmlid, raise_if_not_found=False)
        return group.sudo().user_ids if group else env['res.users']

    def get(company):
        return sorted(direct(company.env).filtered(lambda user: not user.share).mapped('login'))

    def put(company, value):
        env, group = company.env, company.env.ref(xmlid)
        held, wanted = direct(env).with_env(env), env['res.users'].search([('login', 'in', value)])
        (held - wanted).write({'group_ids': [(3, group.id)]})
        (wanted - held).write({'group_ids': [(4, group.id)]})

    def check(env, value):
        if not env.ref(xmlid, raise_if_not_found=False):
            raise Trouble(f'{label}: modulnya belum terpasang.')
        return _texts(label, value)
    return Extra(label, get, put, check, 'res.users')


# ---------------------------------------------------------------------- penjaga
def _untraded(env, company):
    if env['account.move'].sudo().search_count([('company_id', '=', company.id), ('state', '=', 'posted')], limit=1):
        return 'Sudah ada jurnal. Mengganti cara menilai persediaan sekarang mengubah nilai yang sudah tercatat, jadi lakukan di Pengaturan bersama akuntan.'
    return ''


def _next_number(sequence, name, value):
    if name == 'number_next_actual' and value < sequence.number_next_actual:
        return f'Nomor berikutnya tidak boleh mundur dari {sequence.number_next_actual}, karena nomornya bisa kembar.'
    return ''


def _unused_warehouse(env, company):
    houses = env['stock.warehouse'].search([('company_id', '=', company.id)])
    if len(houses) != 1 or houses.name not in (*DEFAULT_NAMES, company.name) or env['stock.move'].sudo().search_count([('company_id', '=', company.id)], limit=1):
        return env['stock.warehouse']
    return houses


def _unused_bank(env, company):
    banks = env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', company.id), ('bank_account_id', '=', False)], order='id')
    used = env['account.move'].sudo().search([('journal_id', 'in', banks.ids)]).journal_id
    return (banks - used)[:1]


def _unused_team(env, company):
    teams = env['crm.team'].search([('user_id', '=', False), ('crm_team_member_ids', '=', False), ('company_id', 'in', (False, company.id))], order='id')
    used = env['sale.order'].sudo().search([('team_id', 'in', teams.ids)]).team_id if 'sale.order' in env else env['crm.team']
    return (teams - used)[:1]


# ---------------------------------------------------------------------- identitas
ADDRESS = ('name', 'street', 'street2', 'city', 'zip', 'country_id', 'state_id', 'phone', 'email', 'website', 'vat', 'logo')
policy('identity.company', 'identity', 'Identitas perusahaan', 'res.company', names=ADDRESS)
policy('finance.valuation', 'finance', 'Cara menilai persediaan', 'res.company', names=('inventory_valuation', 'inventory_period', 'cost_method'), guard=_untraded)

# ---------------------------------------------------------------------- orang: dirujuk hampir semua aturan lain
rows('people.users', 'people', 'Pengguna dan peran', 'res.users', ('login',), ('name', 'email', 'lang', 'tz'), extras={'roles': ROLES},
     context={'no_reset_password': True})       # undangannya dikirim orang, bukan oleh profil
rows('staff.departments', 'staff', 'Departemen', 'hr.department', ('name', 'parent_id'), ())
rows('staff.jobs', 'staff', 'Jabatan', 'hr.job', ('name', 'department_id'), ())
rows('staff.employees', 'staff', 'Karyawan', 'hr.employee', ('name',), ('user_id', 'department_id', 'job_id', 'parent_id', 'work_email', 'work_phone'))
rows('staff.managers', 'staff', 'Kepala departemen', 'hr.department', ('name', 'parent_id'), ('manager_id',), create=False)

# ---------------------------------------------------------------------- produk dan gudang
rows('products.categories', 'products', 'Kategori produk', 'product.category', ('name', 'parent_id'), ('code', 'property_cost_method', 'serial_rule', 'recal_months', 'recal_skip'))
rows('stock.warehouses', 'stock', 'Gudang', 'stock.warehouse', ('code',), ('name', 'reception_steps', 'delivery_steps'), adopt=_unused_warehouse)
policy('stock.serial', 'stock', 'Nomor seri', 'clickerp.serial.policy')
rows('identity.numbering', 'identity', 'Nomor dokumen', 'ir.sequence', ('code',), ('prefix', 'suffix', 'padding', 'number_next_actual'), create=False, check=_next_number)

# ---------------------------------------------------------------------- keuangan
rows('finance.banks', 'finance', 'Rekening bank', 'account.journal', ('code',), ('name', 'currency_id'), adopt=_unused_bank,
     extras={'account_number': Extra('Nomor rekening', lambda journal: journal.bank_account_id.sudo().account_number or '', _bank_number, _text('Nomor rekening'))}, context={'default_type': 'bank'})
policy('finance.habits', 'finance', 'Kebiasaan pembukuan', 'res.company', names=('clickerp_month_closing', 'clickerp_followup_enabled', 'clickerp_loan_wait_days'))
# Kendali keuangan menolak dinyalakan selama belum ada penyetujunya
rows('people.approvals', 'people', 'Kategori persetujuan', 'clickerp.approval.category', ('name',),
     ('approval_minimum', 'sequential', 'manager_approval', 'allow_delegation', 'substitute_absent', 'approver_ids'), create=False)
policy('finance.control', 'finance', 'Kendali keuangan', 'clickerp.finance.control')
policy('finance.incoming', 'finance', 'Uang masuk dan pengembalian', 'clickerp.money.setup', save='action_save', skip=('money_portal_state',))
policy('finance.cash', 'finance', 'Prakiraan arus kas', 'clickerp.cash.plan')
policy('finance.currency', 'finance', 'Kurs otomatis', 'clickerp.currency.feed')
policy('finance.tax', 'finance', 'Pajak Indonesia', 'clickerp.tax.config')

# ---------------------------------------------------------------------- penjualan
rows('sales.terms', 'sales', 'Termin pembayaran', 'account.payment.term', ('name',), ('note', 'line_ids', 'early_discount', 'discount_percentage', 'discount_days'))
policy('sales.control', 'sales', 'Kendali penjualan', 'clickerp.sale.control')
policy('sales.validity', 'sales', 'Masa berlaku penawaran', 'res.company', names=('quotation_validity_days',))
policy('sales.approvers', 'sales', 'Penyetuju diskon', 'res.company', gate='res.users', names=('_',), extras={'logins': approvers('Penyetuju diskon', 'clickerp_pi_pricing.group_discount_approver')})
rows('sales.teams', 'sales', 'Tim penjualan', 'crm.team', ('name',), ('user_id', 'member_ids'), adopt=_unused_team)
rows('sales.pricing', 'sales', 'Batas harga dan diskon', 'pi.pricing.profile', ('name',), (
    'category_id', 'brand', 'floor_margin_pct', 'target_margin_pct', 'list_uplift_pct', 'fx_buffer_pct', 'cost_of_money_monthly_pct', 'admin_commission_pct', 'cost_fresh_days', 'cost_stale_days',
    'stale_buffer_pct', 'fx_spike_threshold_pct', 'rounding_step', 'max_negative_modifier_pct', 'max_positive_modifier_pct', 'validity_days', 'winloss_window_days'))
policy('identity.quotation', 'identity', 'Format penawaran', 'clickerp.quotation.layout')
policy('identity.purchase', 'identity', 'Format order pembelian', 'clickerp.purchase.layout')
policy('sales.recipients', 'sales', 'Penerima dokumen', 'clickerp.contact.recipient')
policy('sales.market', 'sales', 'Proyek pasar', 'clickerp.market.rule')
policy('sales.tender', 'sales', 'Jaminan tender', 'clickerp.tender.bond.rule')
policy('sales.demo', 'sales', 'Pinjaman demo', 'clickerp.demo.rule')
policy('sales.rental', 'sales', 'Sewa alat', 'clickerp.rental.rule')
policy('sales.subscription', 'sales', 'Langganan', 'clickerp.subscription.policy')
policy('sales.allocation', 'sales', 'Performa dan beban sales', 'clickerp.allocation.policy')
policy('sales.contribution', 'sales', 'Kontribusi penjualan', 'clickerp.contribution.policy')
policy('sales.report', 'sales', 'Laporan penjualan', 'clickerp.sales.report.policy')
policy('sales.publish', 'sales', 'ClickPublish', 'clickerp.publish.policy')

# ---------------------------------------------------------------------- layanan, SDM, dan keamanan
rows('service.teams', 'service', 'Tim layanan', 'clickerp.helpdesk.team', ('name',), (
    'description', 'visibility', 'member_ids', 'assign_method', 'use_sla', 'sla_ids', 'use_rating', 'use_website_form', 'use_auto_close', 'auto_close_days', 'allow_customer_close'))
policy('service.warranty', 'service', 'Garansi', 'clickerp.warranty.policy')
policy('service.recalibration', 'service', 'Kalibrasi ulang', 'clickerp.recal.policy')
policy('staff.policy', 'staff', 'Kebijakan SDM', 'hcm.policy')
policy('connections.privacy', 'connections', 'Privasi kontak', 'clickerp.partner.privacy')
policy('connections.login', 'connections', 'Keamanan masuk', 'clickerp.login.policy', company_wide=False)
policy('connections.backup', 'connections', 'Pencadangan', 'clickerp.backup.policy', company_wide=False)
