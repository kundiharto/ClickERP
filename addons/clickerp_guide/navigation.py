"""Petunjuk yang bisa diklik: galat yang membawa tombol menuju tempat membereskannya.

    from odoo.addons.clickerp_guide.navigation import guide_error

    raise guide_error(self.env, self.env._('Akun titipan belum dipilih. Isi di Uang Masuk & Pengembalian ▸ Pengaturan.'),
                      'clickerp_money_control.action_setup', self.env._('Buka Pengaturan'), record=self)

Yang berhak mendapat tombolnya. Yang tidak berhak mendapat penjelasannya, peran yang mengerjakannya, dan (bila `record` boleh dibacanya)
tombol "Minta Bantuan". Kelasnya tetap turunan `UserError`, `ValidationError`, atau `AccessError`, jadi impor, API, dan pekerjaan terjadwal
yang menangkap galat itu berjalan seperti biasa dan membaca kalimat yang sama.
"""
import logging

from markupsafe import Markup

from odoo.exceptions import AccessError, RedirectWarning, UserError, ValidationError

_logger = logging.getLogger(__name__)

SETTINGS_ACTION = 'base_setup.action_general_configuration'


class GuideWarning(RedirectWarning, UserError):
    """Galat dengan tombol tujuan. `args` sama dengan RedirectWarning: (pesan, aksi, label tombol, konteks)."""

    def __init__(self, message, action, button_text, additional_context=None):
        Exception.__init__(self, message, action, button_text, additional_context)

    def __str__(self):
        return str(self.args[0])


class GuideValidationWarning(GuideWarning, ValidationError):
    pass


class GuideAccessError(AccessError):
    """Tetap AccessError bagi API; tombolnya ada di `context`, bukan di `args`."""


def guide_error(env, message, action, button, context=None, *, kind=UserError, domain=None, res_id=None, operation='write', record=None):
    """Galat siap di-`raise`, sesuai hak pengguna atas tujuannya.

    :param action: ID XML aksi. URL dan ID yang tidak dikenal ditolak, dan galatnya kembali menjadi teks biasa.
    :param context: konteks tambahan bagi aksinya, mis. `default_…`, `search_default_…`.
    :param domain: saringan pasti, bila konteks saja belum cukup.
    :param res_id: buka satu rekaman langsung pada formulirnya.
    :param operation: hak yang diperlukan untuk membereskannya. 'read' bila cukup melihat.
    :param record: dokumen tempat masalahnya terjadi; permintaan bantuan dicatat di sana.
    """
    service = env['clickerp.guide.service'].sudo(False)
    if env.user.share:
        return kind(message)        # pelanggan di portal tidak mengenal layar dan peran kita
    try:
        target = service._target(action, context=context, domain=domain, res_id=res_id, operation=operation)
    except ValueError:
        if not isinstance(action, str) or action.split('.')[0] in env.registry._init_modules:
            _logger.exception('Tujuan petunjuk %r tidak sah', action)
        return kind(message)        # modul tujuannya memang tidak dipasang
    if not target['allowed']:
        error = kind('\n\n'.join(filter(None, [service._without_orders(message), service._who_text(target)])))
        help_token = service._help_token(target, message, button, record)
        if help_token:
            error.context = {'clickerp_guide': {'help': help_token}}
        return error
    if issubclass(kind, AccessError):
        error = GuideAccessError(message)
        error.context = {'clickerp_guide': {'links': [{'label': button, 'action': target['action'], 'context': target['context']}]}}
        return error
    return (GuideValidationWarning if issubclass(kind, ValidationError) else GuideWarning)(message, target['action'], button, target['context'])


def guide_note(env, text, action, label, user=None):
    """Isi pesan atau aktivitas dengan tautan ke tujuannya. Tautannya hanya disertakan bila `user`, penerimanya, berhak membukanya."""
    note, service = Markup('<p>%s</p>') % text, env['clickerp.guide.service']
    try:
        target = service.with_user(user or env.user)._target(action, operation='read')
    except ValueError:
        return note
    return note + Markup('<p>%s</p>') % service._guide_link(action, label) if target['allowed'] else note


def guide_toast(env, message, action, label, **params):
    """Pemberitahuan singkat di layar dengan tautan ke tujuannya (bila berhak)."""
    service, params = env['clickerp.guide.service'].sudo(False), {'type': 'success', **params, 'message': message}
    try:
        target = service._target(action, operation='read')
    except ValueError:
        target = {'allowed': False}
    if target['allowed']:
        params.update(message=message.replace('%', '%%') + ' %s', links=[{'label': label, 'url': f'/odoo/action-{action}'}])
    return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': params}


def settings_error(env, message, app, setting=None, button=None, *, kind=UserError, record=None):
    """Seperti `guide_error`, menuju Pengaturan ▸ aplikasi `app` (nama teknisnya), dengan bagian ber-id `setting` tersorot."""
    context = {'module': app, 'clickerp_setting': setting} if setting else {'module': app}
    return guide_error(env, message, SETTINGS_ACTION, button or env._('Buka Pengaturan'), context, kind=kind, operation='create', record=record)
