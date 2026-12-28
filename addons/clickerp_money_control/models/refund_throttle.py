import time

from psycopg2.errors import SerializationFailure

from odoo import api, fields, models
from odoo.http import request as http


class RefundThrottle(models.Model):
    """Penghitung batas laju. Hanya disentuh lewat SQL atomik; tidak punya hak akses untuk siapa pun."""
    _name = 'clickerp.refund.throttle'
    _description = 'Batas Laju Portal'
    _log_access = False

    key = fields.Char(required=True)
    window_start = fields.Datetime()
    hits = fields.Integer()

    _key = models.Constraint('unique(key)', 'Satu penghitung per kunci.')

    @api.model
    def _run(self, query, params):
        """Transaksi terpisah: percobaan yang gagal atau dibatalkan tetap terhitung."""
        for attempt in range(5):
            try:
                with self.env.registry.cursor() as cr:
                    cr.execute(query, params)
                    return cr.fetchone()
            except SerializationFailure:
                time.sleep(0.02 * (attempt + 1))
        return None

    @api.model
    def _touch(self, key, seconds):
        """→ jumlah pemakaian `key` dalam jendela yang sedang berjalan, termasuk yang ini. Server mengulang permintaan yang bentrok dengan permintaan lain;
        ulangan itu masih satu percobaan, jadi tidak dihitung dua kali."""
        seen = http.httprequest.environ.setdefault('clickerp.money.hits', {}) if http else {}
        if key not in seen:
            seen[key] = self._count(key, seconds)
        return seen[key]

    @api.model
    def _count(self, key, seconds):
        row = self._run("""
            INSERT INTO clickerp_refund_throttle (key, window_start, hits) VALUES (%(key)s, now() AT TIME ZONE 'UTC', 1)
            ON CONFLICT (key) DO UPDATE SET
                hits = CASE WHEN clickerp_refund_throttle.window_start > (now() AT TIME ZONE 'UTC') - %(seconds)s * interval '1 second' THEN clickerp_refund_throttle.hits + 1 ELSE 1 END,
                window_start = CASE WHEN clickerp_refund_throttle.window_start > (now() AT TIME ZONE 'UTC') - %(seconds)s * interval '1 second'
                                    THEN clickerp_refund_throttle.window_start ELSE now() AT TIME ZONE 'UTC' END
            RETURNING hits""", {'key': key, 'seconds': seconds})
        return row[0] if row else 10 ** 6       # bentrok berulang berarti permintaannya memang terlalu rapat

    @api.model
    def _clear(self, key):
        self._run('UPDATE clickerp_refund_throttle SET hits = 0 WHERE key = %s RETURNING id', [key])
