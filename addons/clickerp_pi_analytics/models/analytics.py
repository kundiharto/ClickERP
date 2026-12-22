"""Layanan dasbor Product Intelligence. BACA-SAJA dan memakai hak akses pengguna.

Tiap metrik di katalog dihitung oleh metode `_m_<kode>` yang mengembalikan `None` (belum ada data) atau
{'value', 'previous'?, 'action'?, 'note'?}. Metrik dengan `unavailable_reason` tidak pernah dihitung dan tidak pernah bernilai nol."""
from collections import namedtuple
from datetime import date, datetime, timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_pi_core.models.util import pi_timezone, utc_to_local

from .metric import AREAS

G = 'clickerp_pi_core.group_pi_'
BASE, COST = G + 'user', G + 'cost'
# Bidang yang datanya memang tidak terlihat oleh sebagian peran: lebih baik ditolak jelas daripada menampilkan nol yang menyesatkan.
AREA_GROUPS = {'demand': (G + 'sales', G + 'purchasing', G + 'product_admin'), 'sourcing': (COST,)}
PERIODS = (30, 90, 180, 365)
Ctx = namedtuple('Ctx', 'now days start prev_start')


def median(values):
    values = sorted(values)
    n = len(values)
    if not n:
        return None
    return values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) / 2.0


def pct(part, whole):
    return part * 100.0 / whole if whole else None


