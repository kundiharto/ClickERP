import base64
import io
from datetime import timedelta

import xlsxwriter
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from .engine import month_end
from .handlers import make_report

PRESETS = [('today', 'Hari ini'), ('this_month', 'Bulan ini'), ('previous_month', 'Bulan lalu'), ('this_quarter', 'Kuartal ini'),
           ('previous_quarter', 'Kuartal lalu'), ('this_year', 'Tahun fiskal ini'), ('previous_year', 'Tahun fiskal lalu')]
OPENING_TO_PRESET = {'this_return_period': 'this_month', 'previous_return_period': 'previous_month'}
MAX_COMPARISON = 3


def _quarter(d, shift=0):
    q = (d.month - 1) // 3 + shift
    year = d.year + q // 4
    q %= 4
    start = d.replace(year=year, month=3 * q + 1, day=1)
    return start, month_end(start + relativedelta(months=2))


def preset_range(key, today, company):
    if key == 'today':
        return today, today
    if key == 'this_month':
        return today.replace(day=1), month_end(today)
    if key == 'previous_month':
        prev = today.replace(day=1) - timedelta(days=1)
        return prev.replace(day=1), prev
    if key == 'this_quarter':
        return _quarter(today)
    if key == 'previous_quarter':
        return _quarter(today, -1)
    fy = company.compute_fiscalyear_dates(today)
    if key == 'previous_year':
        fy = company.compute_fiscalyear_dates(fy['date_from'] - timedelta(days=1))
    return fy['date_from'], fy['date_to']


def _shift_years(d, years):
    shifted = d - relativedelta(years=years)
    return month_end(shifted) if d == month_end(d) else shifted


def _label(df, dt):
    return dt.strftime('%d/%m/%Y') if not df else f"{df.strftime('%d/%m/%Y')} – {dt.strftime('%d/%m/%Y')}"


