from . import controllers, lib, models, wizard


def post_init_hook(env):
    env['clickerp.wa.model.binding']._seed_conditional()
from . import action_info
