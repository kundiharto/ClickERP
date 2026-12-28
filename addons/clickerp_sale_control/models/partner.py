"""Standar pembayaran per pelanggan. Hanya penyetuju yang ditunjuk yang dapat mengubahnya, supaya pemeriksaan termin tidak dapat dilewati."""
from odoo import api, fields, models
from odoo.exceptions import AccessError

from .control import APPROVER, STANDARD_FIELDS


class ResPartner(models.Model):
    _inherit = 'res.partner'

    sale_dp_own = fields.Boolean('DP Khusus Pelanggan Ini', company_dependent=True, copy=False,
                                 help='Mati: mengikuti DP standar perusahaan. Nyala: memakai angka di bawahnya, termasuk 0%.')
    sale_dp_standard = fields.Float('DP Standar Pelanggan', company_dependent=True, copy=False, help='Uang muka paling kecil untuk pelanggan ini tanpa persetujuan.')
    sale_can_edit_standard = fields.Boolean(compute='_compute_sale_can_edit_standard')

    @api.depends_context('uid')
    def _compute_sale_can_edit_standard(self):
        self.sale_can_edit_standard = self._sale_standard_editable()

    @api.model
    def _sale_standard_editable(self):
        """Sebelum ada penyetuju yang ditunjuk, belum ada yang dibatasi."""
        return self.env.su or self.env.user.has_group(APPROVER) or not self.env.ref(APPROVER).sudo().user_ids.filtered('active')

    @api.model
    def _commercial_fields(self):
        return super()._commercial_fields() + ['sale_dp_own', 'sale_dp_standard']

    def _sale_standard_values(self):
        return {rec.id: {name: rec[name].id if name == 'property_payment_term_id' else rec[name] for name in STANDARD_FIELDS} for rec in self.sudo()}

    def _sale_check_standard(self, before):
        """Yang boleh berbeda dari semula hanya kontak yang mengikuti perusahaan induknya."""
        after = self._sale_standard_values()
        partner = self.env['res.partner'].sudo()
        blank = {name: partner._fields[name].get_company_dependent_fallback(partner) for name in STANDARD_FIELDS}   # nilai bawaan pelanggan baru
        blank['property_payment_term_id'] = blank['property_payment_term_id'].id
        for rec in self:
            if after[rec.id] == before.get(rec.id, blank):
                continue
            owner = rec.commercial_partner_id
            if owner != rec and after[rec.id] == owner._sale_standard_values()[owner.id]:
                continue
            raise AccessError(self.env._('Termin dan DP standar pelanggan hanya dapat diubah oleh penyetuju yang ditunjuk. '
                                         'Untuk satu penawaran saja, ubah terminnya di penawaran lalu klik “Ajukan Persetujuan”.'))

    @api.model_create_multi
    def create(self, vals_list):
        partners = super().create(vals_list)
        if not self._sale_standard_editable():
            partners._sale_check_standard({})
        return partners

    def write(self, vals):
        if not (STANDARD_FIELDS | {'parent_id'}) & set(vals):
            return super().write(vals)
        before, texts = self._sale_standard_values(), self._sale_standard_texts()
        result = super().write(vals)
        if not self._sale_standard_editable():
            self._sale_check_standard(before)
        self._sale_log_standard(texts)
        return result

    def _sale_standard_texts(self):
        return {rec: {
            self.env._('Termin'): rec.property_payment_term_id.display_name or self.env._('mengikuti standar perusahaan'),
            self.env._('DP'): f'{rec.sale_dp_standard * 100:.4g}%' if rec.sale_dp_own else self.env._('mengikuti standar perusahaan'),
        } for rec in self.sudo()}

    def _sale_log_standard(self, before):
        """Nilai lama dan baru di riwayat kontak. Kontak di bawah perusahaannya hanya mengikuti, jadi tidak ikut dicatat."""
        if self.env.context.get('tracking_disable'):
            return
        for rec, after in self._sale_standard_texts().items():
            changes = [f'{name} {before[rec][name]} → {value}' for name, value in after.items() if value != before[rec][name]]
            if changes and rec == rec.commercial_partner_id:
                where = f' ({self.env.company.name})' if len(self.env.user.company_ids) > 1 else ''
                rec.message_post(body=self.env._('Standar pembayaran%(where)s diubah: %(changes)s.', where=where, changes='; '.join(changes)),
                                 author_id=self.env.user.partner_id.id)
