"""Pemeriksaan sumber konten: dipakai saat ajukan, setujui, jadwalkan, terbit, dan sapuan harian. Dihitung langsung dari data,
tidak bergantung pada antrean peristiwa."""
import json
import re

from odoo import api, models

PUBLISHABLE_PRODUCT_STATES = ('approved', 'active')
PRICE_PATTERN = re.compile(r'(?:\bRp\.?\s?\d|\bIDR\s?\d|\bUSD\s?\d|US\$\s?\d)', re.IGNORECASE)


def plain(html):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', str(html or ''))).strip()


class ContentSources(models.AbstractModel):
    _name = 'pi.content.sources'
    _description = 'Pemeriksaan Sumber Konten'

    @api.model
    def snapshot(self, content):
        """Revisi spesifikasi tiap produk saat ini."""
        return json.dumps({str(p.id): p.pi_spec_revision for p in content.sudo().product_ids}, sort_keys=True)

    @api.model
    def mentions_price(self, version):
        text = ' '.join(filter(None, [version.title, plain(version.body), version.seo_title, version.seo_description]))
        return bool(PRICE_PATTERN.search(text))

    @api.model
    def problems(self, version, at=None, check_spec=True):
        """Daftar alasan (kalimat) mengapa versi ini tidak boleh terbit. Kosong = sumber masih sah."""
        version = version.sudo()
        content = version.content_id
        at = at or self.env.cr.now()
        out = []
        for product in content.product_ids:
            if product.pi_blocked:
                out.append(self.env._('Produk %s diblokir (keselamatan/recall).', product.name))
            elif not product.active or product.pi_state not in PUBLISHABLE_PRODUCT_STATES:
                state = dict(product._fields['pi_state'].selection)[product.pi_state]
                out.append(self.env._('Produk %(p)s berstatus %(s)s; hanya produk Disetujui/Aktif yang boleh diterbitkan.', p=product.name, s=state))
        if check_spec:
            seen = json.loads(version.spec_snapshot_json or '{}')
            for product in content.product_ids:
                old = seen.get(str(product.id))
                if old is None:
                    out.append(self.env._('Produk %s belum diperiksa pada versi ini. Buat versi baru.', product.name))
                elif old != product.pi_spec_revision:
                    out.append(self.env._('Spesifikasi %(p)s berubah (revisi %(a)s menjadi %(b)s).', p=product.name, a=old, b=product.pi_spec_revision))
        for offer_version in version.offer_version_ids:
            offer = offer_version.offer_id
            offer.invalidate_recordset(['status'])
            if offer_version.state != 'active' or offer._effective_version(at) != offer_version or offer.status not in ('active', 'expiring'):
                out.append(self.env._('Harga/ketentuan %s sudah tidak berlaku atau sudah diganti.', offer_version.display_name))
        for asset in content.asset_ids:
            if asset.pi_creative_state != 'approved':
                out.append(self.env._('Aset "%s" belum atau tidak lagi disetujui.', asset.name))
            elif asset.pi_spec_stale:
                out.append(self.env._('Aset "%s" perlu diperiksa karena spesifikasi berubah.', asset.name))
        return out
