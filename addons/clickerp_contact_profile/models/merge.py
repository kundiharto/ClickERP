from odoo import api, models


class CorePartnerMerge(models.TransientModel):
    _inherit = 'base.partner.merge.automatic.wizard'

    @api.model
    def _update_foreign_keys(self, src_partners, dst_partner):
        """Dilewati kedua cara menggabungkan kontak: bawaan dan penggabungan aman."""
        self.env['clickerp.partner.relation']._move_partner(src_partners, dst_partner)
        self.env['clickerp.partner.social']._move_partner(src_partners, dst_partner)
        target = dst_partner.sudo().with_context(skip_dedupe_check=True)
        if target == target.commercial_partner_id:
            main = target.industry_id or src_partners.sudo().industry_id[:1]
            extra = (target.extra_industry_ids | src_partners.sudo().industry_id | src_partners.sudo().extra_industry_ids) - main
            if main != target.industry_id or extra != target.extra_industry_ids:
                target.write({'industry_id': main.id, 'extra_industry_ids': [(6, 0, extra.ids)]})
        super()._update_foreign_keys(src_partners, dst_partner)
        # Baris banyak-ke-banyak dipindah langsung di database, termasuk industri tambahan yang sudah menjadi industri utama
        dst_partner.invalidate_recordset(['extra_industry_ids', 'industry_all_ids', 'contact_role_ids'])
        if target.industry_id & target.extra_industry_ids:
            target.extra_industry_ids -= target.industry_id
        self.env.add_to_compute(dst_partner._fields['industry_all_ids'], dst_partner)


class PartnerMergeLog(models.Model):
    _inherit = 'partner.merge.log'

    @api.model
    def _relation_counts(self, partners):
        counts = super()._relation_counts(partners)
        if partners:
            counts['contact_relation'] = self.env['clickerp.partner.relation'].sudo().search_count(['|', ('partner_id', 'in', partners.ids), ('other_id', 'in', partners.ids)])
        return counts

    @api.model
    def _relation_labels(self):
        return {**super()._relation_labels(), 'contact_relation': 'Hubungan antarkontak'}
