"""Permintaan berhenti yang disampaikan langsung ke sales dicatat dari kontaknya, tanpa menunggu pengelola WhatsApp."""
from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import format_date

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_smartfill.lib.identifiers import normalize_phone_e164


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # Kosong = tanpa nomor yang bisa dipakai WhatsApp. Larangannya melekat pada nomor, jadi kontak lain bernomor sama ikut tertanda.
    wa_stop_state = fields.Selection([('open', 'Boleh Dihubungi'), ('marketing', 'Berhenti Promosi'), ('all', 'Jangan Hubungi Sama Sekali')], 'Izin WhatsApp', compute='_compute_wa_stop', compute_sudo=True, groups='base.group_user')
    wa_stop_note = fields.Char('Keterangan Berhenti WhatsApp', compute='_compute_wa_stop', compute_sudo=True, groups='base.group_user')

    @api.depends('phone', 'reach_ids.value', 'reach_ids.use')
    def _compute_wa_stop(self):
        Preference = self.env['clickerp.wa.contact.preference']
        numbers = {partner: list(dict.fromkeys(n for n in (normalize_phone_e164(partner._wa_phone()), *partner._all_phones()) if n)) for partner in self}
        found = {rec.phone_e164: rec for rec in Preference.search([('phone_e164', 'in', list({n for group in numbers.values() for n in group}))])}
        for partner, group in numbers.items():
            # Yang terketat dari semua nomornya
            rec = max((found[n] for n in group if n in found), key=lambda r: (bool(r.transactional_opt_out), bool(r.marketing_opt_out)), default=None)
            number = bool(group)
            state = 'all' if rec and rec.transactional_opt_out else 'marketing' if rec and rec.marketing_opt_out else 'open'
            partner.wa_stop_state = state if number else False
            partner.wa_stop_note = partner._wa_stop_text(rec) if number and state != 'open' else False

    def _wa_stop_text(self, rec):
        text = self.env._('Nomor ini tidak boleh dikirimi WhatsApp apa pun.') if rec.transactional_opt_out else self.env._('Nomor ini tidak dikirimi promosi WhatsApp. Pesan penawaran, pesanan, dan tagihan tetap boleh.')
        if not rec.opt_out_at:
            return text
        day = format_date(self.env, fields.Datetime.context_timestamp(self, rec.opt_out_at).date())
        origin = {'customer_reply': self.env._('dari balasan pelanggan'), 'omnicrm': self.env._('lewat OmniCRM')}.get(rec.opt_out_source) or (rec.opt_out_user_id and self.env._('oleh %s', rec.opt_out_user_id.name))
        return f"{text} {self.env._('Dicatat %s', day)}{f' {origin}' if origin else ''}."

    def action_wa_stop(self):
        """Menambah larangan promosi. Siapa pun yang boleh membaca kontaknya boleh mencatat; mencabutnya tetap lewat Permintaan STOP."""
        self.ensure_one()
        if not self.env.user._is_internal():
            raise AccessError(self.env._('Permintaan berhenti hanya dicatat oleh staf.'))
        self.check_access('read')
        number = normalize_phone_e164(self._wa_phone())
        if not number:
            raise guide_error(self.env, self.env._('Kontak ini belum punya nomor telepon yang benar. Isi nomornya dulu, contohnya 0812 3456 7890.'),
                              'base.action_partner_form', self.env._('Buka Kontaknya'), res_id=self.id, record=self)
        # sudo sempit: hak kontaknya sudah diperiksa, dan yang ditulis hanya larangan. Hak mengubah atau mencabut Permintaan STOP tidak ikut terbuka.
        preference = self.env['clickerp.wa.contact.preference']._get(number, create=True)
        if not preference._blocks('marketing'):
            preference.write({'marketing_opt_out': True, 'opt_out_source': 'staff'})
            self.message_post(body=self.env._('Pelanggan minta berhenti dikirimi promosi WhatsApp (%s).', number), subtype_xmlid='mail.mt_note')
            self.invalidate_recordset(['wa_stop_state', 'wa_stop_note'])
        return True
