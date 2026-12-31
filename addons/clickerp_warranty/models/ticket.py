import re

from odoo import api, fields, models
from odoo.fields import Domain
from odoo.tools import format_date
from odoo.tools.sql import escape_like_value

CLAIM = [('review', 'Perlu Diputuskan'), ('pending', 'Menunggu Keputusan'), ('accepted', 'Ditanggung'), ('rejected', 'Ditolak')]
COST, DIGIT = 'clickerp_pi_core.group_pi_cost', re.compile(r'\d')
COUNTED = ('pending', 'accepted')       # klaim yang ditolak bukan kerusakan yang ditanggung, jadi tidak dihitung berulang


class HelpdeskTicket(models.Model):
    _inherit = 'clickerp.helpdesk.ticket'

    unit_id = fields.Many2one('clickerp.customer.unit', 'Kartu Alat', compute='_compute_unit_id', store=True, copy=False, index='btree_not_null', compute_sudo=True)
    claim_result = fields.Selection(CLAIM, 'Klaim Garansi', compute='_compute_claim_result', store=True, compute_sudo=True, index='btree_not_null',
                                    help='Terisi sendiri dari perbaikan dan unit pengganti di tiket ini.')
    claim_reject_id = fields.Many2one('clickerp.warranty.reason', 'Alasan Penolakan', compute='_compute_claim_result', store=True, compute_sudo=True, index='btree_not_null')
    warranty_expense_ids = fields.One2many('clickerp.warranty.expense', 'ticket_id', 'Ongkos Garansi', groups=COST)
    can_add_expense = fields.Boolean(compute='_compute_can_add_expense')
    own_expense_ids = fields.Many2many('clickerp.warranty.expense', string='Ongkos yang Anda Catat', compute='_compute_own_expense_ids')
    warranty_terms = fields.Text('Ketentuan Garansi', compute='_compute_warranty_terms')
    history_note = fields.Char(compute='_compute_history')
    repeat_failure = fields.Boolean('Kerusakan Berulang', compute='_compute_history')

    @api.depends('delivery_line_id', 'serial')
    def _compute_unit_id(self):
        Unit = self.env['clickerp.customer.unit'].sudo().with_context(active_test=False)
        for rec in self:
            units = Unit.search([('move_line_id', '=', rec.sudo().delivery_line_id.id)]) if rec.sudo().delivery_line_id else Unit
            named = units.filtered(lambda u: rec.serial and (u.serial or '').lower() == rec.serial.strip().lower())
            rec.unit_id = named[:1] or (units if len(units) == 1 else False) or (not rec.sudo().delivery_line_id and rec.sudo()._customer_unit()) or False

    # ------------------------------------------------------------------ klaim dan riwayatnya
    @api.depends('repair_ids.state', 'repair_ids.under_warranty', 'repair_ids.warranty_pending', 'repair_ids.warranty_reject_id', 'repair_ids.warranty_decided', 'return_case_ids.replacement_id.state',
                 'warranty_state', 'closed', 'warranty_expense_ids.active')
    def _compute_claim_result(self):
        for rec in self:
            repairs = rec.repair_ids.filtered(lambda r: r.state != 'cancel')
            refused = repairs.filtered('warranty_reject_id').warranty_reject_id[:1]
            replaced = rec.return_case_ids.replacement_id.filtered(lambda p: p.state != 'cancel')
            if repairs.filtered('under_warranty') or replaced:
                rec.claim_result = 'accepted'
            elif repairs.filtered('warranty_pending'):
                rec.claim_result = 'pending'
            elif refused or repairs.filtered('warranty_decided'):
                rec.claim_result = 'rejected'
            elif repairs:       # garansinya baru diketahui setelah perbaikannya dibuat berbayar: belum ada yang memutuskan
                rec.claim_result = 'review' if rec.warranty_state == 'valid' and not rec.closed else False
            elif rec.warranty_expense_ids.filtered('active'):       # seluruhnya dikerjakan di luar, misalnya bengkel pabrik, kecuali perbaikannya batal setelah ditolak
                refused = rec.repair_ids.warranty_reject_id[:1]
                rec.claim_result = 'rejected' if refused else 'accepted'
            else:
                rec.claim_result = False
            rec.claim_reject_id = refused if rec.claim_result == 'rejected' else False

    @api.depends('product_id')
    def _compute_warranty_terms(self):
        for rec in self:
            rec.warranty_terms = self.env['clickerp.warranty.policy']._for(rec.company_id or self.env.company)._terms_text(rec.product_id) if rec.product_id else False

    def _history_domain(self):
        """Tiket sebelumnya untuk alat yang sama. Kosong bila alatnya belum dikenali."""
        self.ensure_one()
        unit, serial, owner, parts = self.sudo().unit_id, (self.serial or '').strip(), self.sudo().partner_id.commercial_partner_id, []
        if unit:
            parts.append(Domain('unit_id', 'in', unit._same_tool().ids))
        if owner and DIGIT.search(serial):      # tanpa kartu, nomor yang sama hanya berarti alat yang sama bila pelanggannya juga sama
            parts.append(Domain('serial', '=ilike', escape_like_value(serial)) & Domain('partner_id', 'child_of', owner.ids) & (Domain('product_id', '=', self.product_id.id) if self.product_id else Domain.TRUE))
        if not parts:
            return None
        company = Domain('company_id', 'in', (False, (self.company_id or self.env.company).id))
        return Domain.OR(parts) & company & (Domain('id', '<', self._origin.id) if self._origin.id else Domain.TRUE)

    @api.depends('serial', 'product_id', 'unit_id', 'partner_id', 'claim_result', 'closed')
    @api.depends_context('uid')
    def _compute_history(self):
        for rec in self:
            domain, notes = rec._history_domain(), []
            before = self.search(domain, order='id desc') if domain is not None else self.browse()
            count, joins = rec._repeat_count()
            rec.repeat_failure = bool(count)
            if count:
                months = self.env['clickerp.warranty.policy']._for(rec.company_id or self.env.company).repeat_months
                notes.append(self.env._('Kerusakan berulang: keluhan ini klaim garansi ke-%(n)s dalam %(m)s bulan.', n=count, m=months) if joins else self.env._('Kerusakan berulang: %(n)s klaim garansi dalam %(m)s bulan terakhir.', n=count, m=months))
            if before:
                last, unit = before[0], rec.sudo().unit_id
                single = unit._one_tool() if unit else rec.sudo().product_id.tracking != 'lot'
                notes.append(self.env._('%(what)s sudah %(n)s kali dikeluhkan sebelumnya. Terakhir %(d)s, %(c)s “%(s)s”: %(r)s.',
                                        what=self.env._('Alat ini') if single else self.env._('Barang dari kiriman ini'), n=len(before),
                                        d=format_date(self.env, fields.Datetime.context_timestamp(last, last.create_date).date()), c=last.code, s=last.name, r=last._outcome()))
            rec.history_note = ' '.join(notes) or False

    def _repeat_count(self):
        """(jumlah klaim alat ini bila sudah berulang, apakah keluhan ini salah satunya). Hitungannya sama dengan di kartu alatnya; keluhan baru yang masih
        garansi ikut dihitung sampai ternyata bukan klaim. Alat tanpa kartu tidak ditandai."""
        self.ensure_one()
        rec, unit = self.sudo(), self.sudo().unit_id
        least = self.env['clickerp.warranty.policy']._for(unit.company_id).repeat_count if unit else 0
        if not least or not unit._one_tool():
            return 0, False
        others = self.env['clickerp.customer.unit']._claims_by_unit(unit.company_id, at=rec.create_date or None).get(unit._origin.id, set()) - {(self._name, self._origin.id)}
        joins = rec.claim_result in COUNTED or not rec.claim_result and not rec.closed and rec.warranty_state == 'valid'
        count = len(others) + joins
        return (count, joins) if count >= least else (0, False)

    @api.depends_context('uid')
    @api.depends('claim_result', 'warranty_state')
    def _compute_can_add_expense(self):
        Expense = self.env['clickerp.warranty.expense']
        may, viewer = Expense._may_add(), self.env.user.has_group(COST)
        for rec in self:
            rec.can_add_expense = may or not viewer and bool(rec.product_id) and Expense.has_access('create') and not Expense._agent_refusal(rec.sudo())

    @api.depends_context('uid')
    def _compute_own_expense_ids(self):
        """Hanya bagi yang tidak bisa membuka Biaya Garansi, supaya ia bisa memeriksa dan membetulkan catatannya sendiri."""
        Expense = self.env['clickerp.warranty.expense']
        see = not self.env.user.has_group(COST) and Expense.has_access('read')
        for rec in self:
            rec.own_expense_ids = Expense.with_context(active_test=False).search([('ticket_id', '=', rec._origin.id), ('create_uid', '=', self.env.uid)]) if see and rec._origin.id else False

    def action_add_warranty_expense(self):
        self.ensure_one()
        return self.env['clickerp.warranty.expense']._open_new('ticket_id', self.id, self.company_id or self.env.company)

    def _outcome(self):
        """Akhir ceritanya dalam satu kalimat pendek, tanpa hak Gudang."""
        self.ensure_one()
        ticket = self.sudo()
        repairs = ticket.repair_ids.filtered(lambda r: r.state != 'cancel').sorted('id')
        replaced = ticket.return_case_ids.replacement_id.filtered(lambda p: p.state != 'cancel')
        if replaced:
            return self.env._('diganti unit lain') if 'done' in replaced.mapped('state') else self.env._('unit penggantinya sedang disiapkan')
        if repairs:
            done = repairs[-1].state == 'done'
            paid = self.env._('ditanggung garansi') if repairs[-1].under_warranty else self.env._('garansinya masih diputuskan') if repairs[-1].warranty_pending else \
                self.env._('garansinya ditolak (%s)', ticket.claim_reject_id.name) if ticket.claim_reject_id else self.env._('berbayar')
            return f'{self.env._("diperbaiki") if done else self.env._("masih diperbaiki")}, {paid}'
        if ticket.claim_result == 'accepted':
            return self.env._('ditanggung garansi, dikerjakan di luar')
        return self.env._('ditutup tanpa perbaikan') if ticket.closed else self.env._('masih ditangani')

    def action_open_history(self):
        self.ensure_one()
        domain = self._history_domain()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Riwayat Keluhan'), 'res_model': self._name, 'views': [(self.env.ref('clickerp_warranty.view_claim_list').id, 'list'), (False, 'form')],
                'domain': list(domain) if domain is not None else [('id', '=', 0)], 'context': {'create': False}}

    def _extended_until(self):
        """Akhir garansi dari kartunya bila pernah diperpanjang."""
        self.ensure_one()
        unit = self.sudo().unit_id
        return unit.warranty_end if 'active' in unit.extension_ids.mapped('state') else False

    @api.depends('unit_id')
    def _compute_warranty(self):
        super()._compute_warranty()
        for rec in self:
            until = rec._extended_until()
            if until and (not rec.warranty_end or until > rec.warranty_end):
                rec.warranty_end = until
                day = fields.Datetime.context_timestamp(rec, rec.create_date).date() if rec.create_date else fields.Date.context_today(rec)
                rec.warranty_state = 'valid' if day <= until else 'expired'

    @api.depends('unit_id', 'warranty_end')
    def _compute_warranty_note(self):
        super()._compute_warranty_note()
        for rec in self:
            if rec._extended_until() and rec.warranty_end == rec._extended_until():
                rec.warranty_note = f'{rec.warranty_note or ""} {self.env._("Diperpanjang sampai %s.", format_date(self.env, rec.warranty_end))}'.strip()

    def _warranty_typed(self):
        """Garansinya berlaku hanya karena tanggal atau masanya diketik sendiri, bukan menurut data pengiriman."""
        self.ensure_one()
        rec, line = self.sudo(), self.sudo().delivery_line_id
        if rec.warranty_state != 'valid' or rec._extended_until() and rec.warranty_end == rec._extended_until():
            return False
        return not line or (rec.delivered_on, rec.warranty_start, rec.warranty_months) != (line._delivery_date(), line._warranty_start()[0], line._delivery_warranty()[0])
