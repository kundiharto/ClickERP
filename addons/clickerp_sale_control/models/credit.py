"""Batas kredit pelanggan. Batas dan hitungan piutangnya memakai kolom bawaan di kontak; di sini hanya ditentukan apa yang terjadi bila terlampaui."""
from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import float_compare
from odoo.tools.misc import formatLang

from .control import ADMIN, APPROVER

FINANCE = 'account.group_account_manager'
LIMIT_FIELDS = {'credit_limit', 'use_partner_credit_limit'}
CREDIT_FIELDS = {'credit_mode', 'credit_hold', 'credit_default'}


class SaleControl(models.Model):
    _inherit = 'clickerp.sale.control'

    credit_mode = fields.Selection([('off', 'Tidak diperiksa'), ('warn', 'Beri peringatan'), ('hold', 'Tahan sampai disetujui')], 'Bila Melewati Batas Kredit',
                                   compute='_compute_credit_mode', inverse='_inverse_credit_mode',
                                   help='Yang dihitung: piutang yang belum dibayar, pesanan yang belum ditagih, dan bagian penawaran ini yang tidak dibayar di muka.')
    credit_hold = fields.Boolean(readonly=True, copy=False)
    credit_default = fields.Monetary('Batas Kredit Umum', compute='_compute_credit_default', inverse='_inverse_credit_default',
                                     help='Untuk pelanggan yang belum punya batas sendiri. 0 = tidak dibatasi. Batas khusus diisi di kontak pelanggan, tab Penagihan.')

    @api.depends('company_id.account_use_credit_limit', 'credit_hold')
    def _compute_credit_mode(self):
        for rec in self:
            rec.credit_mode = 'off' if not rec.company_id.sudo().account_use_credit_limit else 'hold' if rec.credit_hold else 'warn'

    def _inverse_credit_mode(self):
        labels = dict(self._fields['credit_mode']._description_selection(self.env))
        for rec in self:
            mode, company = rec.credit_mode, rec.company_id.sudo()
            old = 'off' if not company.account_use_credit_limit else 'hold' if rec._origin.credit_hold else 'warn'
            rec.sudo().credit_hold = mode == 'hold'
            company.account_use_credit_limit = mode != 'off'
            if mode != old:
                rec.sudo().message_post(body=self.env._('Batas kredit: %(a)s → %(b)s', a=labels[old], b=labels[mode]), author_id=self.env.user.partner_id.id)

    @api.depends('company_id')
    def _compute_credit_default(self):
        for rec in self:
            rec.credit_default = rec.company_id.sudo().account_credit_limit

    def _inverse_credit_default(self):
        for rec in self:
            company, value = rec.company_id.sudo(), rec.credit_default
            money = lambda amount: formatLang(self.env, amount, currency_obj=company.currency_id)
            if company.currency_id.compare_amounts(company.account_credit_limit, value):
                body = self.env._('Batas kredit umum: %(a)s → %(b)s', a=money(company.account_credit_limit), b=money(value))
                company.account_credit_limit = value
                rec.sudo().message_post(body=body, author_id=self.env.user.partner_id.id)

    def write(self, vals):
        if CREDIT_FIELDS & set(vals) and not (self.env.su or self.env.user.has_group(ADMIN) or self.env.user.has_group(APPROVER)):
            raise AccessError(self.env._('Batas kredit hanya dapat diatur oleh penyetuju yang ditunjuk atau Administrator.'))
        return super().write(vals)

    # ------------------------------------------------------------------ menilai
    @api.model
    def _credit_position(self, order):
        """(batas, terpakai termasuk penawaran ini) dalam mata uang perusahaan; (0, 0) bila pelanggannya tidak dibatasi."""
        company = order.company_id or self.env.company
        owner = order.partner_id.commercial_partner_id._origin.sudo().with_company(company)
        if not owner.credit_limit:
            return 0.0, 0.0
        owner.invalidate_recordset(['credit', 'credit_to_invoice'])     # hitungan bawaannya tidak ikut segar setelah ada pembayaran
        added = 0.0 if order.state == 'sale' else self._credit_added(order)      # pesanan yang sudah dikonfirmasi ikut di hitungan bawaan
        return owner.credit_limit, owner.credit + owner.credit_to_invoice + added

    @api.model
    def _credit_upfront(self, order):
        """Bagian yang diminta di muka. Termin tunai tidak dihitung: tanpa uang muka, fakturnya tetap piutang sampai dibayar."""
        term = order.payment_term_id
        return max(order.prepayment_percent, self._term_upfront(term) if term and self._term_days(term) else 0.0)

    @api.model
    def _credit_added(self, order):
        company = order.company_id or self.env.company
        return company.currency_id.round(order.amount_total * (1 - self._credit_upfront(order)) / (order.currency_rate or 1.0))

    @api.model
    def _over_credit(self, order):
        """Penawaran ini menambah piutang sampai melewati batas, dan pilihannya menahan."""
        company = order.company_id or self.env.company
        if not (order.partner_id and company.sudo().account_use_credit_limit and self._for(company).credit_hold) or (order.state != 'sale' and self._credit_upfront(order) >= 1):
            return False
        limit, used = self._credit_position(order)
        return bool(limit) and company.currency_id.compare_amounts(used, limit) > 0


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    @api.depends_context('uid')
    def _compute_partner_credit_warning(self):
        """Nilai piutangnya hanya untuk penyetuju dan Keuangan. Bila penawarannya memang ditahan, pesannya sudah ada di pemberitahuan persetujuan."""
        super()._compute_partner_credit_warning()
        allowed = self.env.user.has_group(APPROVER) or self.env.user.has_group('account.group_account_invoice') or self.env.user.has_group('account.group_account_readonly')
        for order in self.filtered('partner_credit_warning'):
            if self.env['clickerp.sale.control']._for(order.company_id).credit_hold:
                order.partner_credit_warning = ''
            elif not allowed:
                order.partner_credit_warning = self.env._('Pelanggan ini melewati batas kreditnya. Hubungi Keuangan sebelum menjanjikan pengiriman.')


    def _confirmed_state(self):
        return {**super()._confirmed_state(), 'upfront': self.env['clickerp.sale.control']._credit_upfront(self)}

    def _confirmed_hold_message(self, before):
        """Uang muka yang membuatnya lolos tidak bisa dihapus setelah dikonfirmasi."""
        Control = self.env['clickerp.sale.control']
        looser = float_compare(Control._credit_upfront(self), before['upfront'], precision_digits=4) < 0
        text = looser and Control._over_credit(self) and self.env._('Uang muka pesanan ini tidak dapat diturunkan karena piutang pelanggan melewati batas kreditnya. Minta pelanggan membayar, atau minta penyetuju menaikkan batasnya.')
        return ' '.join(filter(None, (super()._confirmed_hold_message(before), text))) or False


