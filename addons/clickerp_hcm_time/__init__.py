from . import models
from . import wizard


def post_init_hook(env):
    env['hr.work.entry.type'].with_context(active_test=False).search([])._hcm_hide_non_leave()
from . import action_info
