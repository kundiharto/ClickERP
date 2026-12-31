from . import models
from . import action_info
from . import wizard


def _post_init(env):
    env['pi.brand']._link_existing_text()
