from . import models, wizard


def post_init_hook(env):
    """Pencatat pertama data lama = pembuatnya, bila pembuatnya pengguna internal. Riwayat lama tidak dikarang."""
    for table in ('crm_lead', 'res_partner', 'sale_order'):
        env.cr.execute(f"""UPDATE {table} r SET first_touch_user_id = u.id FROM res_users u
                            WHERE u.id = r.create_uid AND r.first_touch_user_id IS NULL AND NOT u.share AND u.id != %s""", [env.ref('base.user_root').id])
    env.invalidate_all()
from . import action_info
