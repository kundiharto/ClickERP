"""Hasil layar yang disimpan sementara, supaya laporan yang pernah dibuka tampil seketika.

Layar menampilkan hasil terakhir beserta jamnya. Bila sudah lewat beberapa menit, ia meminta hitungan baru di belakang lalu menggantinya.
Ekspor, penguncian periode, dan asisten tidak lewat sini: selalu dihitung langsung.
Tersimpan per pengguna dan hanya cocok selama haknya, target, kebijakan, dan laporan terkunci tidak berubah."""
import hashlib
import json
from datetime import timedelta

from odoo import api, fields, models
from odoo.sql_db import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY
from odoo.tools.json import json_default

FRESH_MINUTES = 5
KEEP_DAYS = 7
SETTINGS = ('clickerp_sales_report_policy', 'clickerp_sales_target', 'clickerp_sales_target_line', 'clickerp_sales_report', 'clickerp_sales_snapshot')


class SalesReportCache(models.Model):
    _name = 'clickerp.sales.report.cache'
    _description = 'Hasil Sementara Laporan Penjualan'
    _log_access = False

    key = fields.Char(required=True, readonly=True)
    user_id = fields.Many2one('res.users', required=True, readonly=True, index=True, ondelete='cascade')
    at = fields.Datetime(required=True, readonly=True)
    data = fields.Json(readonly=True)

    _key_unique = models.UniqueIndex('(key)')

    @api.model
    def _key(self, parts):
        """Sidik permintaan, hak pengguna, dan pengaturan yang memengaruhi isinya. Jam ubahnya dijumlah, bukan diambil yang terbaru,
        supaya perubahan yang tersimpan tidak berurutan tetap terlihat."""
        env, access = self.env, self.env['clickerp.sales.report.access']
        stamps = ' UNION ALL '.join(f"SELECT '{table}', COUNT(*), SUM(EXTRACT(EPOCH FROM write_date)) FROM {table}" for table in SETTINGS)
        env.flush_all()
        env.cr.execute(stamps)  # noqa: S608 - nama tabel berasal dari konstanta berkas ini
        settings = sorted(env.cr.fetchall())
        facts = [parts, env.company.id, env.uid, env.lang, sorted(env.user.all_group_ids.ids), sorted(access._teams().ids), sorted(access._led_user_ids()), settings]
        return hashlib.sha256(json.dumps(facts, sort_keys=True, default=str).encode()).hexdigest()

    @api.model
    def _get(self, key):
        """→ (isi, waktu hitung), atau (None, None)."""
        row = self.sudo().search([('key', '=', key), ('user_id', '=', self.env.uid)], limit=1)
        return (row.data, row.at) if row else (None, None)

    @api.model
    def _put(self, key, data):
        """Simpan, menimpa yang lama. Bila bentrok dengan jendela lain yang menyimpan hal sama, biarkan: hitungannya tidak perlu diulang."""
        now, text = fields.Datetime.now(), json.dumps(data, default=json_default)
        try:
            with self.env.cr.savepoint():
                self.env.cr.execute("""INSERT INTO clickerp_sales_report_cache (key, user_id, at, data) VALUES (%s, %s, %s, %s::jsonb)
                                       ON CONFLICT (key) DO UPDATE SET at = EXCLUDED.at, data = EXCLUDED.data""", [key, self.env.uid, now, text])
        except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
            pass
        self.invalidate_model()
        return now

    @api.autovacuum
    def _gc(self):
        self.sudo().search([('at', '<', fields.Datetime.now() - timedelta(days=KEEP_DAYS))]).unlink()

    @api.model
    def _is_fresh(self, at):
        return at >= fields.Datetime.now() - timedelta(minutes=FRESH_MINUTES)
