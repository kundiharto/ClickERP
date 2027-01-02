from . import lib
from . import models
from . import steps


def _open_first(env):
    """Di database yang benar-benar baru, administrator langsung disambut pemandunya."""
    admin = env.ref('base.user_admin', raise_if_not_found=False)
    people = env['res.users'].with_context(active_test=False).search_count([('share', '=', False), ('id', 'not in', (env.ref('base.user_root').id, admin.id if admin else 0))], limit=1)
    if admin and not admin.action_id and not people and not env['clickerp.migration']._used_already():
        admin.action_id = env.ref('clickerp_migration.action_start').id
