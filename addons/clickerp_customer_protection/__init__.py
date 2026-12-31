from . import models, wizard


def post_init_hook(env):
    """Pelanggan yang sudah ada langsung punya perlindungan dari penawaran dan pembelian terakhirnya. PJ-nya tidak berubah."""
    env['clickerp.customer.protection']._sync_all()
from . import action_info
