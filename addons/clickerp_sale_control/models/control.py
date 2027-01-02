"""Pengaturan Kendali Penjualan: penyetuju yang ditunjuk dan standar pembayaran umum. Satu per perusahaan."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import float_compare

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS

APPROVER = 'clickerp_sale_control.group_terms_approver'
ADMIN = 'base.group_system'
STANDARD_FIELDS = {'property_payment_term_id', 'sale_dp_own', 'sale_dp_standard'}

WRITE_DENIED_MODELS.update({'clickerp.sale.control', 'clickerp.sale.exception', 'clickerp.sale.exception.line'})
WRITE_DENIED_FIELDS.setdefault('res.partner', set()).update(STANDARD_FIELDS)
for _model in ('product.template', 'product.product'):
    WRITE_DENIED_FIELDS.setdefault(_model, set()).update({'sale_moq', 'sale_price_floor', 'price_valid_until'})


class SaleControl(models.Model):
    _name = 'clickerp.sale.control'
    _description = 'Kendali Penjualan'
    _inherit = ['mail.thread']
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    approver_ids = fields.Many2many('res.users', string='Penyetuju', compute='_compute_approver_ids', inverse='_inverse_approver_ids',
                                    domain="[('share', '=', False)]",
                                    help='Pengguna yang boleh memutuskan termin, DP, dan pesanan di bawah minimum, serta mengubah standar pembayaran pelanggan. '
                                         'Cukup satu yang menyetujui. Pengajuan seorang penyetuju diputuskan atasannya; yang tidak punya atasan penyetuju memutuskan sendiri.')
    payment_term_id = fields.Many2one('account.payment.term', 'Termin Standar', tracking=True, ondelete='restrict',
                                      help='Dipakai untuk pelanggan yang belum punya termin sendiri. Selama kosong, termin dan DP pelanggan tersebut belum diperiksa. '
                                           'Untuk penjualan tunai, pilih termin pembayaran langsung.')
    dp_percent = fields.Float('DP Standar', tracking=True, help='Uang muka paling kecil tanpa persetujuan. 0% berarti DP tidak diwajibkan.')
    overdue_hold = fields.Boolean('Tahan Penawaran Pelanggan yang Menunggak', tracking=True,
                                  help='Mati: tunggakan hanya terlihat oleh penyetuju. Menyala: penawaran untuk pelanggan yang menunggak melewati batas di bawah '
                                       'perlu disetujui dulu. Penahannya lepas sendiri begitu tunggakannya dibayar.')
    overdue_days = fields.Integer('Menunggak Lebih dari (hari)', default=30, tracking=True, help='Dihitung dari tanggal jatuh tempo tiap tagihan.')
    overdue_amount = fields.Monetary('Dan Nilainya Lebih dari', tracking=True, help='Jumlah tagihan yang lewat batas hari itu, setelah dikurangi pembayaran yang belum dipasangkan. 0 = berapa pun.')
    currency_id = fields.Many2one(related='company_id.currency_id')
    can_edit_approvers = fields.Boolean(compute='_compute_can_edit')
    can_edit_standard = fields.Boolean(compute='_compute_can_edit')

    _company_unique = models.Constraint('unique(company_id)', 'Perusahaan ini sudah punya pengaturan Kendali Penjualan.')
    _dp_range = models.Constraint('CHECK(dp_percent >= 0 AND dp_percent <= 1)', 'DP Standar harus antara 0% dan 100%.')

    _overdue_range = models.Constraint('CHECK(overdue_days >= 0 AND overdue_amount >= 0)', 'Batas tunggakan tidak boleh negatif.')

    @api.depends('company_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Kendali Penjualan %s', rec.company_id.name or '')

    @api.depends_context('uid')
    def _compute_can_edit(self):
        admin, approver = self.env.user.has_group(ADMIN), self.env.user.has_group(APPROVER)
        for rec in self:
            rec.can_edit_approvers = admin
            rec.can_edit_standard = admin or approver

    # Grup adalah satu-satunya sumber; daftar ini hanya cara mudah mengisinya. Penyetuju bertugas di perusahaan yang boleh ia buka.
    def _compute_approver_ids(self):
        users = self.env.ref(APPROVER).sudo().user_ids.filtered(lambda u: u.active and not u.share)
        for rec in self:
            rec.approver_ids = users.filtered(lambda u: rec.company_id in u.company_ids)

    def _inverse_approver_ids(self):
        if not self.env.su and not self.env.user.has_group(ADMIN):
            raise AccessError(self.env._('Hanya Administrator yang dapat menunjuk penyetuju.'))
        group = self.env.ref(APPROVER).sudo()
        for rec in self:
            chosen = rec.approver_ids
            wrong = chosen.filtered(lambda u: u.share or rec.company_id not in u.company_ids)
            if wrong:
                raise ValidationError(self.env._('%s tidak punya akses ke perusahaan ini, jadi tidak dapat menjadi penyetuju.', ', '.join(wrong.mapped('name'))))
            current = group.user_ids.filtered(lambda u: u.active and not u.share and rec.company_id in u.company_ids)
            group.write({'user_ids': [(3, u.id) for u in current - chosen] + [(4, u.id) for u in chosen - current]})
            rec.sudo().message_post(body=self.env._('Penyetuju: %s', ', '.join(chosen.mapped('name')) or '-'))
        self.invalidate_recordset(['approver_ids'])

    def write(self, vals):
        if {'payment_term_id', 'dp_percent', 'overdue_hold', 'overdue_days', 'overdue_amount', 'price_expiry', 'price_days'} & set(vals) and not (self.env.su or self.env.user.has_group(ADMIN) or self.env.user.has_group(APPROVER)):
            raise AccessError(self.env._('Standar pembayaran hanya dapat diubah oleh penyetuju yang ditunjuk atau Administrator.'))
        return super().write(vals)

    @api.model
    def _for(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1)

    @api.model
    def action_open_current(self):
        record = self._for(self.env.company) or self.sudo().create({'company_id': self.env.company.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kendali Penjualan'), 'res_model': self._name, 'res_id': record.id,
                'view_mode': 'form', 'views': [(False, 'form')]}

    # ------------------------------------------------------------------ menilai risiko
    @api.model
    def _term_days(self, term):
        """Hari terlama sampai lunas, dihitung sama dengan mesin harga."""
        return self.env['pi.pricing.service']._top_days(term.sudo())

    @api.model
    def _term_upfront(self, term):
        """Bagian (0–1) yang harus dibayar di muka menurut terminnya, misalnya “30% sekarang, sisanya 60 hari”."""
        lines = term.sudo().line_ids
        if not lines or not self._term_days(term):
            return 1.0   # tunai penuh
        now = lines.filtered(lambda l: l.value == 'percent' and l.delay_type == 'days_after' and not l.nb_days)
        return min(sum(now.mapped('value_amount')) / 100, 1.0)

    @api.model
    def _term_asked(self, term):
        """Bagian (0–1) yang diminta sebagai uang muka. Termin tunai penuh bukan uang muka."""
        return self._term_upfront(term) if term and self._term_days(term) else 0.0

    @api.model
    def _term_guard(self, term, down_payment):
        """(bagian yang seharusnya lunas sebelum barang berangkat, bagian yang pengirimannya selalu ditahan sampai lunas). Di sini hanya uang mukanya."""
        return down_payment, 0.0

    @api.model
    def _guard_weaker(self, now, limit):
        return any(float_compare(a, b, precision_digits=4) < 0 for a, b in zip(now, limit))

    @api.model
    def _overdue(self, partner, company):
        """Tunggakan pelanggan yang melewati batas, dalam mata uang perusahaan; 0 bila penahannya mati atau belum melewati batas."""
        control = self._for(company)
        if not control.overdue_hold or not partner:
            return 0.0
        base = [('partner_id', 'child_of', partner.commercial_partner_id.id), ('company_id', '=', company.id), ('parent_state', '=', 'posted'),
                ('account_id.account_type', '=', 'asset_receivable'), ('reconciled', '=', False)]
        Line, limit = self.env['account.move.line'].sudo(), fields.Date.context_today(self) - timedelta(days=control.overdue_days)
        total = lambda extra: Line._read_group(base + extra, [], ['amount_residual:sum'])[0][0] or 0.0
        late = total([('amount_residual', '>', 0), ('date_maturity', '<', limit)])
        amount = late and late + total([('amount_residual', '<', 0)])   # pembayaran yang belum dipasangkan sudah berarti uangnya masuk
        return amount if company.currency_id.compare_amounts(amount, control.overdue_amount) > 0 else 0.0

    @api.model
    def _standard(self, partner, company):
        """Standar pembayaran pelanggan: {'term', 'days', 'dp', 'source'}; None bila belum ada pembanding."""
        control = self._for(company)
        owner = partner.commercial_partner_id.sudo().with_company(company)
        own_term = owner.property_payment_term_id
        term = own_term or control.payment_term_id
        if not term:
            return None
        days = self._term_days(term)
        dp = owner.sale_dp_standard if owner.sale_dp_own else control.dp_percent
        dp = max(dp, self._term_asked(term))     # DP yang sudah tertulis di termin standarnya ikut menjadi syarat
        return {'term': term, 'days': days, 'dp': dp, 'guard': self._term_guard(term, dp), 'source': 'customer' if own_term else 'company'}
