from . import models
from . import action_info
from . import wizard


def post_init_hook(env):
    """Hitung skor dossier awal (terbatas; sisanya diselesaikan cron harian)."""
    env['pi.dossier.service']._refresh_all(limit=2000)
