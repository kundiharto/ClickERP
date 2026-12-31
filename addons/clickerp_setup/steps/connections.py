"""Yang menghubungkan ClickERP ke luar, dan yang melindungi isinya. Rahasianya tidak pernah ditampilkan."""
from urllib.parse import urlsplit

from ..registry import DONE, MISSING, REVIEW, step

ADMIN = dict(who='Administrator', groups=['base.group_system'])


@step('connections.email', 'connections', 'Email keluar', level='must', why='Penawaran, undangan, dan pengingat tidak terkirim.', needs=['ir.mail_server'], open='base.action_ir_mail_server_list', **ADMIN)
def _(env, company):
    return DONE if env['ir.mail_server'].search_count([], limit=1) else MISSING


@step('connections.address', 'connections', 'Alamat ClickERP', why='Tautan di email pelanggan menunjuk ke komputer ini saja, jadi tidak bisa dibuka.', open='base_setup.action_general_configuration', **ADMIN)
def _(env, company):
    parts = urlsplit(env['ir.config_parameter'].get_str('web.base.url') or '')
    if not parts.hostname or parts.hostname in ('localhost', '127.0.0.1', '::1'):
        return MISSING, 'Masih alamat komputer ini.'
    return DONE if parts.scheme == 'https' else (REVIEW, 'Belum memakai HTTPS.')


@step('connections.backup', 'connections', 'Pencadangan', level='must', why='Bila komputernya rusak, semua data hilang.', needs=['clickerp.backup.policy'], open='clickerp_backup.action_backup', **ADMIN)
def _(env, company):
    policy = env['clickerp.backup.policy'].search([], limit=1)
    return (DONE if policy.health == 'ok' else MISSING) if policy else MISSING


@step('connections.second_copy', 'connections', 'Cadangan di tempat kedua', why='Cadangan di komputer yang sama ikut hilang bila komputernya dicuri atau terbakar.', needs=['clickerp.backup.policy'],
      open='clickerp_backup.action_backup', **ADMIN)
def _(env, company):
    place = env['clickerp.backup.policy'].search([], limit=1).second_place or 'off'
    if place == 'sealed':
        return DONE
    return (MISSING, 'Belum diatur.') if place == 'off' else (REVIEW, 'Belum aman; lihat penjelasannya di Pencadangan.')


@step('connections.staff_key', 'connections', 'Data pribadi karyawan disandikan', why='Nomor KTP dan rekening karyawan terbaca oleh siapa pun yang memegang salinan databasenya.', who='Administrator',
      groups=['base.group_system', 'hr.group_hr_manager'], needs=['hcm.policy'], open='clickerp_hcm.action_policy')
def _(env, company):
    state = env['hcm.policy'].search([('company_id', '=', company.id)], limit=1).vault_state or 'off'
    return DONE if state == 'on' else (REVIEW, 'Kuncinya siap, tetapi belum diaktifkan.') if state == 'ready' else MISSING


@step('connections.whatsapp', 'connections', 'WhatsApp', why='Pesan ke pelanggan dikirim dan dicatat sendiri-sendiri di ponsel.', needs=['clickerp.wa.config'], open='clickerp_wa_hub.action_wa_inbox', **ADMIN)
def _(env, company):
    return MISSING if env['clickerp.wa.config']._problems() else DONE
