"""Titik sambung ke inti/dossier: jenis keputusan kreatif dan penandaan dampak revisi spesifikasi pada aset & katalog."""
from odoo import fields, models

from odoo.addons.clickerp_pi_core.models.util import internal


class Decision(models.Model):
    _inherit = 'pi.decision'

    decision_type = fields.Selection(selection_add=[('creative_approval', 'Persetujuan Kreatif'), ('asset_retired', 'Aset Dipensiunkan')],
                                     ondelete={'creative_approval': 'cascade', 'asset_retired': 'cascade'})


class SpecImpact(models.Model):
    _inherit = 'pi.spec.impact'

    def _flag_record(self, product, revision, reason, record, name):
        """Tandai aset/katalog terdampak revisi spesifikasi. Satu penandaan terbuka per rekaman; revisi berikutnya memperbarui nomor revisinya."""
        same = self.sudo().search([('product_tmpl_id', '=', product.id), ('res_model', '=', record._name), ('res_id', '=', record.id)])
        if same.filtered(lambda r: r.revision >= revision):
            return self.browse()
        open_one = same.filtered(lambda r: r.state == 'open')
        if open_one:
            internal(open_one[:1]).write({'revision': revision, 'note': reason})
            return open_one[:1]
        return internal(self.sudo()).create({
            'product_tmpl_id': product.id, 'revision': revision, 'res_model': record._name, 'res_id': record.id, 'target_name': name,
            'company_id': (record.company_id or self.env.company).id, 'note': reason})

    def action_done(self):
        res = super().action_done()
        for model in ('clickerp.documents.document', 'pi.catalog'):
            ids = self.sudo().filtered(lambda r: r.res_model == model).mapped('res_id')
            for rec in self.env[model].sudo().browse(ids).exists():
                if not self.sudo().search_count([('res_model', '=', model), ('res_id', '=', rec.id), ('state', '=', 'open')]):
                    internal(rec).write({'pi_spec_stale' if model != 'pi.catalog' else 'spec_stale': False})
        return res