class AccountReport(models.Model):
    _inherit = 'account.report'

    clickerp_key = fields.Char('Kunci ClickERP', index=True, copy=False,
                               help='Pengenal stabil untuk menu dan alat AI, mis. neraca, laba_rugi.')
    clickerp_handler = fields.Selection([
        ('general_ledger', 'Buku Besar'), ('trial_balance', 'Neraca Saldo'), ('partner_ledger', 'Buku Besar Mitra'),
        ('aged_receivable', 'Umur Piutang'), ('aged_payable', 'Umur Hutang')], string='Penangan khusus ClickERP')

    @api.model
    def _clickerp_masked_lines(self):
        """Domain item jurnal yang rinciannya tidak boleh dilihat pembaca ini, tetapi angkanya tetap dihitung di laporan. None = semua boleh dilihat."""
        return None

    # ------------------------------------------------------------------ opsi
    def _clickerp_options(self, user_options=None):
        self.ensure_one()
        uo = dict(user_options or {})
        company, today = self.env.company, fields.Date.context_today(self)
        mode = 'range' if self.filter_date_range else 'single'
        if uo.get('date_to'):
            date_to = fields.Date.to_date(uo['date_to'])
            date_from = fields.Date.to_date(uo.get('date_from')) if mode == 'range' else None
        else:
            key = OPENING_TO_PRESET.get(self.default_opening_date_filter, self.default_opening_date_filter) or 'this_month'
            date_from, date_to = preset_range(key, today, company)
            date_from = date_from if mode == 'range' else None
        if mode == 'range' and not date_from:
            raise UserError('Isi tanggal mulai dan tanggal akhir.')
        if date_from and date_from > date_to:
            raise UserError('Tanggal mulai tidak boleh setelah tanggal akhir.')
        can_compare = bool(self.filter_period_comparison) and not self.clickerp_handler and len(self.column_ids) == 1
        comp = uo.get('comparison') or {}
        number = max(0, min(int(comp.get('number') or 0), MAX_COMPARISON)) if can_compare else 0
        ctype = comp.get('type') if comp.get('type') in ('previous_period', 'previous_year') else 'previous_period'
        periods = [{'date_from': date_from, 'date_to': date_to, 'label': _label(date_from, date_to)}]
        for i in range(1, number + 1):
            periods.append(self._clickerp_shift(date_from, date_to, i, ctype))
        return {
            'date_from': date_from.isoformat() if date_from else None, 'date_to': date_to.isoformat(), 'mode': mode,
            'comparison': {'number': number, 'type': ctype}, 'can_compare': can_compare,
            'include_draft': bool(uo.get('include_draft')) and bool(self.filter_show_draft),
            'unfold_all': bool(uo.get('unfold_all')), '_periods': periods,
        }

    @staticmethod
    def _clickerp_shift(df, dt, i, ctype):
        if ctype == 'previous_year':
            ndf, ndt = (_shift_years(df, i) if df else None), _shift_years(dt, i)
        elif df is None:  # mode tanggal tunggal: mundur per bulan
            ndf, ndt = None, dt - relativedelta(months=i)
            if dt == month_end(dt):
                ndt = month_end(ndt)
        elif df.day == 1 and dt == month_end(dt):
            months = (dt.year - df.year) * 12 + dt.month - df.month + 1
            ndf = df - relativedelta(months=months * i)
            ndt = month_end(ndf + relativedelta(months=months - 1))
        else:
            length = (dt - df).days + 1
            ndt = df - timedelta(days=1 + (i - 1) * length)
            ndf = ndt - timedelta(days=length - 1)
        return {'date_from': ndf, 'date_to': ndt, 'label': _label(ndf, ndt)}

    @staticmethod
    def _clickerp_public(options):
        return {k: v for k, v in options.items() if not k.startswith('_')}

    # ------------------------------------------------------------------ RPC
    def clickerp_get_report(self, user_options=None):
        self.ensure_one()
        options = self._clickerp_options(user_options)
        ev = make_report(self, options)
        today = fields.Date.context_today(self)
        return {
            'report': {'id': self.id, 'name': self.name, 'key': self.clickerp_key, 'handler': self.clickerp_handler,
                       'can_draft': bool(self.filter_show_draft)},
            'options': self._clickerp_public(options),
            'presets': [{'key': k, 'label': lbl, **{f: v.isoformat() for f, v in zip(('date_from', 'date_to'), preset_range(k, today, self.env.company))}}
                        for k, lbl in PRESETS],
            'columns': ev.column_defs(), 'lines': ev.build_lines(), 'actions': ev.custom_actions(),
            'currency': self.env.company.currency_id.name,
        }

    def clickerp_unfold(self, user_options, token):
        self.ensure_one()
        ev = make_report(self, self._clickerp_options(user_options))
        if not hasattr(ev, 'unfold'):
            raise UserError('Baris ini tidak dapat dibuka.')
        return ev.unfold(token)

    def clickerp_custom_action(self, user_options, key):
        self.ensure_one()
        ev = make_report(self, self._clickerp_options(user_options))
        if key not in {a['key'] for a in ev.custom_actions()}:
            raise UserError('Aksi tidak tersedia untuk laporan ini.')
        return getattr(ev, f'do_{key}')()

    def clickerp_audit(self, user_options, token):
        self.ensure_one()
        return make_report(self, self._clickerp_options(user_options)).audit_action(token)

    def clickerp_export_xlsx(self, user_options=None):
        self.ensure_one()
        data = self.clickerp_get_report(user_options)
        buf = io.BytesIO()
        wb = xlsxwriter.Workbook(buf, {'in_memory': True})
        ws = wb.add_worksheet(self.name[:31])
        title = wb.add_format({'bold': True, 'font_size': 14})
        head = wb.add_format({'bold': True, 'bottom': 1, 'align': 'right'})
        head_l = wb.add_format({'bold': True, 'bottom': 1})
        num = wb.add_format({'num_format': '#,##0.00;[Red]-#,##0.00'})
        num_b = wb.add_format({'num_format': '#,##0.00;[Red]-#,##0.00', 'bold': True, 'top': 1})
        pct = wb.add_format({'num_format': '0.0"%"'})
        ws.write(0, 0, f"{self.name} — {self.env.company.name}", title)
        ws.write(1, 0, ', '.join(p['label'] for p in self.clickerp_period_labels(user_options)))
        ws.write(3, 0, '', head_l)
        for j, c in enumerate(data['columns']):
            ws.write(3, j + 1, f"{c['label']}{(' ' + c['sub']) if c.get('sub') and c['sub'] != c['label'] else ''}".strip(), head)
        for i, line in enumerate(data['lines']):
            r = 4 + i
            ws.write(r, 0, line['name'], wb.add_format({'indent': line['level'], 'bold': bool(line.get('bold'))}))
            for j, cell in enumerate(line['columns']):
                if cell['raw'] is None:
                    continue
                fmt = pct if cell['figure'] == 'percentage' else (num_b if line.get('bold') else num)
                ws.write_number(r, j + 1, cell['raw'], fmt)
        ws.set_column(0, 0, 52)
        ws.set_column(1, max(len(data['columns']), 1), 18)
        wb.close()
        fname = f"{(self.clickerp_key or self.name).replace(' ', '_')}_{data['options']['date_to']}.xlsx"
        return {'filename': fname, 'data': base64.b64encode(buf.getvalue()).decode()}

    def clickerp_period_labels(self, user_options=None):
        return [{'label': p['label']} for p in self._clickerp_options(user_options)['_periods']]

    @api.model
    def clickerp_by_key(self, key):
        rep = self.search([('clickerp_key', '=', key)], limit=1)
        if not rep:
            raise UserError(f'Laporan “{key}” tidak ditemukan.')
        return rep
