from . import controllers
from . import models


def post_init_hook(env):
    env['stock.warehouse']._sale_ready_setup()
from . import action_info
