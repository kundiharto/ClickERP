from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.fields import Domain

from odoo.addons.clickerp_pi_core.models.util import internal

TYPE_OF = {'photo': 'photo', 'video': 'video', 'graphic': 'graphic', 'illustration': 'illustration', 'copy': 'copy', 'brochure_catalog': 'brochure'}      # jenis permintaan → kode jenis aset
ASSET_CHANGES = {'pi_creative_state', 'pi_product_ids', 'pi_asset_type_id', 'active', 'pi_usage_until'}


class Document(models.Model):
    _inherit = 'clickerp.documents.document'

    service_source = fields.Boolean('Bahan Permintaan', readonly=True, copy=False, index='btree_not_null',
                                    help='Lampiran dokumen asal yang ikut dibawa ke permintaan. Hanya terbaca oleh tim Produk, Kreatif, Konten, dan pemohonnya.')

    @api.model_create_multi
    def create(self, vals_list):
        """Unggahan dari tombol Aset di permintaan langsung menjadi aset berjenis, tanpa diisi lagi."""
        records = super().create(vals_list)
        records._fill_asset_type()
        return records

    def _fill_asset_type(self):
        for rec in self.sudo().filtered(lambda d: d.pi_request_id and not d.pi_asset_type_id):
            kind = self.env['pi.asset.type'].sudo().search([('code', '=', TYPE_OF.get(rec.pi_request_id.type)), ('company_id', 'in', (False, rec.pi_request_id.company_id.id))], limit=1)
            if kind:
                internal(rec).write({'pi_asset_type_id': kind.id})

    @api.model
    def _public_folder_domain(self, folder):
        """Tautan folder publik tidak menyertakan bahan permintaan dan hasil yang belum disetujui."""
        settled = Domain('pi_is_asset', '=', False) & Domain('pi_request_id', '=', False) | Domain('pi_creative_state', '=', 'approved')
        return Domain(super()._public_folder_domain(folder)) & Domain('service_source', '=', False) & settled

    def write(self, vals):
        if 'service_source' in vals and not self.env.su:
            raise AccessError(self.env._('Penanda bahan permintaan diisi sistem.'))
        before = self.sudo().pi_product_ids | self.sudo().pi_main_product_ids if ASSET_CHANGES & set(vals) else None
        res = super().write(vals)
        if before is not None:
            self.env['clickerp.product.readiness']._mark(before | self.sudo().pi_product_ids)
        if vals.get('pi_request_id'):
            self._fill_asset_type()
        return res


class DocumentPermission(models.Model):
    _inherit = 'clickerp.documents.permission'

    service_request_id = fields.Many2one('pi.creative.request', 'Untuk Mengerjakan', readonly=True, ondelete='cascade', index='btree_not_null',
                                         help='Dibuat sendiri untuk pelaksana permintaan ini, dan dicabut setelah selesai atau dialihkan.')
