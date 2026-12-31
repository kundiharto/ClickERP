from . import lib
from . import models
from . import wizard


def uninstall_hook(env):
    """Formulir bawaan kembali mengirim email; tanpa CRM, formulir yang menuju peluang akan ditolak."""
    view = env.ref('website.contactus', raise_if_not_found=False)
    if view and 'data-model_name="crm.lead"' in (view.arch_db or ''):
        view.reset_arch(mode='hard')
from . import action_info
