from odoo import api, models
from odoo.tools import file_open
from odoo.tools.binary import BinaryBytes
from odoo.tools.pdf import BrandedFileWriter, PdfWriter

# Logo bawaan versi lama yang huruf terakhirnya terpotong (SHA-1 berkasnya, sama dengan checksum lampiran).
CROPPED_LOGO = '770077cb6a587c881e96878c61cfc3ffde91a6f2'
MARK = {'/Creator': 'ClickERP', '/Producer': 'ClickERP'}


def _write_stream(self, *args, **kwargs):
    """Metadata PDF gabungan (mis. penawaran) terbaca pelanggan di "Properti Dokumen"."""
    self.add_metadata(MARK)
    return PdfWriter.write_stream(self, *args, **kwargs)


BrandedFileWriter.write_stream = _write_stream


class ResCompany(models.Model):
    _inherit = 'res.company'

    @api.model
    def _clickerp_replace_cropped_logo(self):
        """Ganti hanya logo bawaan yang terpotong. Logo pilihan perusahaan tidak disentuh."""
        partners = self.sudo().with_context(active_test=False).search([]).partner_id
        found = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', 'res.partner'), ('res_field', '=', 'image_1920'), ('res_id', 'in', partners.ids), ('checksum', '=', CROPPED_LOGO)])
        if found:
            with file_open('clickerp_brand/static/img/logo_perusahaan.png', 'rb') as handle:
                self.env['res.partner'].sudo().browse(found.mapped('res_id')).write({'image_1920': BinaryBytes(handle.read(), filename='logo.png')})
        return True


class IrActionsReport(models.Model):
    _inherit = 'ir.actions.report'

    def _render_template(self, template, values=None):
        """Judul bawaan halaman laporan adalah "Odoo Report"; ganti bila laporannya tidak menetapkan judul sendiri."""
        values = {} if values is None else values
        values.setdefault('title', self.env._('Dokumen'))
        return super()._render_template(template, values)
