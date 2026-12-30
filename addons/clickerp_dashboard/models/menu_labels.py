"""Nama aplikasi di bilah samping, supaya petunjuk "Keuangan & Akuntansi ▸ …" dikenali. Sumbernya tetap satu: menu_map.js."""
import re

from odoo import api, models, tools
from odoo.tools import file_open

ENTRY = re.compile(r'"(\w+\.\w+)":\s*\["[^"]*",\s*"([^"]+)"')


class GuideService(models.AbstractModel):
    _inherit = 'clickerp.guide.service'

    @api.model
    @tools.ormcache(cache='templates')
    def _menu_labels(self):
        with file_open('clickerp_dashboard/static/src/sidebar/menu_map.js') as source:
            return {**super()._menu_labels(), **dict(ENTRY.findall(source.read()))}
