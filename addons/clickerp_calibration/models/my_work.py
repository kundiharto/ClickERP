from datetime import datetime, time, timedelta

from odoo import fields, models
from odoo.addons.clickerp_project.models.my_work import LIMIT

from .equipment import CLOSED

AHEAD_DAYS = 30


class MyWork(models.AbstractModel):
    _inherit = 'clickerp.my.work'

    def _documents(self, taken):
        """Perawatan dan kalibrasi yang ditugaskan ke pengguna ini. Jadwal yang masih jauh belum ditampilkan."""
        out = super()._documents(taken)
        Request = self.env['maintenance.request']
        if not Request.has_access('read'):
            return out
        days = max([AHEAD_DAYS, *self.env['maintenance.equipment.category'].sudo().search([('needs_calibration', '=', True)]).mapped('calibration_warn_days')])
        until = datetime.combine(fields.Date.context_today(self) + timedelta(days=days + 1), time())
        found = Request.search([('user_ids', 'in', self.env.uid), ('state', 'not in', CLOSED), '|', ('schedule_date', '=', False), ('schedule_date', '<', until)], order='schedule_date, id', limit=LIMIT)
        for request in found.filtered(lambda r: (r._name, r.id) not in taken):
            tool = request.equipment_id.sudo()
            calibration = request.maintenance_type == 'preventive' and tool.needs_calibration
            title = request.name if not tool.name or tool.name in request.name else f'{request.name} · {tool.name}'
            out.append(self._item('document', f'maintenance.request-{request.id}', title, self._local_day(request.schedule_date), sub='Kalibrasi alat, lalu tandai selesai' if calibration else 'Kerjakan, lalu tandai selesai',
                                  origin='Kalibrasi' if calibration else 'Perawatan', model=request._name, res_id=request.id))
        return out
