"""Lampiran pesanan, pembelian, dan faktur. Terbesar dari semuanya, jadi diambil paling akhir."""
import base64

from odoo import fields, models
from odoo.tools import BinaryBytes

from odoo.addons.clickerp_pi_core.models.util import internal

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
