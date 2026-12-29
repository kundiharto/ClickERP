from . import models


def _mask_old_history(env):
    """Dipanggil sekali saat dipasang."""
    env['clickerp.partner.privacy']._mask_history()
