from . import models


def post_init_hook(env):
    """Produk yang sudah ada diperlakukan menurut DK-14: aktif dengan penawaran bersyarat sementara (idempoten)."""
    env['pi.commercial.service']._backfill_legacy()
