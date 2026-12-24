from odoo import models
from odoo.tools import email_normalize

from odoo.addons.clickerp_partner_dedupe.services import normalizer as nz
from odoo.addons.clickerp_pi_inquiry.models.inquiry import CLOSED

from ..lib.needs import same_need, words
from .duplicate_mixin import Match

CANDIDATES = 500


class Inquiry(models.Model):
    _name = 'pi.inquiry'
    _inherit = ['clickerp.duplicate.mixin', 'pi.inquiry']

    _duplicate_depends = ('origin', 'state', 'partner_id', 'customer_name', 'email_from', 'phone', 'company_id', 'line_ids.name', 'line_ids.product_tmpl_id')
    _duplicate_owner = 'owner_id'

    def _duplicate_customer(self):
        """Tanda pengenal pelanggan yang bisa dibandingkan antar-Inquiry, termasuk yang belum ada di Kontak."""
        partner = self.partner_id.commercial_partner_id
        name = nz.normalize_name_auto(self.customer_name or partner.name, True).name
        keys = {('partner', partner._origin.id), ('email', email_normalize(self.email_from or '')),
                ('phone', nz.normalize_phone_e164(self.phone, 'ID')), ('name', name)}
        return {key for key in keys if key[1]}

    def _duplicate_matches(self):
        if self.origin != 'customer' or self.state in CLOSED or not self.line_ids:
            return []
        customer = self._duplicate_customer()
        if not customer:
            return []
        matches = []
        for other in self.env['pi.inquiry'].sudo().search([
                ('id', '!=', self._origin.id), ('origin', '=', 'customer'), ('state', 'not in', CLOSED), ('company_id', '=', self.company_id.id)],
                order='id desc', limit=CANDIDATES):
            if customer & other._duplicate_customer():
                need = next((line.name for line in self.line_ids for old in other.line_ids if line._duplicate_same_need(old)), None)
                if need:
                    matches.append(Match(other, self.env._('pelanggan sama, juga meminta %s', need), False))
        return matches

    def _duplicate_detail(self):
        state = dict(self._fields['state']._description_selection(self.env))[self.state]
        return ' · '.join(filter(None, (state, self.owner_id.name)))


class InquiryLine(models.Model):
    _inherit = 'pi.inquiry.line'

    def _duplicate_same_need(self, other):
        product = self.product_tmpl_id._origin
        return bool(product and product == other.product_tmpl_id) or same_need(words(self.name), words(other.name))
