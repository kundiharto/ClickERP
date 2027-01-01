"""Email Ringkasan Berkala beridentitas ClickERP: tanpa gambar dari server luar, tanpa tips bawaan perangkat lunak asal."""
import re

from odoo import api, fields, models

# Alamat /odoo/... di tautan tetap boleh: itu alamat layar di aplikasi sendiri, bukan nama yang terbaca.
FOREIGN = re.compile(r'\bOdoo|odoo\.com|odoocdn\.com')
CORE_NAMES = {'Your Odoo Periodic Digest', 'Your ClickERP Periodic Digest', 'Odoo Digest Berkala Anda', 'ClickERP Digest Berkala Anda'}
NAMES = {'en_US': 'Periodic Summary', 'id_ID': 'Ringkasan Berkala'}


class Digest(models.Model):
    _inherit = 'digest.digest'

    def _compute_kpis(self, company, user):
        """Ikon bawaannya gambar aplikasi asal yang diambil dari server penerbitnya setiap email dibuka."""
        return [{**kpi, 'kpi_icon': False} for kpi in super()._compute_kpis(company, user)]

    @api.model
    def _clickerp_default_name(self):
        """Nama bawaan diganti setiap modul dipasang atau diperbarui, karena datanya bertanda noupdate. Nama buatan sendiri tidak disentuh."""
        digest = self.env.ref('digest.digest_digest_default', raise_if_not_found=False)
        if digest:
            # Ditulis per bahasa: penulisan biasa ikut mengganti teks Inggrisnya selama bahasa Inggris belum diaktifkan.
            installed = {'en_US', *dict(self.env['res.lang'].get_installed())}
            names = {lang: name for lang, name in NAMES.items() if lang in installed and digest.with_context(lang=lang).name in CORE_NAMES}
            digest.update_field_translations('name', names)
        return True


class DigestTip(models.Model):
    _inherit = 'digest.tip'

    active = fields.Boolean('Aktif', compute='_compute_active', store=True, readonly=False,
                            help='Tips bawaan yang menyebut perangkat lunak asal atau memakai gambarnya tidak ikut dikirim. Tips yang Anda tulis sendiri tetap dikirim.')

    @api.depends('tip_description')
    def _compute_active(self):
        for tip in self:
            tip.active = not FOREIGN.search(tip.with_context(lang='en_US').tip_description or '')
