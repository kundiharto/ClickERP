from . import lib
from . import models
from . import controllers


def post_init_hook(env):
    """Pasang ekstensi pg_trgm (bila diizinkan) lalu backfill alamat lama secara idempoten (status legacy)."""
    env['clickerp.address.service']._ensure_trgm()
    env['clickerp.partner.address']._backfill_from_partners()
