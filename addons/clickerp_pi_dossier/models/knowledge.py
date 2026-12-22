"""Aplikasi (kasus penggunaan) dan FAQ produk: sumber pengetahuan untuk konten dan penawaran."""
from odoo import api, fields, models


class _DossierItem(models.AbstractModel):
    _name = 'pi.dossier.item'
    _description = 'Butir Dossier (dasar)'

    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer('Urutan', default=10)
    company_id = fields.Many2one(related='product_tmpl_id.company_id', store=True)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.product_tmpl_id._pi_dossier_refresh()
        return records

    def write(self, vals):
        res = super().write(vals)
        self.product_tmpl_id._pi_dossier_refresh()
        return res

    def unlink(self):
        products = self.product_tmpl_id
        res = super().unlink()
        products._pi_dossier_refresh()
        return res


class ProductApplication(models.Model):
    _name = 'pi.product.application'
    _inherit = 'pi.dossier.item'
    _description = 'Aplikasi Produk'
    _order = 'product_tmpl_id, sequence, id'
    _rec_name = 'name'

    name = fields.Char('Kasus Penggunaan', required=True, help='Mis. "Pengukuran laju udara pada saluran HVAC".')
    industry = fields.Char('Industri / Sektor', help='Mis. Manufaktur, Rumah sakit, Pertambangan.')
    description = fields.Text('Penjelasan', help='Bagaimana produk dipakai dan manfaatnya. Jangan memuat harga atau janji yang belum disetujui.')


class ProductFaq(models.Model):
    _name = 'pi.product.faq'
    _inherit = 'pi.dossier.item'
    _description = 'FAQ Produk'
    _order = 'product_tmpl_id, sequence, id'
    _rec_name = 'question'

    question = fields.Char('Pertanyaan', required=True)
    answer = fields.Text('Jawaban', required=True)
    reviewed = fields.Boolean('Sudah Ditinjau', help='Centang setelah jawaban diperiksa oleh orang yang memahami produk. Konten pemasaran hanya boleh memakai FAQ yang sudah ditinjau.')
