import time

from odoo import api, fields, models
from psycopg2.errors import SerializationFailure


class KpiApiUsage(models.Model):
    """Penghitung batas laju. Hanya disentuh lewat SQL atomik; tidak punya hak akses untuk siapa pun."""
    _name = 'clickerp.kpi.api.usage'
    _description = 'Pemakaian API Kinerja'
    _log_access = False

    user_id = fields.Many2one('res.users', required=True, ondelete='cascade')
    minute_start = fields.Datetime()
    minute_count = fields.Integer()

    _user = models.Constraint('unique(user_id)', 'Satu penghitung per pengguna.')

    @api.model
    def _touch(self, user_id):
        """→ jumlah permintaan pada menit ini. Transaksi terpisah: permintaan yang gagal tetap terhitung."""
        def run(cr):
            cr.execute("""
                INSERT INTO clickerp_kpi_api_usage (user_id, minute_start, minute_count) VALUES (%s, now() AT TIME ZONE 'UTC', 1)
                ON CONFLICT (user_id) DO UPDATE SET
                    minute_count = CASE WHEN clickerp_kpi_api_usage.minute_start > (now() AT TIME ZONE 'UTC') - interval '1 minute' THEN clickerp_kpi_api_usage.minute_count + 1 ELSE 1 END,
                    minute_start = CASE WHEN clickerp_kpi_api_usage.minute_start > (now() AT TIME ZONE 'UTC') - interval '1 minute' THEN clickerp_kpi_api_usage.minute_start ELSE now() AT TIME ZONE 'UTC' END
                RETURNING minute_count""", (user_id,))
            return cr.fetchone()[0]
        for attempt in range(5):
            try:
                with self.env.registry.cursor() as cr:
                    return run(cr)
            except SerializationFailure:
                time.sleep(0.02 * (attempt + 1))
        return 10 ** 6  # bentrok berulang berarti permintaannya memang terlalu rapat
