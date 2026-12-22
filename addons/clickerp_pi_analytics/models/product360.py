"""Product 360°: riwayat harga kutipan (tab Pemasok & Biaya) dan permintaan produk (tab Komersial). Hanya membaca."""
from odoo import models

from odoo.addons.clickerp_pi_dossier.models.product360 import cell


class Product360(models.AbstractModel):
    _inherit = 'pi.product.360'

    def _tab_sourcing(self, template):
        sections = super()._tab_sourcing(template)
        _, service = self.env._, self.env['pi.analytics']
        rows = [[service._date(line.quotation_id.received_at), line.partner_id.display_name, service._amount(before.unit_price, before.currency_id),
                 cell(service._amount(line.unit_price, line.currency_id), None, 'pi.supplier.quotation', line.quotation_id.id),
                 cell(service._signed(change) + '%', 'danger' if change > 0.005 else 'success' if change < -0.005 else 'secondary')]
                for line, before, change in service._price_changes(service._ctx(730)) if line.product_tmpl_id == template]
        sections.append(self._tbl(_('Tren harga pemasok (24 bulan)'), [_('Diterima'), _('Pemasok'), _('Sebelumnya'), _('Menjadi'), _('Perubahan')], rows,
                                  _('Belum ada dua kutipan dari pemasok yang sama untuk dibandingkan.')))
        return sections

    def _tab_commercial(self, template):
        sections = super()._tab_commercial(template)
        _, service = self.env._, self.env['pi.analytics']
        if not service._can_area('demand'):
            return sections
        data = self.env['pi.demand.forecast'].product(template)
        if not data:
            sections.append({'title': _('Permintaan produk'), 'type': 'note', 'level': 'info', 'text': _('Belum ada riwayat permintaan pelanggan (di luar bulan berjalan).')})
            return sections
        labels = {'high': _('Tinggi'), 'medium': _('Sedang'), 'low': _('Rendah')}
        sections.append(self._kv(_('Permintaan produk'), [
            (_('Riwayat'), _('%(t)s %(u)s dalam %(m)s bulan', t=service._format(data['total'], 'number'), u=data['unit'], m=data['months'])),
            (_('Rata-rata per bulan'), service._format(data['average'], 'number')),
            (_('Prakiraan 3 bulan'), service._format(sum(f['value'] for f in data['forecast']), 'number') if data['forecast'] else _('Data belum cukup')),
            (_('Keyakinan'), labels.get(data['confidence'])), (_('Sumber'), _('Inquiry pelanggan, tren bulan-bulan lengkap'))]))
        return sections
