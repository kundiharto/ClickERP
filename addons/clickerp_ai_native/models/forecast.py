"""Prakiraan lokal (tanpa AI/internet): deret waktu, arus kas, profil pembayaran pelanggan, dan jangkauan stok.
Semua dihitung dengan env PEMANGGIL (hak akses dan aturan perusahaan berlaku). Juga didaftarkan sebagai alat asisten AI."""
import math
from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError

from odoo.addons.clickerp_ai.models.ai_tools import (
    ToolError, _clean_domain, _dump, _get_model, _guard_domain, _visible_fields, register_tool)

from ..services import stats

PERIOD_DAYS = {'week': 7, 'month': 30}
CASH_GROUPS = ('account.group_account_user', 'account.group_account_readonly')
SEASON = {'week': 52, 'month': 12}


class ClickerpForecast(models.AbstractModel):
    _name = 'clickerp.forecast'
    _description = 'Layanan prakiraan'

    # ------------------------------------------------------------------ deret waktu generik
    @api.model
    def series(self, model, date_field, measure=None, domain=None, granularity='month', periods=3, history=24):
        """Prakiraan jumlah/ hitungan per periode. measure=None → hitung rekaman."""
        if granularity not in ('week', 'month'):
            raise ToolError('granularity harus week atau month.')
        periods = max(1, min(int(periods), 12))
        history = max(6, min(int(history), 60))
        Model = _get_model(self.env, model)
        visible = _visible_fields(Model)
        if date_field not in visible or visible[date_field]['type'] not in ('date', 'datetime') or not Model._fields[date_field].store:
            raise ToolError(f'date_field tidak valid: {date_field!r}.')
        if measure and (measure not in visible or visible[measure]['type'] not in ('integer', 'float', 'monetary')):
            raise ToolError(f'measure harus kolom numerik: {measure!r}.')
        step = PERIOD_DAYS[granularity]
        today = fields.Date.context_today(self)
        start = today - timedelta(days=step * history)
        dom = _clean_domain(domain, Model) + _guard_domain(self.env, Model._name) + [(date_field, '>=', start), (date_field, '<', self._period_start(today, granularity))]
        group = f'{date_field}:{granularity}'
        rows = Model._read_group(dom, [group], [f'{measure}:sum' if measure else '__count'])
        data = {fields.Date.to_date(k): v for k, v in rows if k}
        if not data:
            return {'history': [], 'forecast': [], 'method': 'tidak_ada_data', 'n': 0}
        labels, values = self._fill(sorted(data), data, granularity)
        fc, meta = stats.forecast(values, periods, season=SEASON.get(granularity) if len(values) >= 2 * SEASON.get(granularity, 99) else None)
        nxt = self._next_labels(labels[-1], granularity, periods)
        meta.update({'granularity': granularity, 'measure': measure or 'jumlah_rekaman'})
        return {'history': [{'periode': str(d), 'nilai': round(v, 2)} for d, v in zip(labels, values)],
                'forecast': [{'periode': str(d), 'nilai': round(v, 2)} for d, v in zip(nxt, fc)], **meta}

    @api.model
    def _period_start(self, day, granularity):
        return day.replace(day=1) if granularity == 'month' else day - timedelta(days=day.weekday())

    @api.model
    def _fill(self, keys, data, granularity):
        labels, values = [], []
        cur = keys[0]
        while cur <= keys[-1]:
            labels.append(cur)
            values.append(float(data.get(cur, 0.0)))
            cur = self._next_labels(cur, granularity, 1)[0]
        return labels, values

    @api.model
    def _next_labels(self, last, granularity, n):
        from dateutil.relativedelta import relativedelta
        out, cur = [], last
        for _ in range(n):
            cur = cur + (relativedelta(months=1) if granularity == 'month' else timedelta(days=7))
            out.append(cur)
        return out

    # ------------------------------------------------------------------ profil pembayaran pelanggan
    @api.model
    def payment_profiles(self, partner_ids=None, months=12):
        """Rata-rata/median keterlambatan bayar (hari) per pelanggan dari faktur lunas — 'belajar' kebiasaan bayar."""
        today = fields.Date.context_today(self)
        dom = [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('paid', 'in_payment')),
               ('invoice_date_due', '!=', False), ('invoice_date', '>=', today - timedelta(days=30 * months))]
        if partner_ids:
            dom.append(('partner_id', 'in', list(partner_ids)))
        delays = defaultdict(list)
        for inv in self.env['account.move'].search(dom, limit=3000, order='invoice_date desc'):
            recv = inv.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable')
            dates = recv.matched_credit_ids.mapped('max_date')
            if dates:
                delays[inv.commercial_partner_id.id].append((max(dates) - inv.invoice_date_due).days)
        all_values = [d for v in delays.values() for d in v]
        default = stats.median(all_values) if all_values else 0
        profiles = {}
        for pid, vals in delays.items():
            vals_sorted = sorted(vals)
            profiles[pid] = {'n': len(vals), 'median': stats.median(vals), 'recent': round(stats.ewma(vals[::-1]), 1),
                             'p80': vals_sorted[min(len(vals_sorted) - 1, int(len(vals_sorted) * 0.8))]}
        return profiles, default

    # ------------------------------------------------------------------ arus kas
    @api.model
    def _sees_cash(self):
        """Saldo kas seluruh perusahaan. Tanpa hak jurnal, angkanya bukan hanya tertutup tetapi juga salah: hanya sebagian mutasinya terbaca."""
        return self.env.su or any(self.env.user.has_group(g) for g in CASH_GROUPS)

    @api.model
    def cashflow(self, weeks=8):
        if not self._sees_cash():
            raise AccessError(self.env._('Prakiraan arus kas hanya untuk bagian Keuangan dan pimpinan.'))
        weeks = max(1, min(int(weeks), 26))
        env = self.env
        today = fields.Date.context_today(self)
        company = env.company
        journals = env['account.journal'].search([('type', 'in', ('bank', 'cash')), ('company_id', '=', company.id)])
        accounts = journals.default_account_id
        balance = 0.0
        if accounts:
            balance = sum(env['account.move.line'].search([('account_id', 'in', accounts.ids), ('parent_state', '=', 'posted'),
                                                           ('company_id', '=', company.id)]).mapped('balance'))
        open_moves = env['account.move'].search([
            ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial')), ('company_id', '=', company.id),
            ('move_type', 'in', ('out_invoice', 'in_invoice', 'out_refund', 'in_refund'))])
        profiles, default_delay = self.payment_profiles([m.commercial_partner_id.id for m in open_moves if m.move_type.startswith('out_')])
        buckets = [{'minggu': i, 'mulai': str(today + timedelta(days=7 * i)), 'masuk': 0.0, 'keluar': 0.0} for i in range(weeks)]
        modeled = known = 0.0
        late_beyond = 0.0
        for m in open_moves:
            amount = m.amount_residual_signed
            due = m.invoice_date_due or m.invoice_date or today
            if m.move_type in ('out_invoice', 'out_refund'):
                prof = profiles.get(m.commercial_partner_id.id)
                delay = prof['recent'] if prof and prof['n'] >= 3 else default_delay
                if amount > 0:
                    modeled += amount
                    known += amount if prof and prof['n'] >= 3 else 0.0
                expected = max(due + timedelta(days=max(int(round(delay)), 0)), today)
            else:
                expected = max(due, today)
            idx = (expected - today).days // 7
            if idx >= weeks:
                if amount > 0:
                    late_beyond += amount
                continue
            if amount >= 0:
                buckets[idx]['masuk'] += amount
            else:
                buckets[idx]['keluar'] += -amount
        running, lowest, first_negative = balance, balance, None
        for b in buckets:
            running += b['masuk'] - b['keluar']
            b['saldo'] = round(running, 2)
            b['masuk'], b['keluar'] = round(b['masuk'], 2), round(b['keluar'], 2)
            lowest = min(lowest, running)
            if running < 0 and first_negative is None:
                first_negative = b['minggu']
        return {'saldo_awal': round(balance, 2), 'mingguan': buckets, 'saldo_terendah': round(lowest, 2),
                'minggu_pertama_negatif': first_negative, 'penerimaan_di_luar_horizon': round(late_beyond, 2),
                'keyakinan_penerimaan': round(known / modeled, 2) if modeled else None,
                'catatan': 'Penerimaan memakai kebiasaan bayar tiap pelanggan (≥3 faktur lunas); selebihnya median semua pelanggan. '
                           'Pengeluaran dianggap dibayar tepat jatuh tempo.'}

    # ------------------------------------------------------------------ jangkauan stok
    @api.model
    def stock_cover(self, limit=20, lead_days=None):
        icp = self.env['ir.config_parameter'].sudo()
        lead = int(lead_days or icp.get_str('clickerp_ai_native.lead_days') or 14)
        today = fields.Date.context_today(self)
        since = today - timedelta(days=84)
        rows = self.env['stock.move']._read_group(
            [('state', '=', 'done'), ('date', '>=', since), ('location_id.usage', '=', 'internal'),
             ('location_dest_id.usage', 'in', ('customer', 'production')), ('product_id.is_storable', '=', True)],
            ['product_id', 'date:week'], ['quantity:sum'])
        per_product = defaultdict(dict)
        for product, week, qty in rows:
            per_product[product.id][fields.Date.to_date(week)] = qty
        out = []
        # Satu kumpulan, bukan satu per satu: stok semua produk dihitung database dalam beberapa kueri saja.
        for product in self.env['product.product'].browse(per_product):
            data = per_product[product.id]
            weeks = sorted(data)
            labels, values = self._fill(weeks, data, 'week')
            values = values[-12:]
            slope, _ = stats.linear_fit(values)
            rate_week = max(stats.ewma(values) + max(slope, 0) * 2, 0.0)
            rate = rate_week / 7.0
            available = product.virtual_available
            cover = stats.days_of_cover(available, rate)
            if math.isinf(cover):
                continue
            target = rate * (lead + 30)
            out.append({'product_id': product.id, 'produk': '', 'stok_tersedia': round(available, 2),
                        'laju_harian': round(rate, 3), 'hari_cukup': round(cover, 1), 'lead_hari': lead,
                        'berisiko': cover < lead, 'saran_pesan': round(max(target - available, 0), 2)})
        out.sort(key=lambda r: r['hari_cukup'])
        out = out[:max(1, min(int(limit), 100))]
        names = {p.id: p.display_name for p in self.env['product.product'].browse(r['product_id'] for r in out)}
        for row in out:
            row['produk'] = names[row['product_id']]
        return out


