from . import models


def post_init_hook(env):
    env['res.company']._start_in_indonesia()
