"""Brosur dan katalog PDF dari katalog yang sudah disusun (reportlab). Hanya produk yang termuat; harga hanya dari versi tersemat; foto hanya dari versi yang disetujui."""
import base64
import mimetypes
import re

from odoo import models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_pi_core.models.util import internal

from ..lib import book
from ..lib.photo import BadPhoto, shrink
from .asset import CREATIVE

PHOTOS = {'sheet': 4, 'grid': 1, 'list': 1}       # foto per produk


class CatalogPdf(models.Model):
    _inherit = 'pi.catalog'

    # ------------------------------------------------------------------ isi
    def _pdf_identity(self):
        """Nama, alamat, kontak, logo, dan warna di PDF. Modul Penawaran menggantinya dengan Format Penawaran, supaya sama dengan surat penawarannya."""
        self.ensure_one()
        company = self.company_id.sudo()
        address = [text for text in (company.street, company.street2, ' '.join(filter(None, (company.city, company.state_id.name, company.zip))), company.country_id.name) if text]
        return {'name': company.name or '', 'tagline': '', 'address': address, 'contacts': [text for text in (company.phone, company.email, company.website) if text],
                'logo': company.logo.content if company.logo and not company.uses_default_logo else b'', 'color': company.primary_color or ''}

    def _pdf_photo(self, version, side, quality, cache, skipped):
        """Foto yang sudah dikecilkan, atau None. Yang rusak dicatat dan dilewati."""
        if version.id not in cache:
            try:
                cache[version.id] = shrink(version.datas.content, side, quality, flat=True)[0]
            except BadPhoto as error:
                cache[version.id] = None
                skipped.append(f'“{version.document_id.name}” ({self.env['product.template']._pi_photo_reason(error)})')
        return cache[version.id]

    def _pdf_items(self, skipped):
        self.ensure_one()
        lines = self.line_ids.filtered('included').sorted('sequence')
        many = len(lines) > 20       # katalog tebal: foto lebih kecil supaya berkasnya tetap bisa dikirim
        layout = self.layout or 'list'
        big = {'sheet': 760 if many else 1200, 'grid': 480, 'list': 260}[layout]
        quality, main, small, items = 74 if many else 84, {}, {}, []
        for line in lines:
            product = line.product_tmpl_id.sudo()
            photos = []
            for version in product._publish_photos(self.company_id):
                data = self._pdf_photo(version, *((400, quality, small) if photos else (big, quality, main)), skipped)
                photos += [data] if data else []
                if len(photos) == PHOTOS[layout]:
                    break
            offer = line.offer_version_id.sudo() if self.with_prices else line.offer_version_id.browse()
            items.append({
                'name': product.name, 'ident': ' · '.join(dict.fromkeys(filter(None, (product.pi_brand, product.pi_model, product.default_code)))), 'category': product.categ_id.name or '',
                'text': product.description_sale or '', 'specs': [(spec.attribute_id.name, spec.display_value or '') for spec in product.pi_spec_ids.filtered(lambda s: s.filled and s.verified)],
                'photos': photos, 'price': self._pdf_money(offer.currency_id, offer.selling_price) if offer else '', 'price_note': self.env._('Versi penawaran V%s', offer.version_no) if offer else ''})
        return items

    def _pdf_money(self, currency, amount):
        """Rupiah ditulis seperti di Indonesia, tanpa sen bila bulat. Mata uang lain mengikuti simbol, letak, dan desimalnya sendiri."""
        if currency.name != 'IDR':
            return formatLang(self.env, amount, currency_obj=currency)
        text = f'{amount:,.2f}'.translate(str.maketrans(',.', '.,')).removesuffix(',00')
        return f'{currency.symbol}\N{NO-BREAK SPACE}{text}'

    def _pdf_lost_note(self):
        """Huruf yang tidak bisa dicetak, disebut bersama produknya selagi datanya masih mudah dibetulkan."""
        found = []
        for product in self.line_ids.filtered('included').product_tmpl_id.sudo():
            specs = product.pi_spec_ids.filtered(lambda s: s.filled and s.verified)
            marks = book.lost(' '.join(filter(None, (product.name, product.pi_brand, product.pi_model, product.default_code, product.categ_id.name, product.description_sale,
                                                      *specs.attribute_id.mapped('name'), *specs.mapped('display_value')))))
            if marks:
                found.append(f'{product.name} ({marks[:20]})')
        return self.env._('Huruf ini tidak bisa dicetak dan akan hilang di PDF: %s.', ', '.join(found)) if found else ''

    def _render_pdf(self, skipped=None):
        """Isi PDF. Mengikuti baris katalog saat disusun, bukan harga atau pilihan produk terkini. `skipped`: daftar yang diisi dengan foto yang dilewati."""
        self.ensure_one()
        if self.state == 'draft' or not self.line_ids:
            raise UserError(self.env._('Susun katalog dulu ("Susun") sebelum membuat PDF.'))
        skipped = [] if skipped is None else skipped
        identity = self._pdf_identity()
        identity['contacts'] = [re.sub('^https?://(www[.])?|/$', '', text) for text in identity['contacts']]
        if identity['logo']:
            try:
                identity['logo'] = shrink(identity['logo'], 900)[0]
            except BadPhoto:        # mis. logo SVG: namanya yang dicetak
                identity['logo'] = b''
        note = self.env._('Harga dan ketentuan berlaku sampai %s.', self.valid_until_label) if self.valid_until_label else ''
        items = self._pdf_items(skipped)
        for item in items:
            item['price_note'] = ' · '.join(filter(None, (item['price_note'], note))) if self.layout == 'sheet' and item['price'] else item['price_note']
        return book.render({'title': self.title, 'number': self.name, 'layout': self.layout or 'list', 'note': note, 'identity': identity, 'items': items,
                            'labels': {'specs': self.env._('Spesifikasi'), 'product': self.env._('Produk'), 'price': self.env._('Harga'), 'contact': self.env._('Informasi dan pemesanan')}})

    def _pdf_name(self):
        return '%s.pdf' % ' '.join((self.title or self.name).replace('/', '-').split())[:120]

    def _note_skipped(self, skipped):
        if skipped:
            self.sudo()._message_log(body=self.env._('Foto yang dilewati di PDF: %s. Unggah ulang di asetnya, lalu buat PDF lagi.', ', '.join(dict.fromkeys(skipped))))

    # ------------------------------------------------------------------ tombol
    def _released_file(self):
        """Berkas yang disetujui untuk katalog yang sudah dirilis. Draf yang diunggah sesudahnya tidak ikut keluar."""
        asset = self.sudo().asset_id
        return asset.pi_approved_version_id or asset.version_ids.filtered('pi_approved').sorted('id')[-1:]

    def action_download_pdf(self):
        """Siapa pun yang boleh membaca katalognya. Lampirannya dibuat sistem, karena pembaca tidak punya hak menulis di katalog."""
        self.ensure_one()
        self.check_access('read')
        if self.state == 'released':
            asset, version = self.sudo().asset_id, self._released_file()
            if not version.datas:
                if asset.pi_creative_state == 'approved' and asset.url:
                    return {'type': 'ir.actions.act_url', 'url': asset.url, 'target': 'new'}
                raise UserError(self.env._('Berkas yang disetujui untuk katalog ini sudah tidak ada. Hubungi Manajer Kreatif.'))
            data, kind = version.datas.content, version.datas.mimetype
            name = asset.name if mimetypes.guess_type(asset.name)[0] == kind else asset.name + (mimetypes.guess_extension(kind) or '')
        else:
            skipped = []
            data, kind, name = self._render_pdf(skipped), 'application/pdf', self._pdf_name()
            self._note_skipped(skipped)
        att = self.env['ir.attachment'].sudo().create({'name': name, 'raw': data, 'mimetype': kind, 'res_model': self._name, 'res_id': self.id})
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%s?download=true' % att.id, 'target': 'self'}

    def action_pdf_to_asset(self):
        """Simpan PDF sebagai aset kreatif (Draf, ber-harga bila katalog memuat harga) dan jadikan berkas katalog. Susun ulang lalu panggil lagi →
        versi file baru pada aset yang sama (riwayat versi dokumen)."""
        if not self.env.user.has_group(CREATIVE):
            raise UserError(self.env._('Hanya tim Kreatif yang dapat menyimpan PDF sebagai aset.'))
        for rec in self:
            skipped = []
            data = base64.b64encode(rec._render_pdf(skipped)).decode()
            products = rec.line_ids.filtered('included').product_tmpl_id
            asset = rec.asset_id
            if asset and asset.pi_creative_state in ('in_review', 'retired'):
                raise UserError(self.env._('Berkas "%s" sedang ditinjau atau dipensiunkan. Selesaikan atau buka kembali dulu.', asset.name))
            if asset:
                asset.write({'datas': data, 'pi_product_ids': [(6, 0, products.ids)]})
            else:
                kind = self.env.ref('clickerp_pi_creative.asset_type_catalog' if rec.kind != 'brochure' else 'clickerp_pi_creative.asset_type_brochure')
                asset = self.env['clickerp.documents.document'].create({
                    'name': rec._pdf_name(), 'folder_id': self.env.ref('clickerp_pi_creative.folder_pi_creative').id, 'datas': data,
                    'pi_asset_type_id': kind.id, 'pi_product_ids': [(6, 0, products.ids)], 'pi_request_id': rec.request_id.id or False,
                    'company_id': rec.company_id.id})
                rec.write({'asset_id': asset.id})
            if rec.with_prices and asset.pi_creative_state in ('draft', 'rejected'):
                asset.write({'pi_offer_version_ids': [(6, 0, rec.line_ids.offer_version_id.ids)]})
            rec.message_post(body=self.env._('PDF dibuat otomatis dan disimpan sebagai aset "%s" (%s).', asset.name, asset.pi_version_label or ''))
            rec._note_skipped(skipped)
        return {'type': 'ir.actions.act_window', 'res_model': 'clickerp.documents.document', 'res_id': self[:1].asset_id.id, 'view_mode': 'form'}


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    def action_pi_quick_brochure(self):
        """Brosur satu produk dalam satu klik: disusun, dibuat PDF-nya, dan disimpan sebagai aset Draf.

        Yang diperbarui hanya berkas buatan tombol ini sendiri. Berkas desainer dan brosur yang sudah disetujui tidak disentuh."""
        self.ensure_one()
        self.check_access('read')
        if not self.env.user.has_group(CREATIVE):
            raise AccessError(self.env._('Hanya tim Kreatif yang dapat membuat brosur. Yang lain bisa memintanya.'))
        self._pi_take_turn()
        company = self.company_id or self.env.company
        mine = self.env['pi.catalog'].search([('quick_version_id', '!=', False), ('kind', '=', 'brochure'), ('with_prices', '=', False), ('state', 'in', ('draft', 'compiled')),
                                              ('company_id', '=', company.id), ('product_ids', 'in', self.ids)]).filtered(
            lambda c: c.product_ids == self and c.sudo().asset_id.version_ids.sorted('id')[-1:] == c.sudo().quick_version_id)
        waiting = mine.asset_id.filtered(lambda a: a.pi_creative_state == 'in_review')[:1]
        if waiting:
            raise UserError(self.env._('“%s” sedang ditinjau. Tunggu keputusannya, atau batalkan permintaan persetujuannya dulu.', waiting.name))
        catalog = mine.filtered(lambda c: c.asset_id.pi_creative_state in ('draft', 'rejected'))[:1] or self.env['pi.catalog'].create(
            {'title': self.env._('Brosur %s', self.name), 'kind': 'brochure', 'with_prices': False, 'request_id': False, 'product_ids': [(6, 0, self.ids)], 'company_id': company.id})
        catalog.action_compile()
        action = catalog.action_pdf_to_asset()
        internal(catalog.sudo()).write({'quick_version_id': catalog.sudo().asset_id.version_ids.sorted('id')[-1:].id})
        if not self._publish_photos(company):
            catalog.asset_id.sudo()._message_log(body=self._pi_no_photo_note())
        return action

    def _pi_no_photo_note(self):
        """Ditulis di asetnya, tempat orang mendarat setelah mengklik. Tidak ada langkah tambahan."""
        if self.sudo().image_1920 and not self.sudo().pi_photo_asset_id:
            return self.env._('Brosur ini tanpa foto, karena foto produknya dipasang langsung dan belum disetujui. Buka tab Foto di produknya, klik “Ajukan foto ini”, lalu buat brosurnya lagi setelah disetujui.')
        return self.env._('Brosur ini tanpa foto, karena produknya belum punya foto yang disetujui.')
