"""Siapa yang menerima ringkasan seluruh perusahaan di Insights (docs/IZIN_DAN_PERAN.md, "Rekomendasi menurut peran").

Hak membaca dokumen saja tidak cukup: Staf Penjualan boleh membuka faktur pelanggan, tetapi total piutang perusahaan bukan urusannya.
Rekomendasi per dokumen tidak diatur di sini; penerimanya sudah ditentukan aturannya masing-masing."""
from odoo import api, models

FINANCE = ('account.group_account_invoice', 'account.group_account_readonly')
SALES_HEAD = ('sales_team.group_sale_manager',)
SALES_ALL = (*SALES_HEAD, 'clickerp_roles.group_sale_edit_all', 'clickerp_roles.group_business_view')
PURCHASE = ('purchase.group_purchase_user',)
SOURCING = ('clickerp_pi_core.group_pi_purchasing', 'clickerp_pi_core.group_pi_product_admin', 'clickerp_roles.group_business_view')

# Ringkasan yang tidak tercantum mengikuti hak baca saja.
WHOLE = {
    'invoices_overdue': FINANCE + SALES_HEAD, 'payment_risk': FINANCE + SALES_HEAD, 'bills_due_soon': FINANCE,
    'cashflow_risk': ('account.group_account_user', 'account.group_account_readonly'), 'purchase_approval': PURCHASE + FINANCE,
    'money_refund_attention': ('account.group_account_user', 'account.group_account_readonly'),
    'stale_quotations': SALES_ALL, 'stale_leads': SALES_ALL, 'recal_due': SALES_ALL, 'warranty_ending': SALES_ALL,
    'pi_quotation_expiring': SOURCING, 'pi_quotation_unapproved_supplier': SOURCING, 'pi_discovery_overdue': SOURCING,
}
# Di luar daftar di atas, grup ini tetap menerima ringkasan dokumennya sendiri.
OWN = {'stale_quotations': 'sales_team.group_sale_salesman', 'stale_leads': 'sales_team.group_sale_salesman', 'recal_due': 'sales_team.group_sale_salesman', 'warranty_ending': 'sales_team.group_sale_salesman'}


class InsightRule(models.Model):
    _inherit = 'clickerp.insight.rule'

    @api.model
    def _summary_scope(self, code):
        user, whole = self.env.user, WHOLE.get(code)
        if whole is None or any(user.has_group(g) for g in whole):
            return super()._summary_scope(code)
        return [('user_id', '=', user.id)] if code in OWN and user.has_group(OWN[code]) else None
