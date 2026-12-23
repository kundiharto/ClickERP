from lxml import etree

from odoo import api, models

# Opsi Pengaturan yang di edisi ini hanya memunculkan ajakan upgrade -> fitur ClickERP yang menggantikannya: (judul, penjelasan, aksi).
# Opsi tanpa pengganti cukup disembunyikan; daftar yang belum dibuat ada di docs/KESENJANGAN.md bagian I.
REPLACEMENTS = {
    'module_account_batch_payment': ('Pembayaran Batch', 'Gabungkan beberapa pembayaran dan unduh berkasnya untuk bank.', 'clickerp_payment_batch.action_batch_payment_outbound'),
    'module_account_iso20022': ('Berkas Pembayaran ISO 20022', 'Buat berkas pembayaran untuk diunggah ke bank dari Pembayaran Batch.', 'clickerp_payment_batch.action_batch_payment_outbound'),
    'module_account_budget': ('Anggaran', 'Bandingkan realisasi pendapatan dan biaya dengan anggaran.', 'clickerp_account_budget.action_budget'),
    'module_account_bank_statement_import_qif': ('Impor Mutasi Bank', 'Impor mutasi QIF, OFX, CAMT.053, CSV, dan XLSX.', 'clickerp_bank_import.action_clickerp_bank_import'),
    'module_currency_rate_live': ('Kurs Otomatis', 'Kurs harian Bank Indonesia atau Bank Sentral Eropa masuk sendiri ke tabel kurs.',
                                  'clickerp_currency_rate.action_feed_current'),
    'module_mrp_mps': ('Jadwal Induk Produksi', 'Rencanakan produksi dan pembelian dari prakiraan permintaan.', 'clickerp_mrp_mps.action_clickerp_mps'),
    'module_quality_control': ('Kualitas', 'Atur titik kontrol mutu untuk transfer dan perintah kerja.', 'clickerp_quality.action_quality_point'),
    'module_stock_barcode': ('Barcode', 'Proses transfer, hitung stok, dan produksi dengan pemindai atau kamera.', 'clickerp_barcode.action_barcode_app'),
}

# Menu yang hanya membuka tab Pengaturan berisi opsi upgrade saja. Modulnya belum tentu terpasang, jadi tidak dirujuk dari XML.
EMPTY_SETTINGS_MENUS = ('maintenance.menu_maintenance_config',)


class IrUiMenu(models.Model):
    _inherit = 'ir.ui.menu'

    def _load_menus_blacklist(self):
        menus = (self.env.ref(xmlid, raise_if_not_found=False) for xmlid in EMPTY_SETTINGS_MENUS)
        return super()._load_menus_blacklist() + [menu.id for menu in menus if menu]


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == 'form':
            self._replace_upsell_settings(arch)
        return arch, view

    @api.model
    def _replace_upsell_settings(self, arch):
        """Sembunyikan (bukan hapus: field-nya bisa dirujuk syarat tampil lain) opsi upgrade, lalu pasang tombol ke fitur ClickERP."""
        blocks = []
        for field in arch.xpath('//field[@widget="upgrade_boolean"]'):
            setting = next(field.iterancestors('setting'), None)
            if setting is None:
                field.set('invisible', '1')
                continue
            already_hidden = setting.get('invisible') == '1'
            own = [f for f in setting.iter('field') if f.get('widget') != 'upgrade_boolean' and f.get('invisible') != '1'
                   and not any(field.get('name') in (p.get('invisible') or '') for p in [f, *f.iterancestors()])]
            if own and next(setting.iter('field')) is not field:
                field.set('invisible', '1')
                continue
            setting.set('invisible', '1')
            replacement = REPLACEMENTS.get(field.get('name'))
            if replacement and not already_hidden and self.env.ref(replacement[2], raise_if_not_found=False):
                setting.addnext(self._replacement_setting(field.get('name'), *replacement))
            blocks += setting.iterancestors('block')
        for block in blocks:
            items = [s for s in block.iter('setting')]
            others = [c for c in block if isinstance(c.tag, str) and c.tag not in ('setting', 'field', 't') and (len(c) or (c.text or '').strip())]
            if not others and all(s.get('invisible') == '1' for s in items):
                block.set('invisible', '1')
        # Aplikasi yang seluruh isinya ajakan upgrade tidak perlu tab kosong (notApp = tidak digambar, field-nya tetap ada).
        for app in {next(b.iterancestors('app'), None) for b in blocks} - {None}:
            if not any(s.get('invisible') != '1' and all(a.get('invisible') != '1' for a in s.iterancestors()) for s in app.iter('setting')):
                app.set('notApp', '1')

    @api.model
    def _replacement_setting(self, name, title, text, action):
        node = etree.Element('setting', {'id': f'clickerp_{name}', 'string': title, 'help': text})
        etree.SubElement(node, 'button', {'name': action, 'type': 'action', 'string': 'Buka', 'class': 'btn-link ps-0', 'icon': 'east'})
        return node
