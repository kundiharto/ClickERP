from odoo import models


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        info = super().session_info()
        if self.env.user and self.env.user._is_internal():
            info['login_setup'] = self.env.user._login_setup()
        return info
