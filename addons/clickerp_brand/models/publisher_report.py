"""Laporan mingguan ke penerbit perangkat lunak inti dimatikan total.

Isinya nama, email, dan telepon perusahaan, jumlah pengguna, daftar aplikasi, alamat web, serta kode database. ClickERP tidak punya
kontrak dengan penerima itu dan tidak memakai balasannya, jadi tidak disediakan saklar.
"""
from odoo import api, models


class PublisherWarrantyContract(models.AbstractModel):
    _inherit = 'publisher_warranty.contract'

    @api.model
    def _get_sys_logs(self):
        # Satu-satunya metode yang mengirim. Sengaja tanpa super(); balasan kosong membuat pemanggilnya selesai tanpa galat.
        return {'messages': []}

    @api.model
    def _clickerp_disable_cron(self):
        """Data cron inti bertanda noupdate, jadi dimatikan lewat kode setiap modul dipasang atau diperbarui."""
        cron = self.env.ref('mail.ir_cron_module_update_notification', raise_if_not_found=False)
        if cron and cron.active:
            cron.active = False
        return True
