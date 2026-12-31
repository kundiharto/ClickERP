from . import models
from . import action_info
from . import wizard


def post_init_hook(env):
    """Isi master lengkap saat dipasang. Dijalankan di sini, bukan di modul satuan, supaya kategori percontohan Dossier sudah ada dan dipakai ulang."""
    env['pi.catalog.seed']._run()
