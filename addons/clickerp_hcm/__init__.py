from . import lib, models


def uninstall_hook(env):
    """Data bersandi tidak boleh ditinggal tanpa pembacanya."""
    env['hcm.vault']._check_can_uninstall()


def post_init_hook(env):
    for company in env['res.company'].search([]):
        env['hcm.policy']._for(company)
    env['hr.employee'].with_context(active_test=False).search([])._hcm_assign_code()
    env['hcm.asset.handover']._adopt_existing()
from . import action_info
