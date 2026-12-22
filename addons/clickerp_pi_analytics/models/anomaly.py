"""Dua pendeteksi tambahan pada mesin anomali `clickerp_ai_native` (ambang yang belajar, umpan balik, dan pembisuan ikut dipakai).
Harga beli pesanan dan diskon penjualan sudah dideteksi di sana, jadi tidak diulang di sini."""
import logging
from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models

from odoo.addons.clickerp_ai_native.services import stats

_logger = logging.getLogger(__name__)
PI_KINDS = [('pi_quote_price', 'Kutipan pemasok naik tak wajar'), ('pi_margin_drop', 'Margin penawaran janggal rendah')]


class AnomalyMute(models.Model):
    _inherit = 'clickerp.anomaly.mute'

    kind = fields.Selection(selection_add=PI_KINDS, ondelete={k: 'cascade' for k, _l in PI_KINDS})


class Anomaly(models.Model):
    _inherit = 'clickerp.anomaly'

    kind = fields.Selection(selection_add=PI_KINDS, ondelete={k: 'cascade' for k, _l in PI_KINDS})

    @api.model
    def run_scan(self):
        new = super().run_scan()
        env = self.sudo()
        for kind, _label in PI_KINDS:
            try:
                with self.env.cr.savepoint():
                    new += env._store(kind, getattr(env, '_detect_' + kind)())
            except Exception:  # pylint: disable=broad-except
                _logger.exception('Detektor anomali %s gagal', kind)
        return new

    @api.model
    def _detect_pi_quote_price(self):
        """Harga kutipan dibanding kutipan sebelumnya untuk produk, mata uang, dan tingkat jumlah yang sama (semua pemasok)."""
        limit, recent = self._threshold('pi_quote_price'), fields.Datetime.now() - timedelta(days=self._recent_days())
        lines = self.env['pi.supplier.quotation.line'].search([
            ('product_tmpl_id', '!=', False), ('unit_price', '>', 0), ('quotation_state', 'in', ('verified', 'valid', 'expiring', 'expired', 'superseded')),
            ('quotation_id.received_at', '>=', fields.Datetime.now() - timedelta(days=730))])
        groups = defaultdict(list)
        for line in lines.sorted(lambda l: (l.quotation_id.received_at, l.id)):
            groups[(line.product_tmpl_id, line.currency_id, line.min_qty, line.company_id)].append(line)
        out = []
        for (product, currency, _qty, company), rows in groups.items():
            for i, line in enumerate(rows):
                if line.quotation_id.received_at < recent:
                    continue
                history = [r.unit_price for r in rows[max(0, i - 20):i]]
                z = stats.robust_z(line.unit_price, history)
                usual = stats.median(history) if history else 0
                if z is None or z < limit or line.unit_price < usual * 1.1:
                    continue
                out.append({
                    'name': self.env._('Kutipan %(q)s: harga %(p)s %(c).0f%% di atas kebiasaan', q=line.quotation_id.name, p=product.name, c=(line.unit_price / usual - 1) * 100),
                    'key': f'pi_quote_price:{line.id}', 'res_model': 'pi.supplier.quotation', 'res_id': line.quotation_id.id, 'partner_id': line.partner_id.id,
                    'score': round(z, 2), 'expected': usual, 'actual': line.unit_price, 'company_id': company.id, 'group_key': f'product:{product.id}',
                    'explanation': self.env._('Harga %(a).2f %(cur)s dibanding median %(e).2f dari %(n)s kutipan sebelumnya.',
                                              a=line.unit_price, cur=currency.name, e=usual, n=len(history))})
        return out

    @api.model
    def _detect_pi_margin_drop(self):
        """Margin versi baru dibanding margin versi lain yang disetujui lebih dulu pada kategori produk yang sama."""
        limit, recent = self._threshold('pi_margin_drop'), fields.Datetime.now() - timedelta(days=self._recent_days())
        versions = self.env['pi.offer.version'].search([
            ('state', 'in', ('approved', 'active', 'superseded', 'expired')), ('approved_at', '>=', fields.Datetime.now() - timedelta(days=730)),
            ('purchase_cost', '>', 0), ('selling_price', '>', 0)])
        groups = defaultdict(list)
        for version in versions.sorted(lambda v: (v.approved_at, v.id)):
            groups[(version.product_tmpl_id.categ_id, version.company_id)].append(version)
        out = []
        for (category, company), rows in groups.items():
            for i, version in enumerate(rows):
                if version.approved_at < recent:
                    continue
                history = [r.margin_pct for r in rows[max(0, i - 30):i]]
                z = stats.robust_z(version.margin_pct, history)
                usual = stats.median(history) if history else 0
                if z is None or z > -limit or version.margin_pct > usual - 5:
                    continue
                out.append({
                    'name': self.env._('Margin %(p)s hanya %(m).1f%%, kebiasaan kategori %(u).1f%%', p=version.product_tmpl_id.name, m=version.margin_pct, u=usual),
                    'key': f'pi_margin_drop:{version.id}', 'res_model': 'pi.offer.version', 'res_id': version.id, 'score': round(-z, 2),
                    'expected': usual, 'actual': version.margin_pct, 'company_id': company.id, 'group_key': f'product:{version.product_tmpl_id.id}',
                    'explanation': self.env._('Margin %(a).1f%% dibanding median %(e).1f%% dari %(n)s versi lain pada kategori %(c)s.',
                                              a=version.margin_pct, e=usual, n=len(history), c=category.display_name)})
        return out
