"""Bukti potong yang diterima dari pelanggan. PPh yang mereka potong baru dapat dikreditkan bila bukti potongnya ada,
jadi setiap potongan dicatat sejak uangnya masuk dan tetap terbuka sampai berkasnya diterima."""
from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import format_date, formatLang

ASK = 'clickerp_l10n_id_tax.activity_ask_withheld'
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
    withheld_remind_days = fields.Integer('Ingatkan Bukti Potong Setelah (hari)', default=30,
                                          help='Bukti potong dari pelanggan yang ditunggu lebih lama dari ini muncul di Insights, dan salesperson pelanggannya '
                                               'mendapat aktivitas untuk memintanya. 0 = tidak diingatkan.')
    customer_tax_object_ids = fields.Many2many('clickerp.tax.object', string='PPh yang Biasa Dipotong Pelanggan', domain="[('kind', '!=', 'pph4a2')]",
                                               help='Dipakai untuk menjelaskan transfer yang kurang dari nilai fakturnya. Kosong = PPh 23 jasa dan PPh 22 pemungut. '
                                                    'Cukup satu objek per tarif.')

    @api.constrains('withheld_remind_days')
    def _check_withheld_remind_days(self):
        if any(conf.withheld_remind_days < 0 for conf in self):
            raise ValidationError(self.env._('Jarak pengingat bukti potong tidak boleh negatif.'))

    @api.model
    def _withheld_remind_days(self, company=None):
        conf = self.sudo().search([('company_id', '=', (company or self.env.company).id)], limit=1)
        return conf.withheld_remind_days if conf else 30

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

    # ------------------------------------------------------------------ diminta ke pelanggan
    @api.model
    def _late_domain(self, company=None):
        """Bukti potong yang ditunggu lebih lama dari batas perusahaan; None bila pengingatnya dimatikan."""
        company = company or self.env.company
        days = self.env['clickerp.tax.config']._withheld_remind_days(company)
        if not days:
            return None
        return [('state', '=', 'waiting'), ('company_id', '=', company.id), ('date', '<', fields.Date.context_today(self) - timedelta(days=days))]

    @api.model
    def _cron_ask_salesperson(self):
        """Satu aktivitas per pelanggan untuk salesperson-nya, dipasang di kontak supaya dapat dibuka tanpa hak akuntansi."""
        for company in self.env['res.company'].sudo().search([]):
            domain = self.sudo()._late_domain(company)
            for owner, slips in self.sudo().search(domain).grouped(lambda s: s.partner_id.commercial_partner_id).items() if domain else ():
                user = (slips.partner_id.user_id | owner.user_id | slips.invoice_ids.invoice_user_id).filtered(lambda u: u.active and not u.share)[:1]
                if not user or owner.activity_search([ASK]):
                    continue
                rows = Markup('').join(Markup('<li>%s</li>') % ' · '.join(filter(None, [
                    ', '.join(slip.invoice_ids.mapped('name')), format_date(self.env, slip.date), formatLang(self.env, slip.amount, currency_obj=slip.currency_id)])) for slip in slips)
                # Tanpa email: aktivitasnya sudah tampil di layar salesperson.
                owner.with_context(mail_activity_quick_update=True).activity_schedule(
                    ASK, user_id=user.id, summary=self.env._('Minta bukti potong PPh (%s)', len(slips)),
                    note=self.env._('Pelanggan ini memotong PPh, tetapi bukti potongnya belum kita terima. Minta berkasnya, lalu teruskan ke bagian keuangan.') + Markup('<ul>%s</ul>') % rows)

    def _close_asks(self):
        """Aktivitasnya hilang sendiri begitu tidak ada lagi yang ditunggu dari pelanggan itu."""
        for owner in self.sudo().partner_id.commercial_partner_id:
            if not self.sudo().search_count([('state', '=', 'waiting'), ('partner_id', 'child_of', owner.id)], limit=1):
                owner.activity_unlink([ASK])

    def write(self, vals):
        result = super().write(vals)
        if {'file', 'cancelled'} & set(vals):
            self._close_asks()
        return result

    def _cancel(self, reason):
        for rec in self.filtered(lambda r: not r.cancelled):
            rec.cancelled = True
            rec.message_post(body=reason)

    def unlink(self):
        if any(rec.move_id and not rec.cancelled for rec in self):
            raise UserError(self.env._('Bukti potong ini berasal dari pencocokan bank. Batalkan pencocokannya bila memang salah.'))
        return super().unlink()
