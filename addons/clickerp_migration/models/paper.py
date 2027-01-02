"""Lampiran pesanan, pembelian, dan faktur. Terbesar dari semuanya, jadi diambil paling akhir."""
import base64
import re

from odoo import fields, models
from odoo.tools import BinaryBytes, html2plaintext

from odoo.addons.clickerp_pi_core.models.util import internal

from ..lib import rules

KINDS = {'sale.order': 'sale', 'purchase.order': 'purchase', 'account.move': 'invoice'}


class PaperWorker(models.AbstractModel):
    _name = 'clickerp.migration.paper'
    _inherit = 'clickerp.migration.file'
    _description = 'Migrasi Lampiran Dokumen'
    _title, _after = 'Lampiran pesanan, pembelian, dan faktur', {}

    def _reasons(self):
        return {**super()._reasons(), 'nothing': self.env._('Dokumennya tidak ada')}

    def _scope(self, source):
        """Hanya pesanan yang jadi. Lampiran penawaran tetap di arsip sistem lama."""
        migration = self.env['clickerp.migration'].browse(self.env.context['migration_id'])
        Item, leaves = self.env['clickerp.migration.item'], []
        for model, kind in KINDS.items():
            items = Item._find(migration, kind, ('res_id', '!=', 0))
            if kind == 'sale':
                items = items.filtered(lambda item: item.payload['state'] in ('sale', 'done'))
            leaves.append(['&', ('res_model', '=', model), ('res_id', 'in', items.mapped('source_id'))])
        return [('res_field', '=', False), '|', '|', *leaves[0], *leaves[1], *leaves[2]]

    def _domain(self, part, source):
        """Selalu dari awal: pesanan yang baru jadi membawa lampiran lamanya."""
        return [('id', '>', part.cursor), *self._scope(source)]

    def _shape(self, part, rows):
        return [(row['id'], {name: value for name, value in row.items() if name not in ('id', 'write_date')}, {'parent_ref': row['res_id']}) for row in rows]

    def _owner(self, part, items):
        """{baris: (model, nomor di sini)}"""
        Item = self.env['clickerp.migration.item']
        here = {model: Item._map(part.migration_id, kind, [item.parent_ref for item in items if item.payload['res_model'] == model]) for model, kind in KINDS.items()}
        return {item: (item.payload['res_model'], here[item.payload['res_model']].get(item.parent_ref)) for item in items}


class BrochureWorker(models.AbstractModel):
    """Brosur produk masuk ke Pustaka Aset dengan keadaan disetujui, karena di sana brosurnya memang sudah dikirim ke pelanggan.
    Dengan begitu penawaran berikutnya melampirkannya sendiri bersama PDF-nya."""
    _name = 'clickerp.migration.brochure'
    _inherit = 'clickerp.migration.file'
    _description = 'Migrasi Brosur'
    _title, _after = 'Brosur produk', {'parent_ref': 'product'}

    def _reasons(self):
        return {**super()._reasons(), 'large': self.env._('Lebih dari 25 MB')}

    def _scope(self, source):
        return [('res_model', '=', 'product.template'), ('res_field', '=', 'brochure_pdf')]

    def _pull(self, part, source):
        rows = super()._pull(part, source)
        names = {row['id']: row['brochure_filename'] for row in source.rows('product.template', [('id', 'in', [row['res_id'] for row in rows]), ('active', 'in', [True, False])], ['brochure_filename'])} if rows else {}
        for row in rows:
            row['file'] = names.get(row['res_id']) or ''
        return rows

    def _folder(self):
        Folder, home = self.env['clickerp.documents.folder'], self.env.ref('clickerp_pi_creative.folder_pi_creative')
        name = self.env._('Brosur Produk')
        return Folder.search([('name', '=', name), ('parent_id', '=', home.id)], limit=1) or Folder.create({'name': name, 'parent_id': home.id, 'company_id': home.company_id.id})

    def _load(self, part, items):
        Document, source, company = self.env['clickerp.documents.document'], self.env.context['migration_source'], part.migration_id.company_id
        products = self.env['clickerp.migration.item']._map(part.migration_id, 'product', items.mapped('parent_ref'))
        kind, folder = self.env['pi.asset.type'].search([('code', '=', 'brochure')], limit=1), self._folder()
        contents = {row['id']: row['datas'] for row in source.rows(self._model, [('id', 'in', [item.source_id for item in items if (item.payload.get('file_size') or 0) <= 25 * 1024 * 1024]), ('res_field', '=', 'brochure_pdf')], ['datas'])}
        for item in items:
            old, product = item.payload, self.env['product.product'].browse(products.get(item.parent_ref, 0)).product_tmpl_id
            have = Document.browse(item.res_id).exists()
            if not product:
                item.write({'status': 'skipped', 'reason': 'nothing'})
                continue
            if (old.get('file_size') or 0) > 25 * 1024 * 1024:
                item.write({'status': 'skipped', 'reason': 'large'})
                continue
            if have and (have.pi_creative_state != 'approved' or len(have.version_ids) > 1):
                item.status = 'loaded'      # sudah diganti tim kreatif di sini
                continue
            content = base64.b64decode(contents.get(item.source_id) or b'')
            if not content:
                item.write({'status': 'skipped', 'reason': 'empty'})
                continue
            have.unlink()
            name = old.get('file') or f'{product.name}.pdf'
            document = internal(Document).create({'name': name if name.lower().endswith('.pdf') else f'{name}.pdf', 'datas': BinaryBytes(content, name), 'folder_id': folder.id, 'company_id': company.id, 'owner_id': self.env.user.id, 'pi_asset_type_id': kind.id, 'pi_product_ids': [(6, 0, product.ids)]})
            internal(document).write({'pi_creative_state': 'approved', 'pi_approved_version_id': document.version_ids[:1].id, 'pi_approved_at': fields.Datetime.now()})
            item.write({'status': 'loaded', 'res_id': document.id})


