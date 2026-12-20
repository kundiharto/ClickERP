from odoo import Command, api, fields, models
from odoo.exceptions import UserError

from .tax_object import KINDS


class TaxWithholding(models.Model):
    _name = 'clickerp.tax.withholding'
    _description = 'Bukti Potong PPh'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'

    name = fields.Char('Nomor Bukti Potong', default='/', copy=False, readonly=True, tracking=True,
                       help='Nomor internal berurutan, diberikan saat diterbitkan.')
    coretax_number = fields.Char('Nomor Bukti Potong Coretax', copy=False, tracking=True,
                                 help='Isi dengan nomor resmi dari Coretax/e-Bupot setelah bukti potong diterbitkan di sana.')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    state = fields.Selection([('draft', 'Draf'), ('issued', 'Diterbitkan'), ('cancel', 'Dibatalkan')], 'Status',
                             default='draft', required=True, copy=False, tracking=True)
    date = fields.Date('Tanggal', required=True, default=fields.Date.context_today)
    tax_month = fields.Integer('Masa Pajak (bulan)', compute='_compute_period', store=True)
    tax_year = fields.Integer('Tahun Pajak', compute='_compute_period', store=True)
    period_label = fields.Char('Masa Pajak', compute='_compute_period', store=True)
    partner_id = fields.Many2one('res.partner', 'Penerima Penghasilan (Dipotong)', required=True, index=True)
    partner_npwp = fields.Char('NPWP/NIK Penerima', compute='_compute_partner_snapshot', store=True, readonly=False)
    has_npwp = fields.Boolean('Penerima punya NPWP/NIK', compute='_compute_partner_snapshot', store=True, readonly=False)
    tax_object_id = fields.Many2one('clickerp.tax.object', 'Objek Pajak', required=True, index=True)
    kind = fields.Selection(related='tax_object_id.kind', store=True, string='Jenis Pajak')
    object_code = fields.Char(related='tax_object_id.code', string='Kode Objek')
    gross = fields.Monetary('Penghasilan Bruto', currency_field='currency_id')
    dpp = fields.Monetary('DPP', currency_field='currency_id', compute='_compute_amounts', store=True, readonly=False)
    rate = fields.Float('Tarif (%)', digits=(6, 4), compute='_compute_amounts', store=True, readonly=False)
    amount = fields.Monetary('PPh Dipotong', currency_field='currency_id', compute='_compute_amounts', store=True, readonly=False)
    higher_rate = fields.Boolean('Tarif tanpa NPWP', compute='_compute_amounts', store=True)
    move_id = fields.Many2one('account.move', 'Faktur/Tagihan Vendor', index=True, domain="[('move_type', '=', 'in_invoice')]")
    payment_state = fields.Selection(related='move_id.payment_state', string='Status Pembayaran Tagihan')
    payment_id = fields.Many2one('account.payment', 'Pembayaran Terkait', domain="[('payment_type', '=', 'outbound')]")
    tax_move_id = fields.Many2one('account.move', 'Jurnal Utang Pajak', readonly=True, copy=False)
    description = fields.Char('Uraian')

    _amount_positive = models.Constraint('CHECK(amount >= 0)', 'PPh yang dipotong tidak boleh negatif.')

    @api.depends('date')
    def _compute_period(self):
        for w in self:
            w.tax_month = w.date.month if w.date else 0
            w.tax_year = w.date.year if w.date else 0
            w.period_label = '%02d/%d' % (w.date.month, w.date.year) if w.date else ''

    @api.depends('partner_id', 'partner_id.vat', 'partner_id.clickerp_nik')
    def _compute_partner_snapshot(self):
        for w in self:
            p = w.partner_id.commercial_partner_id
            w.partner_npwp = p.clickerp_npwp or ''
            w.has_npwp = bool(p.clickerp_has_npwp)

    @api.depends('tax_object_id', 'gross', 'has_npwp')
    def _compute_amounts(self):
        for w in self:
            if not w.tax_object_id:
                w.dpp = w.rate = w.amount = 0.0
                w.higher_rate = False
                continue
            w.dpp, w.rate, w.amount = w.tax_object_id._compute_amounts(w.gross, w.has_npwp, w.currency_id)
            w.higher_rate = bool(not w.has_npwp and w.tax_object_id.rate_no_npwp and w.tax_object_id.rate_no_npwp != w.tax_object_id.rate)

    @api.model
    def _create_from_bill(self, bill, obj, gross):
        """Buat bukti potong dari tagihan vendor yang diposting, beserta jurnal utang pajak yang direkonsiliasi ke utang usaha."""
        company = bill.company_id
        partner = bill.commercial_partner_id
        wh = self.create({
            'company_id': company.id, 'partner_id': partner.id, 'tax_object_id': obj.id, 'move_id': bill.id, 'date': bill.date or bill.invoice_date,
            'gross': gross, 'description': bill.name or bill.ref or '',
        })
        if wh.amount:
            wh._post_tax_move()
        return wh

    def _post_tax_move(self):
        self.ensure_one()
        conf = self.env['clickerp.tax.config']._get(self.company_id)
        journal = conf._journal()
        credit_acc = self.tax_object_id.with_company(self.company_id).payable_account_id or conf._account('withholding_account_id')
        payable = self.move_id.line_ids.filtered(lambda l: l.account_id.account_type == 'liability_payable')[:1]
        if not payable:
            raise UserError(self.env._('Tagihan %s tidak punya baris utang usaha.', self.move_id.display_name))
        ref = self.env._('PPh %(k)s %(o)s atas %(b)s', k=dict(KINDS)[self.kind], o=self.tax_object_id.name,
                         b=self.move_id.display_name)
        tax_move = self.env['account.move'].create({
            'move_type': 'entry', 'journal_id': journal.id, 'company_id': self.company_id.id, 'date': self.move_id.date, 'ref': ref,
            'line_ids': [
                Command.create({'account_id': payable.account_id.id, 'partner_id': self.partner_id.id, 'debit': self.amount, 'credit': 0.0, 'name': ref}),
                Command.create({'account_id': credit_acc.id, 'partner_id': self.partner_id.id, 'debit': 0.0, 'credit': self.amount, 'name': ref}),
            ]})
        tax_move.action_post()
        self.tax_move_id = tax_move
        (payable + tax_move.line_ids.filtered(lambda l: l.account_id == payable.account_id)).reconcile()

    def action_issue(self):
        for w in self:
            if w.state != 'draft':
                continue
            if not w.amount and w.rate:
                raise UserError(self.env._('Nilai PPh nol; periksa DPP.'))
            vals = {'state': 'issued'}
            if w.name in (False, '/'):
                vals['name'] = self.env['ir.sequence'].with_company(w.company_id).next_by_code('clickerp.tax.withholding', sequence_date=w.date) or '/'
            w.write(vals)
        return True

    def action_cancel(self):
        for w in self:
            if w.state == 'cancel':
                continue
            if w.tax_move_id and w.tax_move_id.state == 'posted':
                w.tax_move_id.line_ids.remove_move_reconcile()
                w.tax_move_id.button_draft()
                w.tax_move_id.button_cancel()
            w.state = 'cancel'
        return True

    def action_print(self):
        return self.env.ref('clickerp_l10n_id_tax.action_report_withholding').report_action(self)

    def unlink(self):
        if any(w.state != 'draft' or w.tax_move_id for w in self):
            raise UserError(self.env._('Hanya bukti potong draf tanpa jurnal yang boleh dihapus; batalkan saja yang lain.'))
        return super().unlink()