# ---------------------------------------------------------------------- alat asisten AI
def _svc(env):
    return env['clickerp.forecast']


def tool_forecast_series(env, args, ctx):
    res = _svc(env).series(args.get('model'), args.get('date_field'), args.get('measure'), args.get('domain'),
                           args.get('granularity') or 'month', args.get('periods') or 3, args.get('history') or 24)
    return _dump(res)


def tool_forecast_cashflow(env, args, ctx):
    if not _svc(env)._sees_cash():
        raise ToolError('Prakiraan arus kas hanya untuk bagian Keuangan dan pimpinan.')
    return _dump(_svc(env).cashflow(args.get('weeks') or 8))


def tool_stock_cover(env, args, ctx):
    if not env['stock.move'].has_access('read'):
        raise ToolError('Anda tidak punya izin membaca pergerakan stok.')
    return _dump(_svc(env).stock_cover(args.get('limit') or 20, args.get('lead_days')))


def tool_payment_profile(env, args, ctx):
    if not env['account.move'].has_access('read'):
        raise ToolError('Anda tidak punya izin membaca faktur.')
    ids = [int(i) for i in (args.get('partner_ids') or [])][:50]
    profiles, default = _svc(env).payment_profiles(ids or None)
    names = {p.id: p.display_name for p in env['res.partner'].browse(list(profiles)[:50])}
    rows = [{'pelanggan': names.get(pid, pid), **v} for pid, v in sorted(profiles.items(), key=lambda kv: -kv[1]['median'])[:30]]
    return _dump({'median_semua_pelanggan_hari': default, 'pelanggan': rows,
                  'arti': 'median/recent/p80 = hari terlambat dari jatuh tempo (negatif = lebih awal)'})


