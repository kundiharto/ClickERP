from odoo import fields, models
from odoo.exceptions import AccessError

from odoo.addons.clickerp_guide.navigation import guide_error

from .policy import MANAGER
from .term import Terms


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    warranty_terms_sent = fields.Json(readonly=True, copy=False)       # cuplikan ketentuan garansi saat dikirim ke pelanggan

    def action_confirm(self):
        """Perpanjangan berlaku untuk alat yang tertulis di barisnya, jadi jumlahnya harus sama."""
        for order in self:
            linked = self.env['clickerp.warranty.extension'].sudo().search([('order_line_id', 'in', order.order_line.ids)])
            for line, rows in linked.grouped('order_line_id').items():
                units = sum(rows.unit_id.mapped('qty'))
                if line.product_uom_qty and line.product_uom_id.compare(line.product_uom_qty, units) != 0:
                    raise guide_error(self.env, self.env._('Penawaran ini menyebut %(a)g alat, tetapi jumlah perpanjangannya %(b)g. Bila pelanggan hanya mau sebagian, batalkan penawaran ini, lalu pilih alatnya di Helpdesk ▸ Kartu Garansi dan tawarkan lagi.', a=units, b=line.product_uom_qty),
                                      'clickerp_warranty.action_warranty', self.env._('Buka Kartu Garansi'), operation='read')
        return super().action_confirm()

    # ------------------------------------------------------------------ ketentuan di surat
    def _quotation_data(self, proforma=False):
        data = super()._quotation_data(proforma=proforma)
        return {**data, 'warranty_terms': self.sudo()._warranty_terms_blocks(data['lines'])}

    def write(self, vals):
        """Ketentuan yang dibaca pelanggan disimpan saat penawarannya dikirim atau dikonfirmasi. Revisi mulai dari draf, jadi mengambil yang terbaru."""
        fresh = self.filtered(lambda o: o.state in ('draft', 'cancel')) if vals.get('state') in ('sent', 'sale') else self.browse()
        res = super().write(vals)
        for order in fresh.sudo():
            kept = order._warranty_terms_now()
            if kept != (order.warranty_terms_sent or None):
                super(SaleOrder, order).write({'warranty_terms_sent': kept})
        return res

    def _warranty_terms_now(self):
        self.ensure_one()
        policy = self.env['clickerp.warranty.policy']._for(self.company_id)
        if policy.quote_terms == 'none':
            return None
        return {'mode': policy.quote_terms, 'terms': {str(product.id): [list(part) for part in policy._terms_for(product)] for product in self.order_line.filtered('quote_warranty').product_id}}

    def _warranty_terms_blocks(self, lines):
        """Barang dengan ketentuan yang sama ditulis sekali. Kosong selama pengaturannya tidak dinyalakan, juga untuk penawaran yang dulu dikirim tanpa ketentuan."""
        self.ensure_one()
        policy, groups = self.env['clickerp.warranty.policy']._for(self.company_id), {}
        kept = self.warranty_terms_sent if self.state in ('sent', 'sale') else self._warranty_terms_now()
        if not kept:
            return []
        goods = lines.filtered(lambda l: l.product_id and not l.display_type and l.quote_warranty)
        for line in goods:      # barang yang ditambahkan setelah dikirim memakai ketentuan sekarang
            known = kept['terms'].get(str(line.product_id.id))
            terms = Terms(*map(tuple, known)) if known else policy._terms_for(line.product_id)
            groups.setdefault(terms, []).append(line.product_id.name)
        short, blocks = kept['mode'] == 'short', []
        for terms, names in groups.items():
            parts = [(False, terms.text), (self.env._('Ditanggung'), () if short else terms.covered), (self.env._('Tidak ditanggung'), terms.excluded)]
            parts = [part for part in parts if part[1]]
            if parts:
                blocks.append({'products': ', '.join(dict.fromkeys(names)) if len(groups) > 1 else False, 'parts': parts, 'short': short})
        return blocks


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def write(self, vals):
        if 'quote_warranty' in vals and not self.env.su and not (self.env.user.has_group(MANAGER) or self.env.user.has_group('sales_team.group_sale_manager')):
            if self.filtered(lambda l: l.state == 'sale' and l.qty_delivered and (l.quote_warranty or '') != (vals['quote_warranty'] or '')):
                raise AccessError(self.env._('Barangnya sudah dikirim, jadi masa garansinya hanya diubah Manajer Penjualan atau Manajer Layanan.'))
        return super().write(vals)
