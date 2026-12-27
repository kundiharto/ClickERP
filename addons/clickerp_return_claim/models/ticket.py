from odoo import api, fields, models
from odoo.exceptions import UserError


class HelpdeskTicket(models.Model):
    _inherit = 'clickerp.helpdesk.ticket'

    return_case_ids = fields.One2many('clickerp.quality.alert', 'ticket_id', 'Kasus Retur')
    return_case_count = fields.Integer(compute='_compute_return_case_count', compute_sudo=True)
    return_steps = fields.Html('Langkah Retur', compute='_compute_return_steps', compute_sudo=True, sanitize=False)

    @api.depends('return_case_ids')
    def _compute_return_case_count(self):
        for rec in self:
            rec.return_case_count = len(rec.return_case_ids)

    @api.depends('return_case_ids.claim_steps')
    def _compute_return_steps(self):
        for rec in self:
            rec.return_steps = rec.return_case_ids[:1].claim_steps

    def action_return_case(self):
        """Satu tiket punya satu kasus: klik berikutnya membuka kasus yang sama."""
        self.ensure_one()
        self.check_access('write')
        case = self.sudo().return_case_ids[:1]
        if not case:
            if not self.product_id:
                raise UserError(self.env._('Isi nomor seri atau produknya dulu, supaya dokumen asalnya bisa ditemukan.'))
            line = self.sudo().delivery_line_id
            # sudo: agen membuka kasusnya; isinya dikerjakan Mutu, Gudang, Pembelian, dan Akuntan menurut hak masing-masing
            case = self.env['clickerp.quality.alert'].sudo().create({
                'title': self.env._('Retur: %s', self.name), 'ticket_id': self.id, 'product_id': self.product_id.id, 'lot_id': line.lot_id.id,
                'picking_id': line.picking_id.id, 'description': self.description, 'priority': self.priority, 'user_id': False,
                'company_id': (self.company_id or self.env.company).id})
            self.message_post(body=self.env._('Kasus retur %s dibuka.', case.name), subtype_xmlid='mail.mt_note')
        return {'type': 'ir.actions.act_window', 'res_model': case._name, 'res_id': case.id, 'view_mode': 'form', 'views': [(False, 'form')]}
