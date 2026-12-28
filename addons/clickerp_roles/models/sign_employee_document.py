"""Hasil tanda tangan dari data karyawan tersimpan sendiri sebagai dokumen karyawan.

Diletakkan di sini karena Tanda Tangan dan SDM tidak saling mengenal; permintaan tanda tangan di data karyawan juga dipasang di modul ini (adoption.py).
Jenisnya diambil dari templat, bukan ditebak: yang ditandatangani bisa kontrak, bisa juga surat peringatan."""
import logging
import re

from odoo import fields, models
from odoo.exceptions import AccessError

_logger = logging.getLogger(__name__)


class SignTemplate(models.Model):
    _inherit = 'clickerp.sign.template'

    hcm_document_type_id = fields.Many2one(
        'hcm.document.type', 'Jenis Dokumen Karyawan', ondelete='set null', domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]", tracking=True,
        help='Bila diisi, hasil yang diminta dari data karyawan tersimpan sendiri di Dokumen karyawannya setelah semua pihak selesai. Kosong berarti tidak disimpan.')


class HcmDocument(models.Model):
    _inherit = 'hcm.document'

    sign_request_id = fields.Many2one('clickerp.sign.request', 'Dari Tanda Tangan', readonly=True, copy=False, ondelete='set null', groups='clickerp_sign.group_sign_user')

    _sign_once = models.UniqueIndex('(sign_request_id) WHERE sign_request_id IS NOT NULL', 'Hasil tanda tangan ini sudah tersimpan sebagai dokumen karyawan.')


class SignRequest(models.Model):
    _inherit = 'clickerp.sign.request'

    def _result_is_secret(self):
        """Dokumen medis yang diunggah hanya terbaca yang ditunjuk di Kebijakan SDM. Salinan hasil tanda tangannya mengikuti pengirim saja, bukan semua petugas SDM."""
        return self.res_model == 'hr.employee' and self.sudo().template_id.hcm_document_type_id.medical or super()._result_is_secret()

    def _store_employee_document(self, employee):
        """Sekali per permintaan, dengan hak pengirimnya: yang tidak boleh mengunggah dokumen ini juga tidak bisa lewat tanda tangan. Kegagalannya tidak membatalkan tanda tangan."""
        self.ensure_one()
        request = self.sudo()
        kind, sender = request.template_id.hcm_document_type_id, request.create_uid
        Document = self.env['hcm.document']
        if not kind or Document.sudo().with_context(active_test=False).search_count([('sign_request_id', '=', request.id)], limit=1):
            return Document
        company = employee.company_id
        vals = {'employee_id': employee.id, 'type_id': kind.id, 'date_issue': self.env['hcm.reminder']._today(company), 'file': request.signed_datas,
                'file_name': '%s (ditandatangani).pdf' % re.sub(r'\.pdf$', '', request.name, flags=re.I)}
        try:
            with self.env.cr.savepoint():
                document = Document.with_user(sender).with_context(allowed_company_ids=company.ids).create(vals)
                document.check_access('write')
                self.env.flush_all()
        except Exception as error:  # noqa: BLE001 — tanda tangannya sudah sah; simpanannya bisa diulang dengan tangan
            _logger.info('Hasil tanda tangan %s tidak tersimpan sebagai dokumen karyawan: %s', request.id, error)
            reason = self.env._('%(sender)s tidak berhak menyimpan “%(kind)s” untuk %(name)s', sender=sender.name, kind=kind.name, name=employee.name) if isinstance(error, AccessError) else str(error)
            request.message_post(body=self.env._('Hasilnya tidak tersimpan di Dokumen karyawan: %s. Minta petugas SDM mengunggahnya.', reason.rstrip('.')))
            return Document
        document.sudo().sign_request_id = request
        if kind.expires:        # tanpa tanggal habis, pengingatnya tidak pernah berjalan
            document.sudo().with_context(mail_activity_quick_update=True).activity_schedule('mail.mail_activity_data_todo', user_id=sender.id, summary=self.env._('Isi “Berlaku Sampai” untuk %s', document.sudo().display_name), technical_usage='hcm_document')
        return document


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    def _clickerp_on_signed(self, request):
        res = super()._clickerp_on_signed(request)
        request._store_employee_document(self)
        return res
