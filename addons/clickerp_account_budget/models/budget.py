from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class ClickerpBudget(models.Model):
    _name = 'clickerp.budget'
    _description = 'Anggaran Analitik'
    _inherit = ['mail.thread']
    _order = 'date_from desc, id desc'

    name = fields.Char('Nama Anggaran', required=True, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date_from = fields.Date('Mulai', required=True, tracking=True, default=lambda s: s._fiscal_year()['date_from'])
    date_to = fields.Date('Selesai', required=True, tracking=True, default=lambda s: s._fiscal_year()['date_to'])
    budget_type = fields.Selection([('expense', 'Beban'), ('revenue', 'Pendapatan'), ('both', 'Keduanya')], 'Tipe Anggaran', required=True, default='expense')
    state = fields.Selection([('draft', 'Draf'), ('confirmed', 'Buka'), ('revised', 'Direvisi'), ('canceled', 'Dibatalkan')], 'Status',
                             default='draft', required=True, tracking=True, copy=False)
    line_ids = fields.One2many('clickerp.budget.line', 'budget_id', 'Baris Anggaran', copy=True)
    revision_of_id = fields.Many2one('clickerp.budget', 'Revisi dari', copy=False, readonly=True)
    revised_by_id = fields.Many2one('clickerp.budget', 'Digantikan oleh', copy=False, readonly=True)
    budget_amount = fields.Monetary('Dianggarkan', compute='_compute_totals', currency_field='currency_id')
    achieved_amount = fields.Monetary('Tercapai', compute='_compute_totals', currency_field='currency_id')
    committed_amount = fields.Monetary('Berkomitmen', compute='_compute_totals', currency_field='currency_id')
    theoretical_amount = fields.Monetary('Teoritis', compute='_compute_totals', currency_field='currency_id')

    @api.model
    def _fiscal_year(self):
        return self.env.company.compute_fiscalyear_dates(fields.Date.context_today(self))

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for b in self:
            if b.date_to < b.date_from:
                raise ValidationError('Tanggal selesai tidak boleh sebelum tanggal mulai.')

    @api.depends('line_ids.budget_amount', 'line_ids.achieved_amount', 'line_ids.committed_amount', 'line_ids.theoretical_amount')
    def _compute_totals(self):
        for b in self:
            b.budget_amount = sum(b.line_ids.mapped('budget_amount'))
            b.achieved_amount = sum(b.line_ids.mapped('achieved_amount'))
            b.committed_amount = sum(b.line_ids.mapped('committed_amount'))
            b.theoretical_amount = sum(b.line_ids.mapped('theoretical_amount'))

    # ------------------------------------------------------------------ alur status
    def action_budget_confirm(self):
        for b in self:
            if b.state != 'draft':
                raise UserError('Hanya anggaran berstatus Draf yang bisa dibuka.')
            if not b.line_ids:
                raise UserError('Tambahkan minimal satu baris anggaran sebelum membuka.')
            b.state = 'confirmed'

    def action_budget_draft(self):
        self.filtered(lambda b: b.state in ('confirmed', 'canceled')).write({'state': 'draft'})

    def action_budget_cancel(self):
        self.filtered(lambda b: b.state in ('draft', 'confirmed')).write({'state': 'canceled'})

    def action_budget_revise(self):
        """Revisi: anggaran lama menjadi 'Direvisi' (arsip), salinan Draf dibuat untuk diubah."""
        self.ensure_one()
        if self.state != 'confirmed':
            raise UserError('Hanya anggaran berstatus Buka yang bisa direvisi.')
        new = self.copy({'name': self.name, 'revision_of_id': self.id})
        self.write({'state': 'revised', 'revised_by_id': new.id})
        self.message_post(body=f'Direvisi → <b>{new.name}</b> (Draf).')
        return {'type': 'ir.actions.act_window', 'res_model': 'clickerp.budget', 'res_id': new.id, 'views': [[False, 'form']]}

    def action_open_generate(self):
        return {'type': 'ir.actions.act_window', 'name': 'Hasilkan Anggaran Periodik', 'res_model': 'clickerp.budget.generate', 'view_mode': 'form',
                'target': 'new', 'context': {'default_budget_id': self.id}}

    def unlink(self):
        if any(b.state in ('confirmed', 'revised') for b in self):
            raise UserError('Anggaran berstatus Buka atau Direvisi tidak bisa dihapus; batalkan dahulu.')
        return super().unlink()


class ClickerpBudgetLine(models.Model):
    _name = 'clickerp.budget.line'
    _description = 'Baris Anggaran Analitik'
    _order = 'budget_id, id'

    budget_id = fields.Many2one('clickerp.budget', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='budget_id.company_id', store=True)
    currency_id = fields.Many2one(related='budget_id.currency_id')
    state = fields.Selection(related='budget_id.state', store=True)
    budget_type = fields.Selection(related='budget_id.budget_type', store=True)
    date_from = fields.Date(related='budget_id.date_from', store=True)
    date_to = fields.Date(related='budget_id.date_to', store=True)
    account_id = fields.Many2one('account.analytic.account', 'Akun Analitik', required=True, domain="[('company_id', 'in', (False, company_id))]")
    budget_amount = fields.Monetary('Dianggarkan', required=True, currency_field='currency_id')
    achieved_amount = fields.Monetary('Tercapai', compute='_compute_amounts', currency_field='currency_id')
    committed_amount = fields.Monetary('Berkomitmen', compute='_compute_amounts', currency_field='currency_id')
    theoretical_amount = fields.Monetary('Teoritis', compute='_compute_amounts', currency_field='currency_id',
                                         help='Bagian anggaran yang seharusnya sudah terpakai pada hari ini (proporsional waktu).')
    achieved_percentage = fields.Float('Pencapaian (%)', compute='_compute_amounts')

    def _achieved_domain(self):
        self.ensure_one()
        col = self.account_id.root_plan_id._column_name()
        return [(col, '=', self.account_id.id), ('date', '>=', self.date_from), ('date', '<=', self.date_to), ('company_id', '=', self.company_id.id)]

    def _achieved_value(self):
        self.ensure_one()
        lines = self.env['account.analytic.line'].search(self._achieved_domain())
        amounts = lines.mapped('amount')
        if self.budget_type == 'expense':
            return -sum(a for a in amounts if a < 0) + 0.0
        if self.budget_type == 'revenue':
            return sum(a for a in amounts if a > 0)
        return sum(amounts)

    def _committed_value(self):
        """Komitmen = pesanan pembelian terkonfirmasi yang belum ditagih (jika modul pembelian terpasang)."""
        self.ensure_one()
        if self.budget_type == 'revenue' or 'purchase.order.line' not in self.env:
            return 0.0
        Pol = self.env['purchase.order.line']
        if 'analytic_distribution' not in Pol._fields:
            return 0.0
        total = 0.0
        pols = Pol.search([('order_id.state', 'in', ('purchase', 'done')), ('order_id.date_order', '>=', self.date_from),
                           ('order_id.date_order', '<=', fields.Datetime.to_datetime(self.date_to) + relativedelta(days=1)),
                           ('analytic_distribution', '!=', False), ('company_id', '=', self.company_id.id)])
        for pol in pols:
            pct = (pol.analytic_distribution or {}).get(str(self.account_id.id))
            if not pct:
                continue
            qty_open = max(pol.product_qty - pol.qty_invoiced, 0.0)
            total += qty_open * pol.price_unit * (pct / 100.0)
        return total

    @api.depends('budget_amount', 'account_id', 'date_from', 'date_to', 'budget_type')
    def _compute_amounts(self):
        today = fields.Date.context_today(self)
        for l in self:
            ach = l._achieved_value() if l.id or l.account_id else 0.0
            l.achieved_amount = ach
            l.committed_amount = l._committed_value() if l.id else 0.0
            span = (l.date_to - l.date_from).days + 1 if l.date_from and l.date_to else 0
            if not span:
                l.theoretical_amount = 0.0
            else:
                elapsed = min(max((today - l.date_from).days + 1, 0), span)
                l.theoretical_amount = l.budget_amount * elapsed / span
            l.achieved_percentage = (ach / l.budget_amount * 100.0) if l.budget_amount else 0.0

    @api.constrains('budget_amount')
    def _check_amount(self):
        if any(l.budget_amount < 0 for l in self):
            raise ValidationError('Jumlah anggaran tidak boleh negatif.')

    _account_unique = models.Constraint('unique(budget_id, account_id)', 'Akun analitik yang sama sudah ada pada anggaran ini.')


class ClickerpBudgetGenerate(models.TransientModel):
    _name = 'clickerp.budget.generate'
    _description = 'Hasilkan anggaran per periode'

    budget_id = fields.Many2one('clickerp.budget', 'Anggaran Dasar', required=True)
    periodicity = fields.Selection([('month', 'Bulanan'), ('quarter', 'Kuartalan'), ('year', 'Tahunan')], 'Periode', required=True, default='month')
    name_prefix = fields.Char('Awalan Nama')

    def action_generate(self):
        self.ensure_one()
        base = self.budget_id
        step = {'month': relativedelta(months=1), 'quarter': relativedelta(months=3), 'year': relativedelta(years=1)}[self.periodicity]
        starts, cur = [], base.date_from
        while cur <= base.date_to:
            starts.append(cur)
            cur += step
        created = self.env['clickerp.budget']
        for i, s in enumerate(starts):
            end = min(s + step - relativedelta(days=1), base.date_to)
            ratio = ((end - s).days + 1) / ((base.date_to - base.date_from).days + 1)
            created |= base.copy({'name': f'{self.name_prefix or base.name} {s:%Y-%m}', 'date_from': s, 'date_to': end,
                                  'line_ids': [(0, 0, {'account_id': l.account_id.id, 'budget_amount': round(l.budget_amount * ratio, 2)}) for l in base.line_ids]})
        return {'type': 'ir.actions.act_window', 'name': 'Anggaran Hasil Generate', 'res_model': 'clickerp.budget', 'view_mode': 'list,form',
                'domain': [('id', 'in', created.ids)]}
