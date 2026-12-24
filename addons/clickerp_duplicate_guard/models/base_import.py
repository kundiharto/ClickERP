import json

from odoo import fields, models
from odoo.tools import format_date

from odoo.addons.base_import.models.base_import import ImportValidationError

REPEATABLE = {'stock.quant'}     # hitung stok: baris yang sama memperbarui jumlah, bukan menambah data


class ImportLog(models.Model):
    _name = 'clickerp.import.log'
    _description = 'Riwayat Impor Berkas'
    _order = 'id desc'

    name = fields.Char('Berkas', readonly=True)
    fingerprint = fields.Char('Sidik isi', readonly=True, required=True, index=True)
    res_model = fields.Char('Jenis data', readonly=True, required=True)
    record_ids = fields.Json('Data hasil impor', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)


class BaseImport(models.TransientModel):
    _inherit = 'base_import.import'

    def _parse_import_data(self, data, import_fields, options):
        """Berkas yang sama persis tidak diimpor dua kali selama data hasilnya masih ada. Impor yang memperbarui data lewat ID boleh diulang."""
        fingerprint = False
        if self.res_model not in REPEATABLE and not {'id', '.id'} & set(import_fields):
            rows = data[:options['limit']] if options.get('limit') else data
            fingerprint = self.env['clickerp.duplicate.key']._digest(
                json.dumps([self.res_model, self.env.company.id, import_fields, rows], default=str))
            self.env['clickerp.duplicate.key'].sudo()._touch(f'impor|{fingerprint}')
            for log in self.env['clickerp.import.log'].sudo().search([('fingerprint', '=', fingerprint)]):
                left = self.env[self.res_model].sudo().with_context(active_test=False).browse(log.record_ids).exists()
                if left:
                    raise ImportValidationError(self.env._(
                        'Berkas ini sudah diimpor pada %(date)s oleh %(user)s, dan %(count)s datanya masih ada. Impor lagi akan membuat data ganda. '
                        'Bila memang perlu diulang, hapus dulu data hasil impor sebelumnya.',
                        date=format_date(self.env, log.create_date), user=log.create_uid.name, count=len(left)))
        options['clickerp_fingerprint'] = fingerprint
        return super()._parse_import_data(data, import_fields, options)

    def execute_import(self, fields, columns, options, dryrun=False):
        result = super().execute_import(fields, columns, options, dryrun=dryrun)
        fingerprint = options.pop('clickerp_fingerprint', False)
        if fingerprint and result.get('ids') and not dryrun:
            self.env['clickerp.import.log'].sudo().create({
                'name': self.file_name, 'fingerprint': fingerprint, 'res_model': self.res_model, 'record_ids': result['ids'],
                'company_id': self.env.company.id})
        return result
