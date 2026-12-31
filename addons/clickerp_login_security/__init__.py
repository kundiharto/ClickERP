from datetime import timedelta

from . import models


def _keep_current_rules(env):
    """Modul kata sandi bawaan langsung mewajibkan delapan huruf saat dipasang. Di ClickERP, administrator yang menentukan kapan aturannya mulai.
    Aturan yang sudah dipakai sebelumnya tidak disentuh."""
    param = env['ir.config_parameter'].sudo().search([('key', '=', 'auth_password_policy.minlength')])
    if param.value == '8' and param.create_date > env.cr.now() - timedelta(hours=1):
        param.value = '0'


def _remove_choices(env):
    """Supaya pemasangan berikutnya kembali mulai dari keadaan mati."""
    env['ir.config_parameter'].sudo().search([('key', '=like', 'clickerp_login.%')]).unlink()
from . import action_info
