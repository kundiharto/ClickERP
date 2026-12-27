from odoo import models
from odoo.addons.clickerp_project.models.my_work import LIMIT

from .result import ISSUER

SHOWN = 5      # pelanggan yang tampil sendiri-sendiri; sisanya satu baris supaya Pekerjaan Saya tidak penuh


class MyWork(models.AbstractModel):
    _inherit = 'clickerp.my.work'

    def _documents(self, taken):
        return super()._documents(taken) + self._recal_units(taken) + self._recal_results(taken)

    def _recal_units(self, taken):
        """Satu baris per pelanggan, supaya ia dihubungi sekali untuk semua alatnya. Yang terdekat tampil sendiri, sisanya diringkas."""
        Unit = self.env['clickerp.customer.unit']
        if not Unit.has_access('read') or not self.env['clickerp.recal.policy']._for(self.env.company).remind:
            return []
        mine, out = [('user_id', '=', self.env.uid)], []
        for domain, sub, origin in ((Unit._offer_domain(), 'Hubungi pelanggan, lalu klik “Buat Penawaran Kalibrasi”', 'Kalibrasi ulang'),
                                    ([('company_id', '=', self.env.company.id), ('service_state', '=', 'sale')], 'Setelah dikalibrasi, catat hasil atau sertifikatnya', 'Kalibrasi dipesan')):
            groups = {p: units for p, units in Unit.search([*mine, *domain], order='due_date, id').grouped('partner_id').items() if not any((u._name, u.id) in taken for u in units)}
            for partner, units in list(groups.items())[:SHOWN]:
                first = units[0]
                out.append(self._item('document', f'{first._name}-{first.id}', f'{partner.sudo().name} · {sum(units.mapped("qty")):g} alat', first.due_date, sub=sub, origin=origin, model=first._name, res_id=first.id))
            rest = list(groups.values())[SHOWN:]
            if rest:
                out.append(self._item('document', f'{Unit._name}-rest-{origin}', f'{len(rest)} pelanggan lain · {sum(sum(units.mapped("qty")) for units in rest):g} alat', rest[0][0].due_date, sub='Buka daftarnya', origin=origin, model=Unit._name, res_id=False,
                                      action={'type': 'ir.actions.act_window', 'name': origin, 'res_model': Unit._name, 'domain': [*mine, *domain], 'views': [(False, 'list'), (False, 'form')], 'context': {'group_by': ['partner_id']}}))
        return out

    def _recal_results(self, taken):
        Result = self.env['clickerp.calibration.result']
        if not Result.has_access('write'):
            return []
        company = [('company_id', '=', self.env.company.id)]
        groups = [(Result.search([*company, ('state', '=', 'draft'), ('technician_id', '=', self.env.uid)], limit=LIMIT), 'Isi hasil ukurnya, lalu ajukan')]
        if self.env.user.has_group(ISSUER):
            waiting = Result.search([*company, ('state', '=', 'review')], limit=LIMIT)
            if not self.env['clickerp.recal.policy']._for(self.env.company).self_issue:
                waiting = waiting.filtered(lambda r: self.env.user not in r.technician_id | r.submitted_by_id)
            groups.append((waiting, 'Periksa angkanya, lalu terbitkan'))
        return [self._item('document', f'{r._name}-{r.id}', f'{r.product_id.sudo().name} {r.serial or ""}'.strip() + f' · {r.partner_id.sudo().name}', self._local_day(r.write_date) if r.state == 'review' else None, sub=r.review_note or sub, origin='Hasil kalibrasi', model=r._name, res_id=r.id)
                for records, sub in groups for r in records if (r._name, r.id) not in taken]