def tool_list_anomalies(env, args, ctx):
    if not env.user.has_group('clickerp_ai_native.group_analyst'):
        raise ToolError('Hanya analis yang dapat melihat anomali.')
    dom = [('state', '=', args.get('state') or 'open')]
    if args.get('kind'):
        dom.append(('kind', '=', args['kind']))
    rows = env['clickerp.anomaly'].search_read(dom, ['name', 'kind', 'score', 'expected', 'actual', 'explanation', 'res_model', 'res_id'],
                                               limit=min(int(args.get('limit') or 20), 50))
    return _dump({'anomali': rows})


_O = 'object'
register_tool('forecast_series', tool_forecast_series,
              'Prakiraan deret waktu (tren + musiman bila data ≥2 tahun) untuk jumlah/hitungan per minggu/bulan. '
              'Mis. penjualan: model sale.order, date_field date_order, measure amount_total, granularity month, periods 3.',
              {'type': _O, 'properties': {'model': {'type': 'string'}, 'date_field': {'type': 'string'}, 'measure': {'type': 'string'},
                                          'domain': {'type': 'array'}, 'granularity': {'type': 'string'}, 'periods': {'type': 'integer'},
                                          'history': {'type': 'integer'}}, 'required': ['model', 'date_field']})
register_tool('forecast_cashflow', tool_forecast_cashflow,
              'Prakiraan arus kas mingguan dari saldo kas/bank, faktur terbuka (dengan kebiasaan bayar pelanggan), dan tagihan vendor.',
              {'type': _O, 'properties': {'weeks': {'type': 'integer'}}})
register_tool('stock_cover', tool_stock_cover,
              'Jangkauan stok (hari cukup) per produk dari laju keluar 12 minggu terakhir, penanda risiko kehabisan, dan saran jumlah pesan.',
              {'type': _O, 'properties': {'limit': {'type': 'integer'}, 'lead_days': {'type': 'integer'}}})
register_tool('payment_profile', tool_payment_profile,
              'Kebiasaan bayar pelanggan (keterlambatan median/terkini/p80 dalam hari) dari faktur lunas 12 bulan.',
              {'type': _O, 'properties': {'partner_ids': {'type': 'array', 'items': {'type': 'integer'}}}})
register_tool('list_anomalies', tool_list_anomalies,
              'Daftar anomali yang terdeteksi (nilai tagihan, harga beli, diskon, lonjakan beban, tagihan ganda). Hanya analis.',
              {'type': _O, 'properties': {'state': {'type': 'string'}, 'kind': {'type': 'string'}, 'limit': {'type': 'integer'}}})
