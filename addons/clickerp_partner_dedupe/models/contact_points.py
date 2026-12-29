"""Nomor dan email lain milik satu kontak. Disimpan sebagai alias yang sudah ada, jadi deteksi duplikat langsung mengenalinya.

Telepon dan email utama tetap kolom bawaannya. Yang di sini menjawab dua hal: nomor mana yang dipakai WhatsApp, dan siapa pengirim
email dari alamat keduanya."""
from odoo import api, fields, models

from ..services import normalizer as nz


class ResPartner(models.Model):
    _inherit = 'res.partner'
    _rec_names_search = ('complete_name', 'email', 'ref', 'vat', 'partner_alias_ids.value')

    reach_ids = fields.One2many('partner.alias', 'partner_id', 'Nomor dan Email Lain', domain=[('kind', 'in', ('phone', 'email'))])
    whatsapp_number = fields.Char('Nomor WhatsApp', compute='_compute_whatsapp_number', inverse='_inverse_whatsapp_number', search='_search_whatsapp_number',
                                  help='Isi bila berbeda dari teleponnya, misalnya telepon utamanya nomor kantor. Kosong berarti memakai telepon utama.')

    @api.depends('partner_alias_ids.value', 'partner_alias_ids.use', 'partner_alias_ids.kind')
    def _compute_whatsapp_number(self):
        """Mengikuti alias yang tersimpan, bukan baris yang sedang diketik di tabnya; kalau tidak, nomor yang baru diketik terhapus sebelum disimpan."""
        for partner in self:
            partner.whatsapp_number = partner.reach_ids.filtered(lambda a: a.kind == 'phone' and a.use == 'whatsapp').sorted(lambda a: (a.source == 'merge', -a.id))[:1].value or False

    def _inverse_whatsapp_number(self):
        for partner in self:
            value, old = (partner.whatsapp_number or '').strip(), partner.reach_ids.filtered(lambda a: a.kind == 'phone' and a.use == 'whatsapp')
            if not value:
                old.unlink()
                continue
            number = nz.normalize_phone_e164(value)
            same = partner.reach_ids.filtered(lambda a: a.kind == 'phone' and number and a.value_normalized == number)[:1]
            (old - same).write({'use': 'other'})
            if same:
                same.use = 'whatsapp'
            else:
                self.env['partner.alias'].create({'partner_id': partner.id, 'kind': 'phone', 'value': value, 'use': 'whatsapp'})

    def _search_whatsapp_number(self, operator, value):
        return [('reach_ids', 'any', [('kind', '=', 'phone'), ('use', '=', 'whatsapp'), ('value', operator, value)])]

    def _wa_phone(self):
        """Nomor yang dipakai untuk WhatsApp: yang ditandai, lalu telepon utama. Bila telepon utamanya nomor kantor (+62 bukan seluler) atau kosong,
        dipakai nomor seluler lain yang memang dicatat orang; bukan nomor bagian Tagihan dan bukan sisa penggabungan."""
        self.ensure_one()
        partner = self.sudo()       # nomor lain mengikuti hak baca kontaknya, yang sudah diperiksa pemanggil
        if partner.whatsapp_number:
            return partner.whatsapp_number
        if not partner.phone_e164 or partner.phone_e164.startswith('+62') and not partner.mobile_e164:
            mobile = partner.reach_ids.filtered(lambda a: a.kind == 'phone' and a.use in ('personal', 'office', 'other') and a.source != 'merge' and nz.phone_is_mobile_id(a.value_normalized))[:1]
            if mobile:
                return mobile.value
        return partner.phone or ''

    def _all_phones(self):
        """Semua nomor kontak ini dalam bentuk baku, tanpa ganda."""
        self.ensure_one()
        partner = self.sudo()
        return [n for n in dict.fromkeys([partner.phone_e164, *partner.reach_ids.filtered(lambda a: a.kind == 'phone').mapped('value_normalized')]) if n]

    # ------------------------------------------------------------------ email masuk dari alamat lainnya
    @api.model
    def _partners_by_other_email(self, emails):
        """{alamat: kontak} untuk alamat yang bukan email utama siapa pun, tetapi tercatat sebagai email lain atau ikut ditulis di kolom email."""
        emails = {email for email in emails if email}
        if not emails:
            return {}
        Partner, found = self.sudo(), {}
        emails -= set(Partner.search([('email_normalized', 'in', list(emails))]).mapped('email_normalized'))
        for alias in self.env['partner.alias'].sudo().search([('kind', '=', 'email'), ('value_normalized', 'in', list(emails)), ('partner_id.active', '=', True)], order='id'):
            found.setdefault(alias.value_normalized, alias.partner_id)
        for email in emails - set(found):
            for partner in Partner.search([('email', 'ilike', email)], order='id', limit=20):
                if email in nz.split_emails(partner.email):
                    found[email] = partner
                    break
        return {email: partner.sudo(self.env.su) for email, partner in found.items()}

    @api.model
    def _find_or_create_from_emails(self, emails, ban_emails=None, filter_found=None, **kwargs):
        keys = [nz.normalize_email(email).email for email in emails]
        others = self._partners_by_other_email(set(keys) - set(ban_emails or []))      # alamat alias perusahaan sendiri bukan milik kontak mana pun
        others = {email: partner for email, partner in others.items() if not filter_found or partner.filtered(filter_found)}
        if not others:
            return super()._find_or_create_from_emails(emails, ban_emails=ban_emails, filter_found=filter_found, **kwargs)
        rest = [email for email, key in zip(emails, keys) if key not in others]
        answers = iter(super()._find_or_create_from_emails(rest, ban_emails=ban_emails, filter_found=filter_found, **kwargs) if rest else [])
        return [others[key] if key in others else next(answers) for key in keys]
