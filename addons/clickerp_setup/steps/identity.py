"""Identitas perusahaan: yang tercetak di setiap surat."""
from ..registry import DONE, MISSING, REVIEW, step

ADMIN = dict(who='Administrator', groups=['base.group_system'], open='base.action_res_company_form')
DEFAULT_NAMES = ('My Company', 'YourCompany', 'Perusahaan Saya')


@step('identity.name', 'identity', 'Nama perusahaan', level='must', why='Nama ini tercetak di semua surat.', **ADMIN)
def _(env, company):
    return (MISSING, f'Masih “{company.name}”.') if company.name.strip() in DEFAULT_NAMES else (DONE, company.name)


@step('identity.address', 'identity', 'Alamat dan telepon', level='must', why='Kepala surat tercetak tanpa alamat, atau dengan negara yang salah.', **ADMIN)
def _(env, company):
    blank = [label for name, label in (('street', 'jalan'), ('city', 'kota'), ('country_id', 'negara'), ('phone', 'telepon'), ('email', 'email')) if not company[name]]
    return (MISSING, 'Belum diisi: %s.' % ', '.join(blank)) if blank else (DONE, f'{company.city}, {company.country_id.name}')


@step('identity.logo', 'identity', 'Logo', level='must', why='Penawaran dan faktur ke pelanggan tercetak dengan logo ClickERP.', **ADMIN)
def _(env, company):
    return MISSING if not company.logo or company.uses_default_logo else DONE


@step('identity.tax_number', 'identity', 'NPWP', why='Faktur pajak tidak bisa dibuat tanpa NPWP perusahaan.', **ADMIN)
def _(env, company):
    return DONE if company.vat else MISSING


@step('identity.quotation', 'identity', 'Format penawaran', why='Penawaran memakai tampilan bawaan, tanpa rekening dan ketentuan perusahaan.', who='Manajer Penjualan',
      groups=['sales_team.group_sale_manager'], needs=['clickerp.quotation.layout'], open='clickerp_quotation.action_layout_current')
def _(env, company):
    layout = env['clickerp.quotation.layout'].search([('company_id', '=', company.id)], limit=1)
    if not layout or not layout.logo and not layout.footer_name and not layout.bank_lines:
        return MISSING
    return DONE if layout.bank_lines else (REVIEW, 'Nomor rekening belum dicantumkan.')
