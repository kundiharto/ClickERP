from odoo import models

SHOWN = 3


class MyWork(models.AbstractModel):
    _inherit = 'clickerp.my.work'

    def _documents(self, taken):
        return super()._documents(taken) + self._ending_warranties(taken)

    def _ending_warranties(self, taken):
        """Satu baris per pelanggan, supaya ia dihubungi sekali untuk semua barangnya."""
        Unit = self.env['clickerp.customer.unit']
        if not Unit.has_access('read') or not self.env['clickerp.warranty.policy']._for(self.env.company).remind:
            return []
        domain, out = [('user_id', '=', self.env.uid), *Unit._ending_domain()], []
        groups = list(Unit.search(domain, order='warranty_end, id').grouped('partner_id').items())
        for partner, units in groups[:SHOWN]:
            first = units[0]
            if (first._name, first.id) not in taken:
                out.append(self._item('document', f'warranty-{first.id}', f'{partner.sudo().name} · {sum(units.mapped("qty")):g} barang', first.warranty_end,
                                      sub=self.env._('Garansinya segera habis. Tawarkan perpanjangan, atau tandai tidak diperpanjang'), origin=self.env._('Garansi'), model=first._name, res_id=first.id))
        rest = groups[SHOWN:]
        if rest:
            out.append(self._item('document', 'warranty-rest', self.env._('%(p)s pelanggan lain, garansinya segera habis', p=len(rest)), rest[0][1][0].warranty_end, sub=self.env._('Buka daftarnya'), origin=self.env._('Garansi'),
                                  action={'type': 'ir.actions.act_window', 'name': self.env._('Garansi Segera Habis'), 'res_model': Unit._name, 'domain': domain, 'views': [(False, 'list'), (False, 'form')], 'context': {'group_by': 'partner_id'}}))
        return out
