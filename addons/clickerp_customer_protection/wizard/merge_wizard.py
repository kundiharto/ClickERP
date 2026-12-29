from odoo import models


class PartnerSafeMergeWizard(models.TransientModel):
    _inherit = 'partner.safe.merge.wizard'

    def _validate(self, survivor, loser):
        res = super()._validate(survivor, loser)
        (survivor | loser).sudo(False)._check_owner_merge(survivor)
        return res

    def _do_merge(self, survivor, loser):
        """Perlindungan kedua kontak berlaku untuk pemenangnya. Dua PJ yang berbeda dicatat, supaya tidak ada yang hilang diam-diam."""
        old, name = loser.user_id, loser.display_name
        if not survivor.user_id and old:
            survivor.with_context(ownership_reason=self.env._('Dari kontak yang digabung: %s', name)).user_id = old
        log = super()._do_merge(survivor, loser)
        if old and old != survivor.user_id:
            self.env['clickerp.ownership.history'].sudo().create({
                'res_model': 'res.partner', 'res_id': survivor.id, 'res_name': survivor.display_name, 'kind': 'merged', 'previous_owner_id': old.id, 'new_owner_id': survivor.user_id.id,
                'changed_by_user_id': self.env.uid, 'summary': self.env._('%(name)s: PJ-nya %(old)s, sekarang %(new)s', name=name, old=old.name, new=survivor.user_id.name or '-')})
        for company in self.env['res.company'].sudo().search([]):
            self.env['clickerp.customer.protection']._sync(survivor, company)
        return log


class CorePartnerMerge(models.TransientModel):
    _inherit = 'base.partner.merge.automatic.wizard'

    def _merge(self, partner_ids, dst_partner=None, extra_checks=True):
        if not self.env.su:
            partners = self.env['res.partner'].browse(partner_ids).exists()
            partners._check_owner_merge(dst_partner if dst_partner and dst_partner in partners else self._get_ordered_partner(partners.ids)[-1:])
        return super()._merge(partner_ids, dst_partner=dst_partner, extra_checks=extra_checks)
