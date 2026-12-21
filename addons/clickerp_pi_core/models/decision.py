import json

from odoo import api, fields, models
from odoo.exceptions import AccessError

from .util import internal, is_internal


class Decision(models.Model):
    _name = 'pi.decision'
    _description = 'Catatan Keputusan (hanya tambah)'
    _order = 'id desc'
    _rec_name = 'summary'

    decision_type = fields.Selection([
        ('offer_approval', 'Persetujuan Versi Penawaran'), ('offer_activation', 'Aktivasi Versi Penawaran'),
        ('product_state', 'Perubahan Status Produk'), ('product_block', 'Blokir/Buka Blokir Produk'),
        ('verification', 'Verifikasi'), ('policy_change', 'Perubahan Kebijakan'), ('validity', 'Masa Berlaku')],
        'Jenis Keputusan', required=True, readonly=True)
    summary = fields.Char('Ringkasan', required=True, readonly=True)
    subject_model = fields.Char('Model Objek', readonly=True, index=True)
    subject_id = fields.Many2oneReference('Objek', model_field='subject_model', readonly=True, index=True)
    outcome = fields.Char('Hasil', readonly=True)
    decided_by = fields.Many2one('res.users', 'Diputuskan Oleh', required=True, readonly=True)
    decided_at = fields.Datetime('Waktu', required=True, readonly=True)
    reason = fields.Text('Alasan', readonly=True)
    evidence_json = fields.Text('Bukti saat memutuskan', readonly=True, groups='clickerp_pi_core.group_pi_cost')
    approval_request_id = fields.Many2one('clickerp.approval.request', 'Permintaan Persetujuan', readonly=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company)

    @api.model
    def _log(self, decision_type, subject, outcome, summary, reason=None, evidence=None, approval=None, user=None):
        company = subject.company_id if 'company_id' in subject._fields and subject.company_id else self.env.company
        return internal(self.sudo()).create({
            'decision_type': decision_type, 'subject_model': subject._name, 'subject_id': subject.id,
            'outcome': outcome, 'summary': summary, 'reason': reason or False,
            'evidence_json': json.dumps(evidence, default=str) if evidence else False,
            'approval_request_id': approval.id if approval else False,
            'decided_by': (user or self.env.user).id, 'decided_at': self.env.cr.now(), 'company_id': company.id})

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Catatan keputusan hanya dibuat oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('Catatan keputusan tidak dapat diubah. Buat keputusan baru bila ada koreksi.'))

    def unlink(self):
        raise AccessError(self.env._('Catatan keputusan tidak dapat dihapus.'))
