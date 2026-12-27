from . import models


def post_init_hook(env):
    """Kategori yang dari namanya memang berisi alat standar langsung diingatkan; sisanya dipilih Manajer Mutu."""
    env['maintenance.equipment.category']._enable_by_name()
