"""Jenis dokumen produk diperkaya (kelompok, penjelasan) dan pengait dokumen → skor dossier."""
from odoo import api, fields, models


class ProductDocumentType(models.Model):
    _inherit = 'pi.product.document.type'
    _order = 'sequence, name'

    sequence = fields.Integer('Urutan', default=10)
    code = fields.Char('Kode', help='Mis. DATASHEET, KALIBRASI.')
    group = fields.Selection([('datasheet', 'Datasheet'), ('manual', 'Manual / Panduan'), ('certificate', 'Sertifikat / Izin'),
                              ('drawing', 'Gambar Teknis'), ('other', 'Lainnya')], 'Kelompok', default='other')
    description = fields.Text('Penjelasan / Templat Isi', help='Apa yang harus ada pada dokumen jenis ini, supaya yang mengunggah tahu dokumen apa yang dicari.')


class Document(models.Model):
    _inherit = 'clickerp.documents.document'

    def _pi_dossier_products(self):
        linked = self.sudo().filtered(lambda d: d.res_model == 'product.template' and d.res_id)
        return self.env['product.template'].sudo().browse(linked.mapped('res_id')).exists()

    def action_pi_set_validity(self):
        """Atur masa berlaku dokumen/sertifikat (mis. sertifikat kalibrasi) lewat dialog."""
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Masa Berlaku Dokumen'), 'res_model': 'pi.document.validity.wizard',
                'view_mode': 'form', 'target': 'new', 'context': {'default_document_id': self.id}}

    def write(self, vals):
        before = self._pi_dossier_products()
        res = super().write(vals)
        if {'pi_document_type_id', 'res_model', 'res_id', 'active'} & set(vals):
            (before | self._pi_dossier_products())._pi_dossier_refresh()
        return res

    def unlink(self):
        products = self._pi_dossier_products()
        res = super().unlink()
        products._pi_dossier_refresh()
        return res


    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._pi_dossier_products()._pi_dossier_refresh()
        return records
