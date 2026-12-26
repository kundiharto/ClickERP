from odoo import api, models


class HcmMySpace(models.AbstractModel):
    _inherit = 'hcm.my.space'

    @api.model
    def _section_names(self):
        return [*super()._section_names(), 'pulse']

    def _section_pulse(self, employee):
        _, waiting = self.env._, self.env['hcm.pulse']._mine()
        if not waiting:
            return None
        return {'title': _('Survei Tanpa Nama'), 'icon': 'forum', 'facts': [], 'note': _('Jawaban tidak disimpan bersama nama atau waktunya.'),
                'rows': [{'name': pulse.name, 'sub': _('Sampai %s', self._day(pulse.date_end))} for pulse in waiting],
                'buttons': [{'label': _('Isi Survei'), 'primary': True, 'action': {'type': 'ir.actions.client', 'tag': 'clickerp_hcm_pulse', 'name': waiting[0].name, 'params': {'pulse_id': waiting[0].id}}}]}
