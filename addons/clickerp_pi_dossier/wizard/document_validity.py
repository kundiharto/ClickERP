from odoo import fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_pi_core.models.util import local_end_of_day_inclusive, pi_timezone


class DocumentValidityWizard(models.TransientModel):
    _name = 'pi.document.validity.wizard'
    _description = 'Atur Masa Berlaku Dokumen Produk'

    document_id = fields.Many2one('clickerp.documents.document', 'Dokumen', required=True, readonly=True)
    document_type_id = fields.Many2one(related='document_id.pi_document_type_id', string='Jenis Dokumen')
    end_date = fields.Date('Berlaku Sampai', required=True, help='Sampai pukul 23:59 tanggal ini menurut zona waktu perusahaan.')
    source = fields.Char('Sumber', help='Mis. nomor sertifikat atau lembaga penerbit.')
    responsible_id = fields.Many2one('res.users', 'Penanggung Jawab Perpanjangan', domain=[('share', '=', False)], default=lambda s: s.env.user)

    def action_apply(self):
        self.ensure_one()
        doc = self.document_id
        if doc.res_model != 'product.template' or not doc.res_id:
            raise UserError(self.env._('Dokumen ini belum ditautkan ke produk. Tautkan dulu ke produknya (mis. dari tombol "Dokumen" di halaman produk), lalu atur masa berlakunya.'))
        if not doc.pi_document_type_id:
            raise UserError(self.env._('Isi "Jenis Dokumen Produk" pada dokumen dulu (mis. Sertifikat Kalibrasi).'))
        current = self.env['pi.validity'].search([('target_model', '=', doc._name), ('target_id', '=', doc.id), ('kind', '=', 'document'), ('is_current', '=', True)], limit=1)
        if current:
            current._renew(valid_from=self.env.cr.now(), valid_until=self._until(), source=self.source or current.source,
                           responsible_id=self.responsible_id.id)
        else:
            self.env['pi.validity'].create({'kind': 'document', 'target_model': doc._name, 'target_id': doc.id, 'end_date': self.end_date,
                                            'source': self.source, 'responsible_id': self.responsible_id.id})
        self.env['product.template'].browse(doc.res_id)._pi_refresh_eligibility()
        return {'type': 'ir.actions.act_window_close'}

    def _until(self):
        return local_end_of_day_inclusive(self.end_date, pi_timezone(self.env))
