"""Prakiraan permintaan produk dari inquiry pelanggan (tren bulanan). Baca-saja, memakai hak akses pengguna.

Kejujuran lebih penting daripada angka: riwayat < 3 bulan lengkap tidak diprakirakan, dan keyakinan selalu disertakan."""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

from odoo.addons.clickerp_ai_native.services import stats

HISTORY = 24
MIN_MONTHS = 3


def confidence(values, error):
    """Keyakinan dari panjang riwayat dan galat dalam-sampel. Galat itu melewatkan bulan bernilai nol, jadi permintaan
    yang sering kosong (lebih dari sepertiga bulan) selalu berkeyakinan rendah."""
    months = len(values)
    if months < MIN_MONTHS:
        return False
    if error is None or months < 6 or error > 0.5 or values.count(0.0) * 3 > months:
        return 'low'
    return 'high' if months >= 12 and error <= 0.2 else 'medium'


class DemandForecast(models.AbstractModel):
    _name = 'pi.demand.forecast'
    _description = 'Prakiraan Permintaan Produk'

    def _history(self, products=None):
        """{produk: {bulan: jumlah}} dalam satuan produk; bulan berjalan tidak dihitung karena belum lengkap."""
        this_month = fields.Date.context_today(self).replace(day=1)
        domain = [('origin', '=', 'customer'), ('product_tmpl_id', '!=', False), ('inquiry_id.state', '!=', 'cancelled'),
                  ('create_date', '>=', fields.Datetime.to_datetime(this_month - relativedelta(months=HISTORY)))]
        if products is not None:
            domain.append(('product_tmpl_id', 'in', products.ids))
        out = {}
        for line in self.env['pi.inquiry.line'].search(domain):
            month = fields.Datetime.context_timestamp(self, line.create_date).date().replace(day=1)
            if month >= this_month:
                continue
            product, qty = line.product_tmpl_id, line.qty
            if line.uom_id and line.uom_id != product.uom_id:
                if not line.uom_id._has_common_reference(product.uom_id):
                    continue        # satuan tak sepadan tidak boleh dijumlahkan
                qty = line.uom_id._compute_quantity(qty, product.uom_id)
            bucket = out.setdefault(product, {})
            bucket[month] = bucket.get(month, 0.0) + qty
        return out

    def _series(self, data):
        """Deret dari bulan pertama ada permintaan sampai bulan lengkap terakhir; bulan kosong = nol."""
        last = fields.Date.context_today(self).replace(day=1) - relativedelta(months=1)
        month, labels = min(data), []
        while month <= last:
            labels.append(month)
            month += relativedelta(months=1)
        return labels, [data.get(m, 0.0) for m in labels]

    def _predict(self, product, data, periods):
        labels, values = self._series(data)
        out = {'product_id': product.id, 'name': product.display_name, 'unit': product.uom_id.name, 'months': len(values),
               'average': sum(values) / len(values), 'total': sum(values), 'forecast': [], 'confidence': False, 'method': 'data_belum_cukup', 'error': None,
               'history': [{'month': str(m), 'value': v} for m, v in zip(labels, values)]}
        if len(values) < MIN_MONTHS:
            return out
        numbers, meta = stats.forecast(values, periods, season=12)
        out.update(method=meta['method'], error=meta['error'], confidence=confidence(values, meta['error']),
                   forecast=[{'month': str(labels[-1] + relativedelta(months=i + 1)), 'value': round(v, 2)} for i, v in enumerate(numbers)])
        return out

    @api.model
    def product(self, product, periods=3):
        data = self._history(product).get(product)
        return self._predict(product, data, max(1, min(int(periods), 6))) if data else None

    @api.model
    def top(self, limit=10, periods=3):
        """Produk dengan permintaan terbanyak pada riwayat."""
        history = sorted(self._history().items(), key=lambda kv: (-sum(kv[1].values()), kv[0].id))
        return [self._predict(product, data, periods) for product, data in history[:limit]]
