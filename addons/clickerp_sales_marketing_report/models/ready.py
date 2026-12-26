"""Rekapan siap pakai: isi laporan per periode dan cakupan yang sudah jadi, dipakai bersama semua yang berhak membukanya.

Membaca seluruh dokumen adalah bagian yang lama, jadi hasilnya disimpan dan disiapkan sedikit demi sedikit di belakang layar.
Rumusnya tidak ada di sini: isinya selalu keluaran `clickerp.sales.report.builder`. Hak lihat dan hak biaya diperiksa saat dibuka, bukan saat disimpan.
Ekspor dan penguncian periode tidak lewat sini: selalu dihitung langsung."""
import hashlib
import json
import logging
import time
from contextlib import contextmanager
from datetime import timedelta
from heapq import nlargest

from odoo import SUPERUSER_ID, api, fields, models
from odoo.sql_db import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY
from odoo.tools.json import json_default

from ..lib.periods import SPAN, Period, shift_months

_logger = logging.getLogger(__name__)

FRESH_MINUTES = 5
LIMIT = 300  # dokumen terbaru yang ditampilkan di balik satu angka
BUDGET = 60  # detik per putaran, supaya server tetap lega untuk pengguna
BATCH = 12  # periode per putaran
HISTORY_MONTHS = 36
ACTIVE_DAYS = 90
SETTINGS = ('clickerp_sales_report_policy', 'clickerp_sales_target', 'clickerp_sales_target_line')
# Semua tabel yang dibaca `facts.py` dan `report.py`. Yang belum terpasang dilewati.
SOURCES = ('sale_order', 'sale_order_line', 'sale_order_line_invoice_rel', 'clickerp_quotation_version', 'clickerp_quotation_discount', 'clickerp_ownership_history', 'account_move', 'account_move_line',
           'account_partial_reconcile', 'account_payment', 'account_move__account_payment', 'account_account', 'crm_lead', 'crm_lost_reason', 'crm_team', 'crm_team_member', 'pi_inquiry', 'pi_inquiry_line',
           'pi_price_override', 'stock_picking', 'stock_picking_type', 'stock_move', 'stock_location', 'purchase_order', 'purchase_order_line', 'product_product', 'product_template', 'product_category', 'uom_uom', 'res_partner', 'res_users',
           'res_company', 'hr_employee', 'hr_version', 'hr_department', 'hr_job', 'clickerp_helpdesk_ticket')


