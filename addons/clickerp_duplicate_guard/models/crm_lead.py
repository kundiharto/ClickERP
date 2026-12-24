from odoo import models
from odoo.fields import Domain
from odoo.tools import format_date, html2plaintext
from odoo.tools.sql import escape_psql

from ..lib.needs import same_need, words
from .duplicate_mixin import Match

CANDIDATES = 200


class CrmLead(models.Model):
    _name = 'crm.lead'
    _inherit = ['clickerp.duplicate.mixin', 'crm.lead']

    _duplicate_depends = ('name', 'description', 'partner_id', 'partner_name', 'email_normalized', 'phone_sanitized', 'company_id', 'won_status', 'active',
                          'pi_inquiry_ids.line_ids.name')

    def _duplicate_needs(self):
        """Isi permintaan. Judul lead buatan Inquiry selalu sama ("Permintaan produk — nama pelanggan"), jadi yang dibaca kebutuhannya."""
        customer = words(' '.join(filter(None, (self.partner_id.name, self.partner_id.commercial_partner_id.name, self.partner_name, self.contact_name))))
        texts = [self.name] + self.sudo().pi_inquiry_ids.line_ids.mapped('name')
        needs = [need for need in (words(text, customer) for text in texts) if need]
        return needs or [words(html2plaintext(self.description or ''), customer)]

    def _duplicate_customer_domain(self):
        same = []
        if self.partner_id:
            same.append(Domain('partner_id.commercial_partner_id', '=', self.partner_id.commercial_partner_id._origin.id))
        if self.email_normalized:
            same.append(Domain('email_normalized', '=', self.email_normalized))
        if self.phone_sanitized:
            same.append(Domain('phone_sanitized', '=', self.phone_sanitized))
        if self.partner_name and not self.partner_id:
            same.append(Domain('partner_name', '=ilike', escape_psql(self.partner_name.strip())))
        return Domain.OR(same) if same else None

    def _duplicate_matches(self):
        customer = self._duplicate_customer_domain()
        if customer is None or not self.active or self.won_status != 'pending':
            return []
        needs = self._duplicate_needs()
        leads = self.env['crm.lead'].sudo().search(customer & Domain([
            ('id', '!=', self._origin.id), ('won_status', '=', 'pending'), ('company_id', 'in', (self.company_id.id, False))]), order='id desc', limit=CANDIDATES)
        return [Match(lead, self.env._('pelanggan dan kebutuhannya sama'), False) for lead in leads
                if any(same_need(a, b) for a in needs for b in lead._duplicate_needs())]

    def _duplicate_detail(self):
        return ' · '.join(filter(None, (self.stage_id.name, self.user_id.name, format_date(self.env, self.create_date))))
