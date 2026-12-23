from odoo import fields, models
from odoo.exceptions import ValidationError


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    dedupe_confirm_new = fields.Boolean('Tetap buat kontak baru (sudah dicek)', copy=False)

    def _create_customer(self):
        """Konversi lead: jangan membuat kontak kembar. Proses sistem (superuser) tidak diganggu."""
        name = self.contact_name or self.partner_name
        creates = self.contact_name or not self.partner_id
        if name and creates and not (self.env.su or self.dedupe_confirm_new or self.env.context.get('skip_dedupe_check')):
            payload = dict(self._dedupe_payload(), name=name, is_company=not self.contact_name)
            blockers = self.env['res.partner']._dedupe_blockers(payload, exclude_ids=self.partner_id.ids)
            if blockers:
                raise ValidationError(self.env._(
                    'Kontak mirip sudah ada (%s). Pilih kontak itu sebagai Pelanggan, atau centang "Tetap buat kontak baru" di lead.',
                    ', '.join(c['name'] for c in blockers[:3])))
        return super()._create_customer()

    def _dedupe_payload(self):
        """Peta lead → payload layanan dedupe (dipakai Radar di form lead & konversi)."""
        self.ensure_one()
        is_company = bool(self.partner_name)
        return {'name': self.partner_name or self.contact_name or '', 'is_company': is_company, 'email': self.email_from,
                'phone': self.phone, 'street': self.street, 'street2': self.street2, 'zip': self.zip, 'city': self.city,
                'company_id': self.company_id.id or False, 'linked_partner_id': self.partner_id.id}

    def action_dedupe_check(self):
        """Tombol "Cek duplikat": hasil ditampilkan sebagai notifikasi ringkas (Radar penuh ada di form)."""
        self.ensure_one()
        cands = self.env['partner.dedupe.service'].find_candidates(self._dedupe_payload(), company_id=self.company_id.id or None)
        msg = ', '.join(f"{c['name']} ({', '.join(c['reason_labels'])})" for c in cands[:5]) or self.env._('Tidak ada kandidat duplikat.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.env._('Cek duplikat'), 'message': msg, 'type': 'warning' if cands else 'success', 'sticky': bool(cands)}}