class SalesReportReady(models.Model):
    _name = 'clickerp.sales.report.ready'
    _description = 'Rekapan Laporan Penjualan Siap Pakai'
    _log_access = False

    company_id = fields.Many2one('res.company', required=True, readonly=True, ondelete='cascade')
    kind = fields.Char(required=True, readonly=True)
    year = fields.Integer(required=True, readonly=True)
    part = fields.Integer(required=True, readonly=True)
    scope_type = fields.Char(required=True, readonly=True)
    scope_id = fields.Integer(readonly=True, default=0)
    at = fields.Datetime(required=True, readonly=True)
    day = fields.Date(required=True, readonly=True)
    settings = fields.Char(readonly=True)
    stamp = fields.Char(readonly=True)
    payload = fields.Json(readonly=True, prefetch=False, groups=fields.NO_ACCESS)
    cost_payload = fields.Json(readonly=True, prefetch=False, groups=fields.NO_ACCESS)
    documents = fields.Json(readonly=True, prefetch=False, groups=fields.NO_ACCESS)

    _scope_unique = models.UniqueIndex('(company_id, kind, year, part, scope_type, scope_id)')

    # ------------------------------------------------------------------ tanda perubahan
    @api.model
    def _settings(self):
        """Sidik target dan pengaturan. Jam ubahnya dijumlah, bukan diambil yang terbaru, supaya perubahan yang tersimpan tidak berurutan tetap terlihat."""
        self.env.flush_all()
        self.env.cr.execute(' UNION ALL '.join(f"SELECT '{table}', COUNT(*), SUM(EXTRACT(EPOCH FROM write_date)) FROM {table}" for table in SETTINGS))  # noqa: S608 - nama tabel berasal dari konstanta berkas ini
        return self._digest(sorted(self.env.cr.fetchall()))

    @api.model
    def _stamp(self):
        """Sidik jumlah baris yang pernah ditambah, diubah, dan dihapus menurut catatan PostgreSQL. Sama berarti tidak ada dokumen yang berubah.

        Harus dibaca SEBELUM dokumennya dibaca, di transaksi terpisah (lihat `_reader`): perubahan yang masuk di antaranya lalu paling buruk
        menyebabkan satu hitungan ulang, tidak pernah terlewat."""
        self.env.cr.execute('SELECT relname, n_tup_ins, n_tup_upd, n_tup_del FROM pg_stat_user_tables WHERE schemaname = current_schema() AND relname = ANY(%s) ORDER BY relname', [list(SOURCES)])
        return self._digest(self.env.cr.fetchall())

    @staticmethod
    def _digest(rows):
        return hashlib.sha256(json.dumps(rows, default=str).encode()).hexdigest()

    @contextmanager
    def _reader(self):
        """Penyusun laporan di transaksi sendiri dengan hak sistem, supaya semua dokumen dibaca pada satu titik waktu dan hasilnya sama untuk siapa pun."""
        self.env.flush_all()
        lang = 'id_ID' if self.env['res.lang']._get_data(code='id_ID') else None
        with self.env.registry.cursor() as cr:
            yield self.env(cr=cr, user=SUPERUSER_ID, su=True, context={'lang': lang, 'allowed_company_ids': self.env.company.ids})['clickerp.sales.report.builder']

    # ------------------------------------------------------------------ membuka
    @api.model
    def _of(self, period, scope_type, key=False, fresh=False):
        """Rekapan satu cakupan. Haknya sudah diperiksa pemanggil. `stale`: ada yang berubah sejak dihitung, layar perlu meminta lagi dengan `fresh`."""
        now, today = fields.Datetime.now(), self.env['clickerp.sales.report.facts']._today()
        mark = {'settings': self._settings(), 'stamp': self._stamp()}
        row = None if fresh else self._read(period, scope_type, key)
        if row:
            recent = row['stamp'] == mark['stamp'] or row['at'] >= now - timedelta(minutes=FRESH_MINUTES)
            return {**row, 'stale': not (recent and row['day'] == today and row['settings'] == mark['settings'])}
        with self._reader() as builder:
            parts = builder._parts(builder.env.company, period, scope_type, key)
        return {**self._save(period, scope_type, key, parts, at=now, day=today, **mark), 'stale': False}

    @api.model
    def _read(self, period, scope_type, key):
        self.env.cr.execute("""SELECT at, day, settings, stamp, payload, cost_payload, documents FROM clickerp_sales_report_ready
                                WHERE company_id = %s AND kind = %s AND year = %s AND part = %s AND scope_type = %s AND scope_id = %s""", [*self._place(period, scope_type, key)])
        return self.env.cr.dictfetchone()

    @api.model
    def _place(self, period, scope_type, key):
        return self.env.company.id, period.kind, period.year, period.number, scope_type, key or 0

    @api.model
    def _save(self, period, scope_type, key, parts, at, day, settings, stamp):
        """Simpan, menimpa yang lama. Bila bentrok dengan pengguna lain yang menyimpan hal sama, biarkan: hitungannya tidak perlu diulang."""
        payload, secret, docs = parts
        plain = self.env['clickerp.sales.report.engine']._plain
        documents = {name: [model, plain(nlargest(LIMIT, rows, key=lambda r: (str(r[1]), r[0]))), len(rows)] for name, (model, rows) in docs.items()}
        texts = [json.dumps(part, default=json_default) for part in (payload, secret, documents)]
        if not payload['period']['future']:
            try:
                with self.env.cr.savepoint():
                    self.env.cr.execute("""
                        INSERT INTO clickerp_sales_report_ready (company_id, kind, year, part, scope_type, scope_id, at, day, settings, stamp, payload, cost_payload, documents)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb)
                        ON CONFLICT (company_id, kind, year, part, scope_type, scope_id) DO UPDATE SET at = EXCLUDED.at, day = EXCLUDED.day, settings = EXCLUDED.settings, stamp = EXCLUDED.stamp,
                            payload = EXCLUDED.payload, cost_payload = EXCLUDED.cost_payload, documents = EXCLUDED.documents""",
                                        [*self._place(period, scope_type, key), at, day, settings, stamp, *texts], log_exceptions=False)
            except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
                pass
            self.invalidate_model()
        return {'at': at, 'day': day, **dict(zip(('payload', 'cost_payload', 'documents'), map(json.loads, texts)))}

    # ------------------------------------------------------------------ menyiapkan di belakang layar
    @api.model
    def _cron_prepare(self):
        """Periode yang sedang berjalan diperbarui bila ada yang berubah, lalu periode lama yang belum ada diisi, beberapa setiap putaran."""
        deadline = time.monotonic() + BUDGET
        for company in self.env['res.company'].sudo().search([]):
            if time.monotonic() < deadline and not self.with_context(allowed_company_ids=company.ids)._prepare(deadline):
                break

    @api.model
    def _prepare(self, deadline):
        """→ False bila waktunya habis."""
        now, today = fields.Datetime.now(), self.env['clickerp.sales.report.facts']._today()
        mark = {'settings': self._settings(), 'stamp': self._stamp()}
        live, missing = self._todo(today, mark)
        todo = [*live, *missing][:BATCH]
        if not todo:
            return True
        progress = self.env['ir.cron']._commit_progress
        progress()  # transaksi baru: penyimpanan di bawah tidak berbenturan dengan pengguna yang menyimpan sejak tadi
        started = time.monotonic()
        with self._reader() as builder:
            facts = builder.env['clickerp.sales.report.facts']._load(builder.env.company, min(map(builder._since, todo)))
            for count, period in enumerate(todo, 1):
                parts = {('org', False): builder._parts(builder.env.company, period, 'org', facts=facts)}
                for scope in self._scopes(parts['org', False][0]['tables'], facts if period in live else None):
                    parts[scope] = builder._parts(builder.env.company, period, *scope, facts=facts)
                for scope, part in parts.items():
                    self._save(period, *scope, part, at=now, day=today, **mark)
                if not progress(1) or time.monotonic() > deadline:
                    break
        _logger.info('Rekapan laporan penjualan %s: %s dari %s periode disiapkan dalam %.1f detik', self.env.company.name, count, len(live) + len(missing), time.monotonic() - started)
        return time.monotonic() < deadline

    @api.model
    def _todo(self, today, mark):
        """→ (periode berjalan yang berubah, periode lama yang belum pernah dihitung, dari yang terbaru). Periode terkunci sudah punya isinya sendiri."""
        company = self.env.company
        self.env.cr.execute("""SELECT LEAST((SELECT MIN(date_order) FROM sale_order WHERE company_id = %(c)s)::date,
                                            (SELECT MIN(invoice_date) FROM account_move WHERE company_id = %(c)s AND state = 'posted' AND move_type IN ('out_invoice', 'out_receipt', 'out_refund')))""", {'c': company.id})
        first = self.env.cr.fetchone()[0]
        if not first:
            return [], []
        self.env.cr.execute("SELECT kind, year, part, day, settings, stamp FROM clickerp_sales_report_ready WHERE company_id = %s AND scope_type = 'org'", [company.id])
        have = {row[:3]: row[3:] for row in self.env.cr.fetchall()}
        locked = {(r.kind, r.year, r.part) for r in self.env['clickerp.sales.report'].sudo().search([('company_id', '=', company.id), ('status', '=', 'closed_locked')])}

        def place(period):
            return period.kind, period.year, period.number
        month = Period.containing(today)
        current = [month, month.previous(), Period.containing(today, 'quarter'), Period.containing(today, 'year')]
        live = [p for p in current if p.full_end > first and place(p) not in locked and have.get(place(p)) != (today, mark['settings'], mark['stamp'])]
        old, seen = [], {place(p) for p in current}
        for kind in SPAN:
            period, start = Period.containing(today, kind), max(first, shift_months(today, -HISTORY_MONTHS))
            while period.full_end > start:
                if place(period) not in seen | locked | have.keys():
                    old.append(period)
                period = period.previous()
        return live, sorted(old, key=lambda p: (p.full_end, -SPAN[p.kind]), reverse=True)

    @api.model
    def _scopes(self, tables, facts):
        """Tim dan sales yang punya kegiatan pada periodenya. Untuk periode berjalan ditambah yang aktif belakangan ini, supaya awal bulan pun sudah siap."""
        scopes = {('team', row['id']) for row in tables['teams'] if row['id']} | {('user', row['id']) for row in tables['reps'] if row['id']}
        if facts:
            since = facts.today - timedelta(days=ACTIVE_DAYS)
            for order in facts.orders:
                if order.sq_date and order.sq_date >= since:
                    scopes |= {(kind, key) for kind, key in (('team', order.team_id), ('user', order.sq_user)) if key}
        return sorted(scopes)