class Analytics(models.AbstractModel):
    _name = 'pi.analytics'
    _description = 'Dasbor Analitik Product Intelligence (baca-saja)'

    # ------------------------------------------------------------------ akses
    def _has(self, group):
        return self.env.su or self.env.user.has_group(group)

    def _can_area(self, area):
        return self._has(BASE) and (area not in AREA_GROUPS or any(self._has(g) for g in AREA_GROUPS[area]))

    def _check_area(self, area):
        if area not in dict(AREAS):
            raise UserError(self.env._('Bidang analitik tidak dikenal.'))
        if not self._can_area(area):
            raise AccessError(self.env._('Peran Anda tidak mencakup data bidang ini, sehingga angkanya akan menyesatkan. '
                                         'Minta Administrator bila Anda memerlukannya.'))

    # ------------------------------------------------------------------ pintu masuk
    @api.model
    def get_dashboard(self, area, days=90):
        self._check_area(area)
        ctx = self._ctx(days)
        local = utc_to_local(ctx.now, pi_timezone(self.env))
        return {
            'area': area, 'label': dict(AREAS)[area], 'days': ctx.days, 'periods': list(PERIODS),
            'areas': [{'id': a, 'label': label} for a, label in AREAS if self._can_area(a)],
            'computed_at': local.strftime('%d/%m/%Y %H:%M ') + local.tzname(),
            'metrics': self.get_metrics(area, days),
            'recommendations': getattr(self, '_rec_' + area)(ctx),
            'charts': getattr(self, '_charts_' + area)(ctx),
            'tables': getattr(self, '_tables_' + area)(ctx),
        }

    @api.model
    def get_metrics(self, area, days=90):
        self._check_area(area)
        ctx = self._ctx(days)
        return [self._metric(m, ctx) for m in self.env['pi.metric'].search([('area', '=', area)])]

    def _ctx(self, days):
        try:
            days = int(days)
        except (TypeError, ValueError):
            days = 90
        days = min(max(days, 7), 730)
        # detik bulat ke atas: domain yang dikirim ke layar tidak membawa mikrodetik, jadi hitungan dan daftarnya sama
        now = self.env.cr.now().replace(microsecond=0) + timedelta(seconds=1)
        return Ctx(now, days, now - timedelta(days=days), now - timedelta(days=2 * days))

    def _metric(self, metric, ctx):
        out = {'code': metric.code, 'name': metric.name, 'definition': metric.definition, 'formula': metric.formula, 'source': metric.source,
               'owner': metric.owner_id.name or metric.owner_role, 'unit': metric.unit, 'good': metric.good,
               'value': None, 'display': '', 'previous': None, 'previous_display': '', 'trend': '', 'note': '', 'action': False}
        if metric.unavailable_reason:
            return dict(out, status='unavailable', display=self.env._('Tidak tersedia'), note=metric.unavailable_reason)
        if metric.cost_only and not self._has(COST):
            return dict(out, status='restricted', display=self.env._('Terbatas'), note=self.env._('Hanya untuk peran yang berhak melihat harga beli dan margin.'))
        try:
            data = getattr(self, '_m_' + metric.code)(ctx)
        except AccessError:
            return dict(out, status='restricted', display=self.env._('Terbatas'), note=self.env._('Peran Anda tidak berhak membaca sumber data metrik ini.'))
        if data is None or data.get('value') is None:
            return dict(out, status='no_data', display=self.env._('Belum ada data'), note=(data or {}).get('note') or '')
        value, previous = data['value'], data.get('previous')
        out.update(status='ok', value=value, display=self._format(value, metric.unit), note=data.get('note') or '', action=data.get('action') or False)
        if previous is not None:
            out.update(previous=previous, previous_display=self._format(previous, metric.unit))
            if value != previous and metric.good != 'neutral':
                out['trend'] = 'good' if (value > previous) == (metric.good == 'up') else 'bad'
        return out

    # ------------------------------------------------------------------ pembantu
    def _format(self, value, unit):
        if unit == 'count':
            return formatLang(self.env, value, digits=0)
        text = formatLang(self.env, value, digits=1)
        return {'percent': text + '%', 'days': self.env._('%s hari', text)}.get(unit, text)

    def _signed(self, value):
        return ('+' if value > 0.05 else '') + formatLang(self.env, value, digits=1)

    def _amount(self, value, currency=None):
        return formatLang(self.env, value, currency_obj=currency or self.env.company.currency_id)

    def _date(self, value):
        """Tanggal lokal dari datetime UTC; `Date` dibiarkan."""
        if not value:
            return ''
        if hasattr(value, 'hour'):
            value = utc_to_local(value, pi_timezone(self.env)).date()
        return value.strftime('%d/%m/%Y')

    def _open(self, name, model, domain):
        domain = [(t[0], t[1], fields.Datetime.to_string(t[2]) if isinstance(t[2], datetime) else fields.Date.to_string(t[2]) if isinstance(t[2], date) else t[2])
                  if isinstance(t, (tuple, list)) else t for t in domain]
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'domain': domain,
                'views': [[False, 'list'], [False, 'form']], 'target': 'current'}

    def _open_ids(self, name, records):
        return self._open(name, records._name, [('id', 'in', records.ids)])

    def _count_pair(self, name, model, domain, ctx, field='create_date'):
        """Jumlah pada periode ini dan periode sebelumnya dengan panjang sama."""
        Model = self.env[model]
        current = domain + [(field, '>=', ctx.start), (field, '<=', ctx.now)]
        return {'value': Model.search_count(current), 'action': self._open(name, model, current),
                'previous': Model.search_count(domain + [(field, '>=', ctx.prev_start), (field, '<', ctx.start)])}

    def _count_now(self, name, model, domain):
        return {'value': self.env[model].search_count(domain), 'action': self._open(name, model, domain)}

    def _grid(self, title, columns, rows, empty, hint=''):
        return {'title': title, 'columns': columns, 'rows': rows, 'empty': empty, 'hint': hint}

    def _monthly(self, title, source, model, domain, field='create_date', months=12):
        """Grafik jumlah per bulan; bulan tanpa data tampil nol karena memang tidak ada kejadian."""
        first = fields.Date.context_today(self).replace(day=1) - relativedelta(months=months - 1)
        rows = self.env[model]._read_group(domain + [(field, '>=', fields.Datetime.to_datetime(first))], [field + ':month'], ['__count'])
        data = {fields.Date.to_date(k).replace(day=1): v for k, v in rows if k}
        points = []
        for i in range(months):
            month = first + relativedelta(months=i)
            points.append({'label': month.strftime('%m/%y'), 'value': data.get(month, 0), 'display': '%s' % data.get(month, 0)})
        return {'title': title, 'source': source, 'points': points, 'empty': not any(p['value'] for p in points)}

    def _rec(self, level, text, reason, source, action=False):
        """Saran wajib menyebut alasan dan sumber datanya."""
        return {'level': level, 'text': text, 'reason': reason, 'source': source, 'action': action}

    @api.model
    def _min_requests(self):
        return max(self.env['ir.config_parameter'].sudo().get_int('clickerp_pi_analytics.min_requests', 3), 1)
