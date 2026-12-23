from odoo import api, models


class DomainEvent(models.Model):
    _inherit = 'clickerp.domain.event'

    @api.model
    @api.ormcache('code')
    def _handlers_for(self, code):
        """Pemindaian seluruh registri mahal bila tiap dokumen memicu peristiwa. Daftarnya tetap selama registri tidak dimuat ulang."""
        return tuple(super()._handlers_for(code))
