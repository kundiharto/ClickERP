"""Permintaan berhenti yang disampaikan langsung ke sales dicatat dari kontaknya, tanpa menunggu pengelola WhatsApp."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from odoo.addons.clickerp_smartfill.lib.identifiers import normalize_phone_e164


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # Kosong = tanpa nomor yang bisa dipakai WhatsApp. Larangannya melekat pada nomor, jadi kontak lain bernomor sama ikut tertanda.
    wa_stop_state = fields.Selection([('open', 'Boleh Dihubungi'), ('marketing', 'Berhenti Promosi'), ('all', 'Jangan Hubungi Sama Sekali')], 'Izin WhatsApp', compute='_compute_wa_stop', compute_sudo=True, groups='base.group_user')
    wa_stop_note = fields.Char('Keterangan Berhenti WhatsApp', compute='_compute_wa_stop', compute_sudo=True, groups='base.group_user')

    @api.depends('phone')
    def _compute_wa_stop(self):
        numbers = {partner: normalize_phone_e164(partner.phone) or '' for partner in self}
        found = {rec.phone_e164: rec for rec in self.env['clickerp.wa.contact.preference'].search([('phone_e164', 'in', [n for n in numbers.values() if n])])}
        for partner, number in numbers.items():
            rec = found.get(number)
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
        number = normalize_phone_e164(self.phone)
        if not number:
            raise UserError(self.env._('Kontak ini belum punya nomor telepon yang benar. Isi nomornya dulu, contohnya 0812 3456 7890.'))
        # sudo sempit: hak kontaknya sudah diperiksa, dan yang ditulis hanya larangan. Hak mengubah atau mencabut Permintaan STOP tidak ikut terbuka.
        preference = self.env['clickerp.wa.contact.preference']._get(number, create=True)
        if not preference._blocks('marketing'):
            preference.write({'marketing_opt_out': True, 'opt_out_source': 'staff'})
            self.message_post(body=self.env._('Pelanggan minta berhenti dikirimi promosi WhatsApp (%s).', number), subtype_xmlid='mail.mt_note')
            self.invalidate_recordset(['wa_stop_state', 'wa_stop_note'])
        return True