class ResPartner(models.Model):
    _inherit = 'res.partner'

    @api.model_create_multi
    def create(self, vals_list):
        usual = self._fields['credit_limit'].get_company_dependent_fallback(self)      # formulir baru sudah terisi batas umum
        if any(vals.get('credit_limit') not in (None, False, usual) for vals in vals_list) and not self._credit_limit_editable():
            raise AccessError(self.env._('Batas kredit sedang menahan penawaran, jadi hanya dapat diisi oleh penyetuju Kendali Penjualan atau Manajer Keuangan.'))
        return super().create(vals_list)

    @api.model
    def _credit_limit_editable(self):
        return self.env.su or not self.env['clickerp.sale.control']._for(self.env.company).credit_hold or any(self.env.user.has_group(group) for group in (ADMIN, APPROVER, FINANCE))

    def write(self, vals):
        """Selama batasnya menahan penawaran, yang boleh mengubahnya hanya penyetuju, Manajer Keuangan, dan Administrator. Perubahannya selalu tercatat."""
        if not LIMIT_FIELDS & set(vals):
            return super().write(vals)
        user, free = self.env.user, self._credit_limit_editable()
        before = {rec: rec.credit_limit for rec in self.sudo()}
        result = super().write(vals)
        currency = self.env.company.currency_id
        changed = [(rec, old) for rec, old in before.items() if currency.compare_amounts(old, rec.credit_limit)]
        if changed and not free:
            raise AccessError(self.env._('Batas kredit sedang menahan penawaran, jadi hanya dapat diubah oleh penyetuju Kendali Penjualan atau Manajer Keuangan.'))
        if not self.env.context.get('tracking_disable'):
            money = lambda amount: formatLang(self.env, amount, currency_obj=currency) if amount else self.env._('tidak dibatasi')
            for rec, old in changed:
                if rec == rec.commercial_partner_id:
                    rec.message_post(body=self.env._('Batas kredit: %(a)s → %(b)s', a=money(old), b=money(rec.credit_limit)), author_id=user.partner_id.id)
        return result
