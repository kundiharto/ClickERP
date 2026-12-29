"""Usulan penerima menurut peran. Hanya mengisi penerima di layar kirim; alamat faktur dan alamat kirim di dokumennya tidak disentuh."""
from odoo import api, models

from odoo.addons.clickerp_smartfill.lib.identifiers import normalize_phone_e164


class MailComposeMessage(models.TransientModel):
    _inherit = 'mail.compose.message'

    def _by_role(self, record):
        """Templat yang menulis penerimanya sendiri dihormati, kecuali pemberitahuan pengiriman bawaan."""
        template = self.template_id
        return template.use_default_to or record._name == 'stock.picking' and template == record.company_id.sudo().stock_mail_confirmation_template_id

    def _generate_template_for_composer(self, res_ids, render_fields, allow_suggested=False, find_or_create_partners=True):
        values = super()._generate_template_for_composer(res_ids, render_fields, allow_suggested=allow_suggested, find_or_create_partners=find_or_create_partners)
        if 'partner_ids' in render_fields and find_or_create_partners and self.model in ('sale.order', 'stock.picking'):
            Policy, Partner = self.env['clickerp.contact.recipient'], self.env['res.partner']
            for record in self.env[self.model].browse([res_id for res_id in res_ids if res_id]):
                if self._by_role(record) and (chosen := Policy._arrange(record, Partner.browse(values[record.id].get('partner_ids', [])))):
                    values[record.id]['partner_ids'] = chosen.ids
        return values


class AccountMoveSend(models.AbstractModel):
    _inherit = 'account.move.send'

    @api.model
    def _get_default_mail_partner_ids(self, move, mail_template, mail_lang):
        partners = super()._get_default_mail_partner_ids(move, mail_template, mail_lang)
        return self.env['clickerp.contact.recipient']._arrange(move, partners) if mail_template.use_default_to else partners


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _notify_get_recipients_groups(self, message, model_description):
        """Orang yang dikirimi penawaran karena perannya mendapat tombol buka yang sama dengan pelanggan di dokumennya."""
        groups = super()._notify_get_recipients_groups(message, model_description)
        if not self or self.env.context.get('proforma'):
            return groups
        people = (message.partner_ids | message.partner_cc_ids) & self.env['clickerp.contact.recipient']._people(self, lambda p: p.email_normalized) - self.partner_id
        title = next((options.get('button_access', {}).get('title') for name, _match, options in groups if name == 'portal_customer'), None)
        for person in people:
            url = self._notify_get_action_link('view', access_token=self.sudo()._portal_ensure_token(), pid=person.id, hash=self.sudo()._sign_token(person.id))
            groups.insert(0, (f'clickerp_role_{person.id}', lambda pdata, pid=person.id: pdata['id'] == pid and pdata['type'] != 'user',
                              {'active': True, 'has_button_access': True, 'button_access': {'url': url, **({'title': title} if title else {})}}))
        return groups


class WaComposer(models.TransientModel):
    _inherit = 'clickerp.wa.composer'

    def _data(self):
        """Pelanggan di riwayatnya tetap yang di dokumen; yang diusulkan hanya nama dan nomor penerimanya."""
        data = super()._data()
        if self.res_model not in ('sale.order', 'account.move') or self.intent == 'order_confirm':
            return data
        person = self.env['clickerp.contact.recipient']._people(self._record(), lambda p: normalize_phone_e164(p._wa_phone()) and p.wa_stop_state != 'all')[:1]
        if person and person != data['partner']:
            number = person._wa_phone()
            data.update(name=person.name, phone_raw=number, phone=normalize_phone_e164(number), variables={**data['variables'], 'nama': person.name})
        return data