class OfferWorker(models.AbstractModel):
    """Bukti penawaran pemasok: gambar yang ditempel di uraiannya dan berkas yang dilampirkan. Dasar orang menetapkan harga jual."""
    _name = 'clickerp.migration.offer'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Bukti Penawaran Pemasok'
    _title, _model, _wanted, _after = 'Bukti penawaran pemasok', 'product.supplierinfo', ('supplier_offering',), {'parent_ref': 'supplier'}

    def _reasons(self):
        return {'nothing': self.env._('Harga pemasoknya tidak dibawa'), 'empty': self.env._('Berkasnya kosong')}

    def _scope(self, source):
        names = [name for name in ('supplier_offering', 'supplier_offering_description') if name in source.names(self._model)]
        return [*['|'] * (len(names) - 1), *((name, '!=', False) for name in names)] or [('id', '=', 0)]

    def _shape(self, part, rows):
        return [(number, payload, {'parent_ref': number}) for number, payload, _extra in super()._shape(part, rows)]

    def _next(self, part, limit=5):
        return super()._next(part, limit=limit)

    def _load(self, part, items):
        Proof, source = self.env['clickerp.supplier.evidence'], self.env.context['migration_source']
        prices = self.env['clickerp.migration.item']._map(part.migration_id, 'supplier', items.mapped('parent_ref'))
        words = {row['id']: row['supplier_offering_description'] or '' for row in source.rows(self._model, [('id', 'in', [item.source_id for item in items])], ['supplier_offering_description']) if 'supplier_offering_description' in row}
        for item in items:
            price = self.env['product.supplierinfo'].browse(prices.get(item.parent_ref, 0)).exists()
            if not price:
                item.write({'status': 'skipped', 'reason': 'nothing'})
                continue
            pictures, wanted = [], [*(item.payload.get('supplier_offering') or [])]
            for kind, content, number in rules.pasted(words.get(item.source_id)):
                if number:
                    wanted.append(number)
                else:
                    pictures.append((self.env._('Bukti penawaran %(n)s.%(e)s', n=len(pictures) + 1, e=kind.split('/')[-1].split('+')[0].replace('jpeg', 'jpg')), kind, base64.b64decode(content + '=' * (-len(content) % 4))))
            sizes = source.rows('ir.attachment', [('id', 'in', wanted)], ['name', 'mimetype', 'file_size']) if wanted else []
            for row in sizes:
                if (row.get('file_size') or 0) <= 25 * 1024 * 1024:
                    found = source.rows('ir.attachment', [('id', '=', row['id'])], ['datas'])
                    pictures.append((row['name'] or self.env._('Berkas'), row.get('mimetype') or '', base64.b64decode(found[0]['datas'] or b'') if found else b''))
            pictures = [row for row in pictures if row[2]]
            text = html2plaintext(rules.html_or_empty(re.sub(r'<img[^>]*>', '', words.get(item.source_id) or ''))).strip()
            if not pictures and not text:
                item.write({'status': 'skipped', 'reason': 'empty'})
                continue
            Proof.browse((item.written or {}).get('proof') or []).exists().unlink()      # yang dulu dibawa diganti isi terbarunya; tambahan orang tetap
            proofs = Proof.create([{'price_id': price.id, 'name': name, 'mimetype': kind, 'file': BinaryBytes(content, name), 'sequence': place} for place, (name, kind, content) in enumerate(pictures)])
            if text and text not in (price.buy_note or ''):
                price.buy_note = '\n'.join(filter(None, [price.buy_note, text]))
            item.write({'status': 'loaded', 'reason': False, 'res_id': price.id, 'written': {'proof': proofs.ids}})
