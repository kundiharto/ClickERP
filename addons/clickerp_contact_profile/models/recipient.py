from odoo import api, fields, models


def _starting(name):
    def default(self):
        role = self.env.ref(f'clickerp_contact_profile.role_{name}', raise_if_not_found=False)
        return role and role.ids
    return default


class ContactRecipient(models.Model):
    """Mati: penerima dokumen persis seperti sebelum modul ini ada."""
    _name = 'clickerp.contact.recipient'
    _description = 'Penerima Dokumen'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    by_role = fields.Boolean('Dahulukan Orang Menurut Perannya', tracking=True,
                             help='Bila perusahaan pelanggan punya orang dengan peran yang sesuai, dia yang diusulkan. Bila tidak ada, penerimanya seperti biasa.')
    quotation_role_ids = fields.Many2many('clickerp.contact.role', 'clickerp_recipient_quotation_rel', 'policy_id', 'role_id', 'Penawaran', default=_starting('buyer'))
    invoice_role_ids = fields.Many2many('clickerp.contact.role', 'clickerp_recipient_invoice_rel', 'policy_id', 'role_id', 'Faktur', default=_starting('finance'))
    delivery_role_ids = fields.Many2many('clickerp.contact.role', 'clickerp_recipient_delivery_rel', 'policy_id', 'role_id', 'Pemberitahuan Pengiriman', default=_starting('receiver'))

    _company_unique = models.Constraint('unique(company_id)', 'Pengaturan penerima perusahaan ini sudah ada.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Penerima Dokumen')

    @api.model
    def _open(self):
        company = self.env.company
        policy = self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().create({'company_id': company.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Penerima Dokumen'), 'res_model': self._name, 'res_id': policy.id, 'views': [(False, 'form')]}

    # ------------------------------------------------------------------ mencari orangnya
    @api.model
    def _kind(self, record):
        """Jenis dokumen yang penerimanya diatur di sini, selain itu kosong."""
        if record._name == 'sale.order':
            return 'quotation' if record.state in ('draft', 'sent') else ''
        if record._name == 'account.move':
            return 'invoice' if record.is_sale_document(include_receipts=True) else ''
        return 'delivery' if record._name == 'stock.picking' and record.picking_type_id.code == 'outgoing' else ''

    @api.model
    def _people(self, record, usable):
        """Orang di perusahaan pelanggan dengan peran untuk dokumen ini dan yang `usable` (punya email atau nomor). Kosong bila aturannya mati.

        Yang tertulis di dokumen didahulukan bila perannya cocok, lalu orang di alamat atau cabang itu, baru yang lain."""
        none, kind = self.env['res.partner'], self._kind(record)
        company = record.sudo().company_id or self.env.company
        policy = self.sudo().search([('company_id', '=', company.id), ('by_role', '=', True)], limit=1) if kind else self
        roles, document = policy[f'{kind}_role_ids'] if policy else policy, record.sudo().partner_id
        if not roles or not document:
            return none
        found = document.with_context(active_test=True).search([
            ('commercial_partner_id', '=', document.commercial_partner_id.id), ('contact_role_ids', 'in', roles.ids),
            '|', ('company_id', '=', False), ('company_id', 'parent_of', company.id)]).filtered(usable)
        found = found & document or found.filtered(lambda p: p.parent_id == document) or found
        return none.browse(found.sorted(lambda p: (min((p.contact_role_ids & roles).mapped('sequence')), p.name or '', p.id)).ids)

    @api.model
    def _arrange(self, record, partners):
        """Orang yang berperan ditaruh di depan dan menggantikan alamat umum perusahaannya. Orang lain yang sudah diusulkan tetap ikut."""
        people = self._people(record, lambda p: p.email_normalized)
        if not people:
            return partners
        family = record.sudo().partner_id.commercial_partner_id
        return people | partners.filtered(lambda p: p.id != family.id)
