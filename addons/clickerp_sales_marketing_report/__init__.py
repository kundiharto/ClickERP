from . import controllers, lib, models


def post_init_hook(env):
    """Pesanan yang sudah terkonfirmasi sebelum modul dipasang: waktu konfirmasinya adalah tanggal pesanannya."""
    env.cr.execute("UPDATE sale_order SET first_confirmed_at = date_order WHERE state = 'sale' AND first_confirmed_at IS NULL")
from . import action_info
