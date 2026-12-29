from odoo import fields, models
from odoo.tools import format_date

from .mixin import CORRECTION


class CrmLead(models.Model):
    _name = 'crm.lead'
    _inherit = ['crm.lead', 'clickerp.ownership.mixin']
    _ownership_source_field = 'source_id'
    _ownership_triggers = ('partner_id', 'team_id')

    def _merge_dependences(self, opportunities):
        """Peluang yang kalah dihapus. Siapa yang mencatat dan memegangnya dipindahkan dulu ke peluang yang dipertahankan."""
        res = super()._merge_dependences(opportunities)
        History, head = self.env['clickerp.ownership.history'].sudo(), self.sudo()
        for lead in opportunities.sudo():
            old = History.search([('res_model', '=', self._name), ('res_id', '=', lead.id)], order='changed_at, id')
            History.create([{**row, 'res_id': head.id} for row in old.copy_data()])
            History.create({'res_model': self._name, 'res_id': head.id, 'res_name': head.display_name, 'kind': 'merged', 'company_id': head.company_id.id,
                            'first_touch_user_id': lead.first_touch_user_id.id, 'previous_owner_id': lead.user_id.id, 'lead_source': lead.source_id.display_name or False,
                            'changed_by_user_id': False if self.env.user._is_superuser() else self.env.uid, 'is_system': self.env.su,
                            'summary': self.env._('%(name)s: dicatat %(first)s pada %(day)s, PJ %(owner)s', name=lead.name, first=lead.first_touch_user_id.name or self.env._('tidak diketahui'),
                                                  day=format_date(self.env, lead.create_date), owner=lead.user_id.name or self.env._('kosong'))})
        first = (self | opportunities).sudo().filtered('first_touch_user_id').sorted(lambda r: (r.create_date, r.id))[:1]
        if first and first.first_touch_user_id != head.first_touch_user_id:
            head.with_context(ownership_correction=CORRECTION, ownership_reason=self.env._('Peluang yang lebih dulu dicatat ikut digabung')).first_touch_user_id = first.first_touch_user_id
        return res


class ResPartner(models.Model):
    _name = 'res.partner'
    _inherit = ['res.partner', 'clickerp.ownership.mixin']
    _ownership_source_field = 'lead_source_id'
    _ownership_triggers = ('parent_id',)

    lead_source_id = fields.Many2one('utm.source', 'Sumber Lead', copy=False, index='btree_not_null', ondelete='restrict',
                                     help='Dari mana pelanggan ini pertama kali datang. Terkunci setelah disimpan.')


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'clickerp.ownership.mixin']
    _ownership_triggers = ('partner_id',)
