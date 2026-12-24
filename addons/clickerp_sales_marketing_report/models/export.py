"""Ekspor PDF, XLSX, dan CSV. Semuanya memakai hasil yang sama dengan layar; di sini hanya bentuk berkasnya."""
import csv
import io
import re
from datetime import date

import xlsxwriter

from odoo import api, models
from odoo.exceptions import UserError

from ..lib import present
from ..lib.metrics import COST_KEYS, GROUPS, M
from ..lib.numbers import D
from ..lib.periods import show_date
from .report import COMPARED

FORMULA = ('=', '+', '-', '@', '\t', '\r', '\n')
TYPES = {'pdf': 'application/pdf', 'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'csv': 'text/csv;charset=utf-8'}


def safe(text):
    """Teks yang diawali tanda rumus diberi tanda petik supaya aplikasi spreadsheet tidak menjalankannya."""
    text = '' if text is None else str(text)
    return f"'{text}" if text.lstrip(' ').startswith(FORMULA) else text


class SalesReportExport(models.AbstractModel):
    _name = 'clickerp.sales.report.export'
    _description = 'Ekspor Laporan Penjualan'

    @api.model
    def _tables(self, report):
        """→ [(judul, kolom, baris)]. Sel berupa teks, atau (jenis, angka) dengan jenis money | percent | count | number | score | date."""
        cost = report['metrics']['gm_pct']['state'] != 'restricted'
        previous, last_year, target = report['previous'], report['last_year'], {li['key']: li for li in report['target']['lines']}

        def cell(key, value):
            return present.EMPTY if value is None else (M[key].unit, D(value))

        def metric_cell(key, metric):
            return cell(key, metric['value']) if metric['value'] is not None else present.show_metric(key, metric)
        rows = []
        for code, title in GROUPS:
            for key, spec in M.items():
                if spec.group != code:
                    continue
                metric, line = report['metrics'][key], target.get(key)
                rows.append([title, spec.label, metric_cell(key, metric), cell(key, line['target']) if line else present.EMPTY, ('percent', D(line['progress'])) if line and line['progress'] is not None else present.EMPTY,
                             cell(key, previous['values'].get(key)), cell(key, last_year['values'].get(key)), ' '.join(t for t in ('Estimasi.' if metric['state'] == 'estimate' else '', metric['note']) if t)])
        out = [('Ringkasan', ['Kelompok', 'Metrik', 'Hasil', 'Target', 'Kemajuan', previous['label'], last_year['label'], 'Catatan'], rows)]
        tables = report['tables']
        out.append(('Funnel', ['Tahap', 'Jumlah', 'Nilai'], [[r['label'], ('count', D(r['count'])), ('money', D(r['value']))] for r in tables['funnel']]))
        out.append(('Perjalanan SQ', ['Tahap', 'Jumlah', 'Nilai', 'Porsi'], [[r['label'], ('count', D(r['count'])), ('money', D(r['value'])), ('percent', D(r['share'])) if r['share'] is not None else present.EMPTY] for r in tables['cohort_funnel']]))
        for name, title, head in (('teams', 'Tim', 'Tim'), ('reps', 'Sales', 'Sales')):
            if tables[name]:
                keys = [k for k in COMPARED if cost or k not in COST_KEYS]
                out.append((title, [head, *[M[k].label for k in keys], 'Target penjualan', 'Kemajuan'],
                            [[r['name'], *[cell(k, r.get(k)) for k in keys], ('money', D(r['target'])) if r['target'] is not None else present.EMPTY, ('percent', D(r['progress'])) if r['progress'] is not None else present.EMPTY] for r in tables[name]]))
        out.append(('Umur Piutang', ['Umur', 'Faktur', 'Saldo', 'Porsi'], [[r['label'], ('count', D(r['count'])), ('money', D(r['amount'])), ('percent', D(r['share'])) if r['share'] is not None else present.EMPTY] for r in tables['aging']]))
        if tables['debtors']:
            out.append(('Pelanggan Piutang', ['Pelanggan', 'Piutang', 'Lewat tempo', 'Terlama (hari)'], [[r['name'], ('money', D(r['amount'])), ('money', D(r['overdue'])), ('count', D(r['days']))] for r in tables['debtors']]))
        if tables['top_customers']:
            out.append(('Pelanggan Teratas', ['Pelanggan', 'Penjualan bersih', 'Porsi'], [[r['name'], ('money', D(r['value'])), ('percent', D(r['share'])) if r['share'] is not None else present.EMPTY] for r in tables['top_customers']]))
        if tables['churn']:
            out.append(('Risiko Berhenti', ['Pelanggan', 'Pembelian terakhir', 'Siklus (hari)', 'Sudah (hari)', 'Penjualan 12 bulan', 'Risiko'],
                        [[r['name'], ('date', date.fromisoformat(r['last'])), ('count', D(r['cycle'])), ('count', D(r['idle'])), ('money', D(r['value'])), {'high': 'Tinggi', 'watch': 'Perlu dipantau'}[r['risk']]] for r in tables['churn']]))
        if tables['lost_reasons']:
            out.append(('Alasan Kalah', ['Alasan', 'Jumlah', 'Nilai'], [[r['label'], ('count', D(r['count'])), ('money', D(r['value']))] for r in tables['lost_reasons']]))
        if tables['competitors']:
            out.append(('Pesaing', ['Pesaing', 'Jumlah', 'Nilai'], [[r['label'], ('count', D(r['count'])), ('money', D(r['value']))] for r in tables['competitors']]))
        if tables['cogs_sources']:
            out.append(('Asal HPP', ['Sumber', 'Penjualan', 'Porsi'], [[r['label'], ('money', D(r['amount'])), ('percent', D(r['share']))] for r in tables['cogs_sources']]))
        out.append(('Tren 12 Bulan', ['Bulan', 'Penjualan bersih', 'Tahun lalu', 'Nilai SO', 'Target'],
                    [[r['label'], *[('money', D(r[k])) if r[k] is not None else present.EMPTY for k in ('net_sales', 'last_year', 'so_value', 'target')]] for r in report['trend']]))
        return out

    @api.model
    def _heading(self, report):
        """Baris identitas di atas setiap berkas."""
        locked, target = report['locked'], report['target']
        rows = [('Perusahaan', report['company']), ('Laporan', f"Penjualan & Pemasaran · {report['scope']['name']}"), ('Periode', f"{report['period']['label']} ({present.day(report['period']['start'])} – {present.day(report['period']['end'])})"),
                ('Nomor', (locked and locked['number']) or 'Belum bernomor'),
                ('Status', f"Terkunci{', revisi ' + str(locked['revision']) if locked['revision'] else ''}" if locked else 'SEMENTARA: periode belum dikunci, angka masih bisa berubah')]
        if target['score'] is not None:
            rows.append(('Skor', present.group(D(target['score']) * 100, 1)))
        return rows

    @api.model
    def _csv(self, report):
        out = io.StringIO()
        writer = csv.writer(out, delimiter=';', lineterminator='\r\n')

        def text(cell):
            if not isinstance(cell, tuple):
                return safe(cell)
            kind, value = cell
            if kind == 'date':
                return value.isoformat()
            # Koma desimal tanpa pemisah ribuan, supaya langsung terbaca sebagai angka pada pengaturan Indonesia.
            return format(round(value * 100, 2) if kind == 'percent' else round(value, 2), 'f').replace('.', ',') + ('%' if kind == 'percent' else '')
        for label, value in self._heading(report):
            writer.writerow([safe(label), safe(value)])
        for title, columns, rows in self._tables(report):
            writer.writerow([])
            writer.writerow([safe(title)])
            writer.writerow([safe(c) for c in columns])
            writer.writerows([[text(cell) for cell in row] for row in rows])
        return ('\ufeff' + out.getvalue()).encode()

    @api.model
    def _xlsx(self, report):
        out = io.BytesIO()
        book = xlsxwriter.Workbook(out, {'in_memory': True, 'strings_to_formulas': False, 'strings_to_urls': False, 'strings_to_numbers': False})
        bold, head, title_format = book.add_format({'bold': True}), book.add_format({'bold': True, 'bg_color': '#EDE9FE', 'border': 1, 'text_wrap': True, 'valign': 'top'}), book.add_format({'bold': True, 'font_size': 14})
        formats = {'money': book.add_format({'num_format': '[$Rp-421] #,##0;-[$Rp-421] #,##0'}), 'percent': book.add_format({'num_format': '0.0%'}), 'count': book.add_format({'num_format': '#,##0'}),
                   'number': book.add_format({'num_format': '#,##0.00'}), 'score': book.add_format({'num_format': '0.00'}), 'date': book.add_format({'num_format': 'd mmm yyyy'})}
        for index, (title, columns, rows) in enumerate(self._tables(report)):
            sheet, top = book.add_worksheet(re.sub(r'[\[\]:*?/\\]', ' ', title)[:31]), 0
            if not index:
                sheet.write_string(0, 0, 'Laporan Penjualan & Pemasaran', title_format)
                for top, (label, value) in enumerate(self._heading(report), 1):
                    sheet.write_string(top, 0, label, bold)
                    sheet.write_string(top, 1, safe(value))
                top += 2
            widths = [len(c) for c in columns]
            for col, name in enumerate(columns):
                sheet.write_string(top, col, name, head)
            for line, row in enumerate(rows, top + 1):
                for col, cell in enumerate(row):
                    if isinstance(cell, tuple):
                        kind, value = cell
                        if kind == 'date':
                            sheet.write_datetime(line, col, value, formats['date'])
                        else:
                            sheet.write_number(line, col, float(value), formats[kind])
                        widths[col] = max(widths[col], 18 if kind == 'money' else 10)
                    else:
                        sheet.write_string(line, col, safe(cell))
                        widths[col] = max(widths[col], len(str(cell or '')))
            for col, width in enumerate(widths):
                sheet.set_column(col, col, min(width + 2, 60))
            sheet.freeze_panes(top + 1, 1)
        book.close()
        return out.getvalue()

    @api.model
    def _pdf_values(self, report, signing=False):
        """Isi PDF resmi: angka sudah berbentuk teks yang sama dengan layar. `signing` menaruh pengesahan di halaman terakhir tersendiri,
        jadi letak kolom tanda tangannya selalu sama, dan membuang laba karena dokumennya dibaca lebih banyak orang."""
        def text(cell):
            if not isinstance(cell, tuple):
                return cell or ''
            kind, value = cell
            return show_date(value) if kind == 'date' else present.rupiah(value) if kind == 'money' else present.percent(value) if kind == 'percent' else present.group(value, 0 if kind == 'count' else 2)
        policy, skipped = self.env['clickerp.sales.report.policy']._for(self.env.company), {'Tren 12 Bulan', 'Asal HPP', 'Pesaing'}
        tables = [{'title': title, 'columns': columns, 'numeric': [any(isinstance(row[i], tuple) for row in rows) for i in range(len(columns))], 'rows': [[text(c) for c in row] for row in rows]}
                  for title, columns, rows in self._tables(report) if title not in skipped and rows]
        # Kolom Kelompok dan Catatan membuat tabel ringkasan terlalu lebar untuk kertas; catatannya menjadi keterangan di bawah.
        first, notes = tables[0], []
        if signing:
            hidden = {M[k].label for k in COST_KEYS}
            first['rows'] = [row for row in first['rows'] if row[1] not in hidden]
            notes.append('Laba kotor tidak dicantumkan karena hanya untuk pemegang hak lihat biaya.')
        for row in first['rows']:
            if row[7]:
                notes.append(f'{row[1]}: {row[7]}')
        first.update(columns=first['columns'][1:7], numeric=first['numeric'][1:7], rows=[row[1:7] for row in first['rows']])
        return {'heading': self._heading(report), 'tables': tables, 'notes': notes, 'signing': signing, 'draft': not report['locked'], 'number': (report['locked'] or {}).get('number'), 'title': report['period']['label'], 'scope': report['scope']['name'],
                'signers': [('Manajer Penjualan', policy.manager_id.name or ''), ('Direktur', policy.director_id.name or '')], 'company': self.env.company}

    @api.model
    def _pdf(self, report, signing=False):
        return self.env['ir.actions.report'].sudo()._render_qweb_pdf('clickerp_sales_marketing_report.action_report_sales', res_ids=self.env.company.ids, data={'report_values': self._pdf_values(report, signing)})[0]

    @api.model
    def _export(self, kind, page, params):
        """→ (isi, jenis, nama berkas). Hak ekspor dan cakupannya diperiksa di sini, bukan di layar."""
        if kind not in TYPES:
            raise UserError(self.env._('Jenis berkas tidak dikenal.'))
        self.env['clickerp.sales.report.access']._check_group('export', self.env._('Anda belum punya hak mengekspor laporan. Mintalah ke admin.'))
        screen = self.env['clickerp.sales.report.page']
        scope_type, key = screen._scope(page, params)
        report, _docs = screen._open(screen._period(params), scope_type, key, params)
        content = getattr(self, f'_{kind}')(report)
        locked = report['locked']
        name = re.sub(r'[^\w.-]+', '-', ' '.join(['Laporan Penjualan', report['scope']['name'], report['period']['label'], (locked and locked['number']) or 'sementara'])).strip('-')
        self.env['clickerp.sales.report.log']._note('export', f"{kind.upper()} · {report['scope']['name']} · {report['period']['label']}")
        return content, TYPES[kind], f'{name}.{kind}'


class ReportSales(models.AbstractModel):
    _name = 'report.clickerp_sales_marketing_report.report_sales'
    _description = 'PDF Laporan Penjualan'

    @api.model
    def _get_report_values(self, docids, data=None):
        """Hanya dipanggil lewat ekspor, yang sudah memeriksa hak dan menyiapkan isinya."""
        values = (data or {}).get('report_values')
        if not values or not self.env.su:
            raise UserError(self.env._('Unduh PDF dari tombol di layar laporan.'))
        return {'doc_ids': docids, 'doc_model': 'res.company', 'docs': values['company'], **values}
