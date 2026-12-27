"""Bukti potong yang diterima dari pelanggan. PPh yang mereka potong baru dapat dikreditkan bila bukti potongnya ada,
jadi setiap potongan dicatat sejak uangnya masuk dan tetap terbuka sampai berkasnya diterima."""
from odoo import api, fields, models
from odoo.exceptions import UserError

PREPAID = {'pph21': '11510010', 'pph22': '11510020', 'pph23': '11510030'}


class TaxObject(models.Model):
    _inherit = 'clickerp.tax.object'

    prepaid_account_id = fields.Many2one('account.account', 'Akun PPh Dibayar Dimuka', company_dependent=True,
                                         help='Dipakai bila pelanggan memotong PPh ini dari pembayarannya. Kosong = akun bawaan perusahaan.')

    def _prepaid_account(self, company):
        """Akun kredit pajak: milik objeknya, lalu konfigurasi perusahaan, lalu akun standar bagan akun Indonesia."""
        self.ensure_one()
        own = self.with_company(company).prepaid_account_id or self.env['clickerp.tax.config']._get(company).sudo().withheld_account_id
        if own or self.kind not in PREPAID:
            return own
        return self.env['account.chart.template'].with_company(company).ref(f'l10n_id_{PREPAID[self.kind]}', raise_if_not_found=False) or own


class TaxConfig(models.Model):
    _inherit = 'clickerp.tax.config'

    withheld_account_id = fields.Many2one('account.account', 'Akun PPh Dibayar Dimuka', domain="[('company_ids', 'in', company_id)]",
                                          help='Untuk PPh yang dipotong pelanggan. Kosong = akun PPh dibayar dimuka bawaan bagan akun.')
    customer_tax_object_ids = fields.Many2many('clickerp.tax.object', string='PPh yang Biasa Dipotong Pelanggan', domain="[('kind', '!=', 'pph4a2')]",
                                               help='Dipakai untuk menjelaskan transfer yang kurang dari nilai fakturnya. Kosong = PPh 23 jasa dan PPh 22 pemungut. '
                                                    'Cukup satu objek per tarif.')

    def _customer_tax_objects(self):
        self.ensure_one()
        objects = self.sudo().customer_tax_object_ids
        if objects:
            return objects
        found = [self.env.ref(f'clickerp_l10n_id_tax.{name}', raise_if_not_found=False) for name in ('obj_pph23_jasa_teknik', 'obj_pph22_pemungut_barang')]
        return self.env['clickerp.tax.object'].browse([obj.id for obj in found if obj and obj.active])


class TaxWithheld(models.Model):
    _name = 'clickerp.tax.withheld'
    _description = 'Bukti Potong dari Pelanggan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char('Nomor Bukti Potong', copy=False, tracking=True, help='Nomor yang tertulis di bukti potong dari pelanggan.')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    partner_id = fields.Many2one('res.partner', 'Pelanggan', required=True, index=True, tracking=True)
    date = fields.Date('Tanggal Pembayaran', required=True, default=fields.Date.context_today)
    certificate_date = fields.Date('Tanggal Bukti Potong', copy=False)
    tax_object_id = fields.Many2one('clickerp.tax.object', 'Objek Pajak', required=True)
    kind = fields.Selection(related='tax_object_id.kind', store=True, string='Jenis Pajak')
    invoice_ids = fields.Many2many('account.move', string='Faktur', domain="[('move_type', '=', 'out_invoice'), ('state', '=', 'posted')]")
    base = fields.Monetary('DPP')
    amount = fields.Monetary('PPh Dipotong', required=True, tracking=True)
    move_id = fields.Many2one('account.move', 'Jurnal', readonly=True, copy=False, index='btree_not_null', help='Entri bank tempat PPh ini dibukukan.')
    file = fields.Binary('Berkas Bukti Potong', attachment=True, copy=False)
    filename = fields.Char(copy=False)
    cancelled = fields.Boolean(copy=False, readonly=True)
    state = fields.Selection([('waiting', 'Menunggu berkas'), ('received', 'Diterima'), ('cancel', 'Dibatalkan')], 'Status', compute='_compute_state',
                             store=True, tracking=True)
    days_waiting = fields.Integer('Menunggu (hari)', compute='_compute_days_waiting')

    _amount_positive = models.Constraint('CHECK(amount > 0)', 'PPh yang dipotong harus lebih dari nol.')

    @api.depends('file', 'cancelled')
    def _compute_state(self):
        for rec in self:
            rec.state = 'cancel' if rec.cancelled else 'received' if rec.file else 'waiting'

    @api.depends('date', 'state')
    def _compute_days_waiting(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.days_waiting = (today - rec.date).days if rec.state == 'waiting' and rec.date else 0

    @api.depends('name', 'partner_id', 'amount')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = rec.name or self.env._('PPh %(partner)s %(date)s', partner=rec.partner_id.name or '', date=rec.date or '')

    def _cancel(self, reason):
        for rec in self.filtered(lambda r: not r.cancelled):
            rec.cancelled = True
            rec.message_post(body=reason)

    def unlink(self):
        if any(rec.move_id and not rec.cancelled for rec in self):
            raise UserError(self.env._('Bukti potong ini berasal dari pencocokan bank. Batalkan pencocokannya bila memang salah.'))
        return super().unlink()
