"""Pemeriksaan sumber konten: dipakai saat ajukan, setujui, jadwalkan, terbit, dan sapuan harian. Dihitung langsung dari data,
tidak bergantung pada antrean peristiwa."""
import json
import re

from odoo import api, models

from odoo.addons.clickerp_smartfill.lib.identifiers import plain_text

SCOPE_OPEN = ('idea', 'planned', 'drafting')
PUBLISHABLE_PRODUCT_STATES = ('approved', 'active')
PRICE_PATTERN = re.compile(r'(?:\bRp\.?\s?\d|\bIDR\s?\d|\bUSD\s?\d|US\$\s?\d)', re.IGNORECASE)


NUMBER = re.compile(r'\d+(?:[.,]\d+)*')


def numbers(text):
    """Semua angka dalam teks, apa pun gaya penulisannya: "0,4" sama dengan "0.4", sedangkan "1.000" bisa berarti seribu atau satu."""
    out = set()
    for token in NUMBER.findall(text or ''):
        *head, tail = re.split('[.,]', token)
        out.add(round(float(f"{''.join(head)}.{tail}") if head else float(tail), 4))
        if head and all(len(part) == 3 for part in (*head[1:], tail)):
            out.add(float(''.join((*head, tail))))
    return out


def plain(html):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', str(html or ''))).strip()


class ContentSources(models.AbstractModel):
    _name = 'pi.content.sources'
    _description = 'Pemeriksaan Sumber Konten'

    @api.model
    def snapshot(self, content):
        """Revisi spesifikasi tiap produk saat ini."""
        return json.dumps({str(p.id): p.pi_spec_revision for p in content.sudo().with_context(active_test=False).product_ids}, sort_keys=True)

    @api.model
    def mentions_price(self, version):
        return bool(PRICE_PATTERN.search(self._text(version)))

    @api.model
    def _text(self, version):
        return ' '.join(filter(None, [version.title, plain(version.body), version.seo_title, version.seo_description]))

    # ------------------------------------------------------------------ angka yang belum terverifikasi (DK-30)
    @api.model
    def unverified(self, version):
        """["Produk: Atribut nilai"] spesifikasi yang belum diverifikasi dan tampil di isi versi ini. Yang tidak disebut isinya tidak ikut,
        supaya artikel tanpa angka tidak selalu diperingatkan."""
        version = version.sudo().with_context(active_test=False)
        text = self._text(version)
        found, words = numbers(text), f' {plain_text(text)} '
        out = []
        for product in version.content_id.product_ids:
            for spec in product.pi_spec_ids.filtered(lambda s: s.filled and not s.verified).sorted(lambda s: (s.sequence, s.id)):
                values = {'number': [spec.value_number], 'range': [spec.value_min, spec.value_max]}.get(spec.value_type, [])
                known = {round(abs(v), 4) for v in values} | numbers(' '.join(filter(None, [spec.accuracy, spec.resolution, spec.operating_condition])))
                phrase = plain_text({'text': spec.value_text, 'enum': spec.value_enum}.get(spec.value_type))
                if (known - {0}) & found or (phrase and f' {phrase} ' in words):
                    extra = f' ({spec.accuracy})' if spec.accuracy else ''
                    out.append(f'{product.name}: {spec.attribute_id.name} {spec.display_value}{extra}')
        return out

    @api.model
    def warning(self, version, products, websites):
        """Yang perlu diketahui sebelum terbit, untuk ditampilkan di layar. Tidak menahan apa pun."""
        lines = self.env['pi.product.website']._excluded(products, websites)
        if version.state in ('draft', 'rejected') and not websites and version.content_id.type != 'social':
            lines.append(self.env._('Pilih "Website Tujuan" di konten sebelum diajukan. Website ikut disetujui bersama isinya.'))
        found = self.unverified(version) if version else []
        if found:
            lines.append(self.env._('Angka belum terverifikasi: %s.', '; '.join(found)))
            holding = websites.sudo().filtered(lambda w: w.unverified_policy == 'block')
            if holding:
                lines.append(self.env._('%s menahan terbit sampai angka ini diverifikasi.', ', '.join(holding.mapped('name'))))
        return '\n'.join(lines) or False

    @api.model
    def problems(self, version, at=None, check_spec=True):
        """Daftar alasan (kalimat) mengapa versi ini tidak boleh terbit. Kosong = sumber masih sah."""
        version = version.sudo().with_context(active_test=False)     # produk arsip dan aset di tempat sampah tetap diperiksa
        content = version.content_id
        locked = content.state not in ('drafting', 'review')   # saat ditulis ulang, daftar asetnya sudah milik versi berikutnya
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
        approved_assets = version._scope().get('assets') if check_spec else None
        for asset in content.asset_ids:
            if not asset.active:
                out.append(self.env._('Aset "%s" ada di tempat sampah.', asset.name))
            elif asset.pi_creative_state != 'approved':
                out.append(self.env._('Aset "%s" belum atau tidak lagi disetujui.', asset.name))
            elif asset.pi_spec_stale:
                out.append(self.env._('Aset "%s" perlu diperiksa karena spesifikasi berubah.', asset.name))
            elif approved_assets is not None and approved_assets.get(str(asset.id), None if locked else asset._pi_approved_mark()) != asset._pi_approved_mark():
                out.append(self.env._('Aset "%s" sudah diganti sejak konten ini diajukan. Periksa isinya lagi.', asset.name))
        gone = {int(key) for key in approved_assets or ()} - set(content.asset_ids.ids if locked else ())
        gone -= set(self.env['clickerp.documents.document'].sudo().with_context(active_test=False).browse(gone).exists().ids) if not locked else set()
        if gone:
            out.append(self.env._('%s aset yang disetujui bersama konten ini sudah dihapus.', len(gone)))
        return out
