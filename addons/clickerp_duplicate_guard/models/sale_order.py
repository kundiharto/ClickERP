from odoo import models
from odoo.tools import format_date
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_smartfill.lib.identifiers import compact

from .duplicate_mixin import Match


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['clickerp.duplicate.mixin', 'sale.order']

    _duplicate_depends = ('client_order_ref', 'partner_id', 'company_id', 'state', 'origin', 'duplicated_order_ids', 'order_line.product_id',
                          'order_line.product_uom_id', 'order_line.product_uom_qty')

    def _duplicate_goods(self):
        return sorted((line.product_id._origin.id, line.product_uom_id._origin.id, line.product_uom_qty)
                      for line in self.order_line if line.product_id and not line.display_type)

    def _duplicate_matches(self):
        """Satu PO boleh dipecah ke beberapa penawaran, jadi menyimpan tidak pernah ditahan. Yang ditahan hanya konfirmasi atas PO, barang,
        dan jumlah yang sama dengan pesanan yang sudah dikonfirmasi: barangnya akan terkirim dua kali."""
        if self.state not in ('draft', 'sent'):
            return []
        matches, ref, partner = [], self.client_order_ref, self.partner_id.commercial_partner_id
        if partner and any(c.isdigit() for c in ref or ''):      # "via WhatsApp" bukan nomor PO
            goods = self._duplicate_goods()
            for order in self._duplicate_same_number('client_order_ref', ref, [
                    ('id', '!=', self._origin.id), ('company_id', '=', self.company_id.id), ('state', '!=', 'cancel'),
                    ('partner_id.commercial_partner_id', '=', partner._origin.id)]):
                exact = self._duplicate_same_text(ref, order.client_order_ref)
                certain = bool(goods and order.state == 'sale' and goods == order._duplicate_goods())
                reason = self.env._('nomor PO sama') if exact else self.env._('nomor PO mirip')
                if certain:
                    reason = self.env._('PO, barang, dan jumlah sama') if exact else self.env._('nomor PO hanya beda tanda baca, barang dan jumlahnya sama')
                matches.append(Match(order, reason, certain))
        return matches + [Match(order, self.env._('dokumen asal penawaran ini'), False) for order in self.duplicated_order_ids._origin
                          if self.origin and order.name == self.origin]

    def _duplicate_detail(self):
        state = dict(self._fields['state']._description_selection(self.env))[self.state]
        return ' · '.join(filter(None, (self.client_order_ref, format_date(self.env, self.date_order),
                                        formatLang(self.env, self.amount_total, currency_obj=self.currency_id), state)))

    def _duplicate_keys(self):
        ref = compact(self.client_order_ref) or (self.client_order_ref or '').strip().lower()     # sama dengan yang dianggap satu nomor
        return [f'{self.company_id.id}|{self.partner_id.commercial_partner_id.id}|{ref}'] if ref else []

    def _duplicate_hold_hint(self):
        return self.env._('Tidak bisa dikonfirmasi. Buka pesanan yang sudah ada, atau bila memang kiriman lain, bedakan nomor PO-nya, mis. "PO-15 kiriman 2".')

    def action_confirm(self):
        if not self.env.su:   # pelanggan yang menyetujui lewat portal tidak ditahan
            self._duplicate_hold()
        return super().action_confirm()
