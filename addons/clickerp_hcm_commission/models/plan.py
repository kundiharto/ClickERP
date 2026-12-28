from decimal import Decimal

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

KINDS = [('sales', 'Semua penjualan'), ('hunter', 'Hunter: pelanggan baru'), ('farmer', 'Farmer: pelanggan lama'), ('support', 'Dukungan teknis')]
BASES = [('cash', 'Uang yang sudah diterima'), ('margin', 'Margin dari faktur yang sudah dibayar')]


class HcmCommissionPlan(models.Model):
    _name = 'hcm.commission.plan'
    _description = 'Skema Komisi'
    _inherit = ['mail.thread']
    _order = 'date_from desc, name'

    name = fields.Char('Nama', required=True, tracking=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    kind = fields.Selection(KINDS, 'Untuk Penjualan', default='sales', required=True, tracking=True)
    basis = fields.Selection(BASES, 'Dihitung dari', default='cash', required=True, tracking=True)
    date_from = fields.Date('Berlaku Mulai', required=True, default=lambda s: fields.Date.context_today(s).replace(day=1), tracking=True)
    date_to = fields.Date('Sampai', tracking=True)
    employee_ids = fields.Many2many('hr.employee', 'hcm_commission_plan_employee_rel', string='Karyawan', tracking=True)
    job_ids = fields.Many2many('hr.job', 'hcm_commission_plan_job_rel', string='Jabatan', tracking=True, help='Berlaku bagi semua yang berjabatan ini, termasuk karyawan baru.')
    tier_mode = fields.Selection([('progressive', 'Tiap bagian memakai tarif tingkatnya'), ('flat', 'Seluruhnya memakai tarif tingkat yang tercapai')], 'Cara Bertingkat', default='progressive', required=True, tracking=True)
    tier_ids = fields.One2many('hcm.commission.tier', 'plan_id', 'Tarif', copy=True)
    prorate = fields.Boolean('Batas Tingkat Mengikuti Hari Kerja', default=True, tracking=True, help='Bagi yang masuk atau keluar di tengah bulan, batas tingkatnya dikecilkan sebanding harinya.')
    locked_count = fields.Integer(compute='_compute_locked_count')

    _dates = models.Constraint('CHECK(date_to IS NULL OR date_to >= date_from)', 'Tanggal akhir tidak boleh sebelum tanggal mulai.')

    def _compute_locked_count(self):
        counts = dict(self.env['hcm.commission.entry'].sudo()._read_group([('plan_id', 'in', self.ids), ('period_id.state', '=', 'locked')], ['plan_id'], ['__count']))
        for plan in self:
            plan.locked_count = counts.get(plan, 0)

    @api.constrains('tier_ids', 'employee_ids', 'job_ids')
    def _check_content(self):
        for plan in self:
            if not plan.tier_ids:
                raise ValidationError(self.env._('Isi sedikitnya satu tarif.'))
            if min(plan.tier_ids.mapped('amount_from')) != 0:
                raise ValidationError(self.env._('Tingkat pertama harus mulai dari 0.'))
            if not (plan.employee_ids or plan.job_ids):
                raise ValidationError(self.env._('Pilih karyawan atau jabatan yang memakai skema ini.'))

    def write(self, vals):
        """Skema yang sudah dipakai membayar tidak diubah diam-diam: yang terkunci menyimpan salinan aturannya, dan perubahannya dimulai lewat skema baru."""
        if {'kind', 'basis', 'date_from', 'tier_mode', 'tier_ids', 'prorate', 'company_id'} & set(vals) and self.filtered('locked_count'):
            raise UserError(self.env._('Skema ini sudah dipakai di komisi yang terkunci. Isi tanggal akhirnya, lalu buat skema baru dari salinannya.'))
        return super().write(vals)

    def _names(self, employee):
        return employee in self.employee_ids or bool(employee.job_id) and employee.job_id in self.job_ids

    def _covers(self, employee, day, is_new):
        self.ensure_one()
        return (self.date_from <= day and (not self.date_to or day <= self.date_to) and self._names(employee)
                and (self.kind in ('sales', 'support') or (self.kind == 'hunter') == is_new))

    def _pick(self, employee, day, is_new):
        """Satu faktur memakai satu skema per orang: yang menyebut orangnya didahulukan, lalu yang khusus pelanggan baru atau lama."""
        rows = self.filtered(lambda p: p._covers(employee, day, is_new))
        return rows.sorted(lambda p: (employee not in p.employee_ids, p.kind in ('sales', 'support'), -p.date_from.toordinal(), p.id))[:1]

    def _commission(self, total, factor=Decimal(1)):
        """Komisi untuk jumlah dasar sebesar `total`; `factor` mengecilkan batas tingkat."""
        self.ensure_one()
        tiers = sorted((Decimal(str(t.amount_from)) * factor, Decimal(str(t.rate)) / 100) for t in self.tier_ids)
        if self.tier_mode == 'flat':
            return total * next((rate for start, rate in reversed(tiers) if total >= start), tiers[0][1])
        paid = Decimal(0)
        for index, (start, rate) in enumerate(tiers):
            end = tiers[index + 1][0] if index + 1 < len(tiers) else None
            paid += max((min(total, end) if end is not None else total) - start, Decimal(0)) * rate
        return paid

    def _snapshot(self):
        self.ensure_one()
        text = fields.Date.to_string
        return {'name': self.name, 'kind': self.kind, 'basis': self.basis, 'from': text(self.date_from), 'to': text(self.date_to) or '', 'mode': self.tier_mode, 'prorate': self.prorate,
                'tiers': [[t.amount_from, t.rate] for t in self.tier_ids.sorted('amount_from')]}


class HcmCommissionTier(models.Model):
    _name = 'hcm.commission.tier'
    _description = 'Tarif Komisi'
    _order = 'amount_from'

    plan_id = fields.Many2one('hcm.commission.plan', required=True, ondelete='cascade', index=True)
    currency_id = fields.Many2one(related='plan_id.currency_id')
    amount_from = fields.Monetary('Mulai dari (sebulan)', default=0)
    rate = fields.Float('Tarif (%)', digits=(6, 3), required=True)

    _numbers = models.Constraint('CHECK(amount_from >= 0 AND rate >= 0 AND rate <= 100)', 'Tarif antara 0 dan 100 persen, dan batasnya tidak negatif.')
    _once = models.Constraint('unique(plan_id, amount_from)', 'Batas tingkat yang sama sudah ada.')
