from . import models


def post_init_hook(env):
    """Perusahaan Rupiah yang belum rutin mengisi kurs sendiri langsung memakai kurs otomatis."""
    env['clickerp.currency.feed']._ensure_feeds()
from . import action_info
