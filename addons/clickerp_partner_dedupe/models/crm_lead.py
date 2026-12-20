from odoo import models


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    def _dedupe_payload(self):
        """Peta lead → payload layanan dedupe (dipakai Radar di form lead & konversi)."""
        self.ensure_one()
        is_company = bool(self.partner_name)
        return {'name': self.partner_name or self.contact_name or '', 'is_company': is_company, 'email': self.email_from,
                'phone': self.phone, 'street': self.street, 'street2': self.street2, 'zip': self.zip, 'city': self.city,
                'company_id': self.company_id.id or False}

    def action_dedupe_check(self):
        """Tombol "Cek duplikat": hasil ditampilkan sebagai notifikasi ringkas (Radar penuh ada di form)."""
        self.ensure_one()
        cands = self.env['partner.dedupe.service'].find_candidates(self._dedupe_payload(), company_id=self.company_id.id or None)
        msg = ', '.join(f"{c['name']} ({', '.join(c['reason_labels'])})" for c in cands[:5]) or self.env._('Tidak ada kandidat duplikat.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.env._('Cek duplikat'), 'message': msg, 'type': 'warning' if cands else 'success', 'sticky': bool(cands)}}
