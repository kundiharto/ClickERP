from . import services
from . import models
from . import wizard
from . import controllers


def post_init_hook(env):
    """Pasang pg_trgm + indeks GIN (anggun bila tidak diizinkan), lalu backfill field bayangan secara idempoten."""
    env['partner.dedupe.service']._ensure_trgm_index()
    env['res.partner']._dedupe_backfill()
from . import action_info
