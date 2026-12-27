from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import html2plaintext

from ..models.repair import OPEN

MANAGER = 'clickerp_helpdesk.group_helpdesk_manager'


class RepairRequest(models.TransientModel):
    """Pratinjau sebelum perbaikan dibuat: agen cukup memeriksa, bukan mengetik ulang."""
    _name = 'clickerp.repair.request'
    _description = 'Minta Perbaikan'

    ticket_id = fields.Many2one('clickerp.helpdesk.ticket', required=True, readonly=True, ondelete='cascade')
    partner_id = fields.Many2one(related='ticket_id.partner_id', string='Pelanggan')
    product_id = fields.Many2one(related='ticket_id.product_id', string='Alat')
    serial = fields.Char(related='ticket_id.serial')
    warranty_state = fields.Selection(related='ticket_id.warranty_state')
    warranty_note = fields.Char(related='ticket_id.warranty_note')
    asset_warning = fields.Char(related='ticket_id.asset_warning')
    attachment_count = fields.Integer('Lampiran Ikut', compute='_compute_attachment_count')
    complaint = fields.Text('Keluhan', compute='_compute_complaint', store=True, readonly=False)

    @api.depends('ticket_id')
    def _compute_complaint(self):
        for rec in self:
            text = html2plaintext(rec.ticket_id.description or '').strip()
            rec.complaint = f'{rec.ticket_id.name}\n{text}' if text and text != rec.ticket_id.name else rec.ticket_id.name

    def _attachments(self):
        return self.env['ir.attachment'].sudo().search([('res_model', '=', self.ticket_id._name), ('res_id', '=', self.ticket_id.id), ('res_field', '=', False)])

    @api.depends('ticket_id')
    def _compute_attachment_count(self):
        for rec in self:
            rec.attachment_count = len(rec._attachments())

    def action_confirm(self):
        self.ensure_one()
        ticket = self.ticket_id
        ticket.check_access('write')
        ticket.sudo().lock_for_update()     # klik ganda menunggu, lalu menemukan perbaikan yang sama
        ticket.invalidate_recordset(['repair_ids'])
        repair = ticket._open_repair()
        if repair:
            return ticket._show_repair(repair)
        company = ticket.company_id or self.env.company
        source = ticket.sudo()
        # sudo: agen hanya meminta; Gudang yang mengonfirmasi dan mengerjakannya menurut hak masing-masing
        Repair = self.env['repair.order'].sudo().with_company(company)
        kind = self.env['stock.picking.type'].sudo().search([('code', '=', 'repair_operation'), ('company_id', '=', company.id)], limit=1)
        if not kind:
            raise UserError(self.env._('Gudang %s belum punya jenis operasi Perbaikan.', company.name))
        repair = Repair.create({
            'company_id': company.id, 'picking_type_id': kind.id, 'ticket_id': ticket.id, 'partner_id': source.partner_id.id, 'product_id': source.product_id.id,
            'product_qty': 1, 'user_id': False, 'priority': '1' if ticket.priority in ('2', '3') else '0', 'under_warranty': ticket.warranty_state == 'valid',
            'warranty_basis': ticket.warranty_note or self.env._('Garansi belum diketahui di tiket %s.', ticket.code),
            'internal_notes': Markup('<p>%s</p>') % escape(self.complaint).replace('\n', Markup('<br/>'))})
        lot = source.delivery_line_id.lot_id
        if lot:
            repair.lot_id = lot
        elif ticket.serial:
            repair.internal_notes += Markup('<p>%s</p>') % self.env._('Nomor seri menurut pelanggan: %s', ticket.serial)
        for attachment in self._attachments():
            attachment.copy({'res_model': repair._name, 'res_id': repair.id})
        repair.message_post(body=self.env._('Diminta dari tiket %(code)s oleh %(user)s.', code=ticket.code, user=self.env.user.name), subtype_xmlid='mail.mt_note')
        ticket.message_post(body=self.env._('Perbaikan %(name)s diminta ke Gudang, %(paid)s.', name=repair.name,
                                            paid=self.env._('ditanggung garansi') if repair.under_warranty else self.env._('berbayar')), subtype_xmlid='mail.mt_note')
        return ticket._show_repair(repair)


class RepairWarranty(models.TransientModel):
    _name = 'clickerp.repair.warranty'
    _description = 'Ubah Garansi Perbaikan'

    ticket_id = fields.Many2one('clickerp.helpdesk.ticket', required=True, readonly=True, ondelete='cascade')
    repair_number = fields.Integer(required=True, readonly=True)
    current = fields.Char('Sekarang', compute='_compute_current', compute_sudo=True)
    covered = fields.Boolean('Ditanggung Garansi', compute='_compute_covered', store=True, readonly=False, compute_sudo=True)
    reason = fields.Char('Alasan')

    def _repair(self):
        self.ensure_one()
        return self.sudo().ticket_id.repair_ids.filtered(lambda r: r.id == self.repair_number)

    @api.depends('repair_number', 'ticket_id')
    def _compute_current(self):
        for rec in self:
            repair = rec._repair()
            rec.current = f'{repair.name}: {"ditanggung garansi" if repair.under_warranty else "berbayar"}. {repair.warranty_basis or ""}'.strip()

    @api.depends('repair_number', 'ticket_id')
    def _compute_covered(self):
        for rec in self:
            rec.covered = not rec._repair().under_warranty

    def action_confirm(self):
        self.ensure_one()
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Manajer Layanan yang dapat mengubah garansi perbaikan.'))
        self.ticket_id.check_access('write')
        reason, repair = (self.reason or '').strip(), self._repair()
        if not reason:
            raise UserError(self.env._('Tulis alasannya, supaya keputusan ini bisa dilacak.'))
        if repair.state not in OPEN:
            raise UserError(self.env._('Perbaikan ini sudah ditutup.'))
        if repair.under_warranty != self.covered:
            state = self.env._('ditanggung garansi') if self.covered else self.env._('berbayar')
            repair.write({'under_warranty': self.covered, 'warranty_basis': self.env._('Diubah %(user)s: %(reason)s', user=self.env.user.name, reason=reason)})
            note = self.env._('Perbaikan %(name)s diubah menjadi %(state)s. Alasan: %(reason)s', name=repair.name, state=state, reason=reason)
            for record in (repair, self.sudo().ticket_id):
                record.message_post(body=note, subtype_xmlid='mail.mt_note', author_id=self.env.user.partner_id.id)
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
