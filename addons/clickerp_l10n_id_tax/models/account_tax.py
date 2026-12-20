from odoo import api, fields, models

PPN_GROUP_SUFFIXES = ('l10n_id_tax_group_non_luxury_goods', 'l10n_id_tax_group_luxury_goods')
COLLECTED_GROUP_SUFFIXES = ('l10n_id_tax_group_vat_collector',)


class AccountTax(models.Model):
    _inherit = 'account.tax'

    clickerp_ppn_kind = fields.Selection(
        [('ppn', 'PPN'), ('collected', 'PPN dipungut pemungut (WAPU)')], 'Peran dalam Rekap PPN',
        compute='_compute_clickerp_ppn_kind', store=True, readonly=False,
        help='PPN = diikutkan sebagai PPN keluaran/masukan pada Masa PPN. PPN dipungut pemungut = pajak pengimbang (WAPU) '
             'yang mengurangi PPN yang disetor sendiri. Bawaan diturunkan dari grup pajak l10n_id; ubah manual bila perlu.')

    @api.depends('tax_group_id', 'amount_type')
    def _compute_clickerp_ppn_kind(self):
        xmlids = self.mapped('tax_group_id')._get_external_ids() if self.tax_group_id else {}
        for tax in self:
            kind = False
            names = xmlids.get(tax.tax_group_id.id, []) if tax.tax_group_id else []
            if any(n.endswith(PPN_GROUP_SUFFIXES) for n in names) and tax.amount_type != 'group':
                kind = 'ppn'
            elif any(n.endswith(COLLECTED_GROUP_SUFFIXES) for n in names) and tax.amount_type != 'group':
                kind = 'collected'
            tax.clickerp_ppn_kind = kind or tax.clickerp_ppn_kind or False
