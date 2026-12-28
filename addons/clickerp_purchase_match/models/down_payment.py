"""Uang muka ke vendor: yang belum dipotong ditampilkan di tagihan berikutnya, dan dipotong dengan satu klik.

Sumbernya baris tagihan pada akun uang muka perusahaan. Sisanya dihitung dari semua gerak akun itu untuk vendor yang sama,
termasuk potongan yang diketik sendiri dan potongan dari order pembelian, supaya tidak dipotong dua kali."""
from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import formatLang

from .account_move import BILLS


class ResCompany(models.Model):
    _inherit = 'res.company'

    vendor_dp_account_id = fields.Many2one('account.account', 'Akun Uang Muka ke Vendor', compute='_compute_vendor_dp_account', store=True, readonly=False,
                                           domain="[('account_type', 'in', ('asset_prepayments', 'asset_current'))]")

    @api.depends('chart_template')
    def _compute_vendor_dp_account(self):
        for company in self:
            company.vendor_dp_account_id = company.vendor_dp_account_id or company._vendor_dp_chart_account()

    def _vendor_dp_chart_account(self):
        return self.env['account.chart.template'].with_company(self).ref('l10n_id_11800000', raise_if_not_found=False) or self.env['account.account']


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    vendor_dp_account_id = fields.Many2one(
        related='company_id.vendor_dp_account_id', readonly=False,
        help='Tagihan uang muka dari vendor memakai akun ini. Selama belum dipotong, sisanya tampil di tagihan vendor itu berikutnya.')


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    vendor_dp_source_id = fields.Many2one('account.move.line', 'Memotong Uang Muka', readonly=True, copy=False, index='btree_not_null', ondelete='restrict')
    vendor_dp_left = fields.Monetary('Belum Dipotong', compute='_compute_vendor_dp_left', compute_sudo=True, currency_field='currency_id')

    def _compute_vendor_dp_left(self):
        for line in self:
            line.vendor_dp_left = line.move_id._vendor_dp_balances().get(line, 0.0)

    def action_vendor_dp_deduct(self):
        """Tambah baris minus ke tagihan di konteks, dengan akun dan pajak yang sama seperti tagihan uang mukanya."""
        self.ensure_one()
        bill = self.env['account.move'].browse(self.env.context.get('vendor_dp_bill_id')).exists()
        if not bill:
            raise UserError(self.env._('Simpan dulu tagihannya, lalu klik lagi.'))
        bill.check_access('write')
        if bill.state != 'draft':
            raise UserError(self.env._('Uang muka hanya bisa dipotong selama tagihannya masih draf. Kembalikan ke draf dulu.'))
        if self not in bill.vendor_dp_line_ids:
            raise UserError(self.env._('Uang muka ini sudah dipotong atau bukan untuk tagihan ini. Muat ulang halamannya.'))
        source = self.sudo()
        amount = min(source.vendor_dp_left, bill.amount_untaxed)
        if bill.currency_id.compare_amounts(amount, 0) <= 0:
            raise UserError(self.env._('Tagihan ini belum bernilai, jadi belum ada yang bisa dipotong.'))
        included = any(tax._is_price_included(bill.document_tax_mode) for tax in source.tax_ids)
        price = (source.price_total if included else source.price_subtotal) * amount / source.price_subtotal
        vals = {
            'name': self.env._('Potongan uang muka %s', source.move_id.name), 'quantity': 1, 'price_unit': -price,
            'account_id': source.account_id.id, 'tax_ids': [Command.set(source.tax_ids.ids)],
            'is_downpayment': True, 'vendor_dp_source_id': source.id, **source._vendor_dp_extra(),
        }
        bill.write({'invoice_line_ids': [Command.create(vals)]})
        self.env['account.move.line'].invalidate_model(['vendor_dp_left'])

    def _vendor_dp_extra(self):
        """PPh dihitung dari nilai bersih: yang sudah dipotong saat uang muka tidak dipotong lagi."""
        return {'clickerp_tax_object_id': self.clickerp_tax_object_id.id} if 'clickerp_tax_object_id' in self._fields else {}

    def _vendor_dp_target(self, sources):
        """Baris uang muka yang digerakkan baris ini: lewat tautan, order pembelian yang sama, atau dokumen yang dibaliknya."""
        self.ensure_one()
        origin = self.move_id.reversed_entry_id.line_ids.filtered(lambda l: l.account_id == self.account_id)
        if origin:
            origin = origin.filtered(lambda l: l.amount_currency == -self.amount_currency)[:1] or origin[:1]
            return (origin & sources) or (origin._vendor_dp_target(sources) if not origin.move_id.reversed_entry_id else sources.browse())
        same_order = sources.filtered(lambda l: l.purchase_line_id and l.purchase_line_id == self.purchase_line_id)[:1]
        return (self.vendor_dp_source_id & sources) or same_order


class AccountMove(models.Model):
    _inherit = 'account.move'

    vendor_dp_line_ids = fields.Many2many('account.move.line', compute='_compute_vendor_dp', compute_sudo=True, string='Uang Muka Belum Dipotong')
    vendor_dp_note = fields.Char(compute='_compute_vendor_dp', compute_sudo=True)

    @api.depends('partner_id', 'currency_id', 'state', 'payment_state', 'move_type', 'invoice_line_ids.account_id', 'invoice_line_ids.price_subtotal')
    def _compute_vendor_dp(self):
        for move in self:
            move.vendor_dp_line_ids, move.vendor_dp_note = False, False
            if not move._vendor_dp_applies():
                continue
            left = move._vendor_dp_balances()
            here = [line for line in left if line.currency_id == move.currency_id]
            orders = move.invoice_line_ids.purchase_line_id.order_id.mapped('name')
            here.sort(key=lambda line: not any(name in f"{line.move_id.ref or ''} {line.move_id.invoice_origin or ''} {line.name or ''}" for name in orders))
            move.vendor_dp_line_ids = self.env['account.move.line'].browse([line.id for line in here])
            other = [formatLang(self.env, amount, currency_obj=line.currency_id) + f' ({line.move_id.name})' for line, amount in left.items() if line.currency_id != move.currency_id]
            if other:
                move.vendor_dp_note = self.env._('Ada juga uang muka dalam mata uang lain. Potong sendiri di tagihannya: %s', ', '.join(other))

    def _vendor_dp_applies(self):
        """Tagihan vendor yang belum dibayar dan bukan tagihan uang muka."""
        self.ensure_one()
        account = self.company_id.vendor_dp_account_id
        return bool(account and self.partner_id and self.move_type in BILLS and (self.state == 'draft' or (self.state == 'posted' and self.payment_state in ('not_paid', 'partial')))
                    and not self.invoice_line_ids.filtered(lambda l: l.account_id == account and l.price_subtotal > 0))

    def _vendor_dp_lines(self):
        partner = self.commercial_partner_id or self.partner_id.commercial_partner_id
        return self.env['account.move.line'].sudo().search([
            ('account_id', '=', self.company_id.vendor_dp_account_id.id), ('partner_id', 'child_of', partner.id), ('company_id', '=', self.company_id.id),
            ('parent_state', 'in', ('draft', 'posted')), ('display_type', '=', 'product')], order='date, id')

    def _vendor_dp_usage(self):
        """{baris uang muka: sisa}, termasuk yang nol atau minus. Potongan tanpa tautan mengurangi yang paling lama dulu."""
        self.ensure_one()
        if not (self.company_id.vendor_dp_account_id and self.partner_id):
            return {}
        lines = self._vendor_dp_lines()
        sources = lines.filtered(lambda l: l.move_id.move_type in BILLS and l.parent_state == 'posted' and l.amount_currency > 0)
        left, loose = {line: line.amount_currency for line in sources}, {}
        for line in lines - sources:
            if line.parent_state == 'draft' and line.amount_currency > 0:
                continue
            target = line._vendor_dp_target(sources)
            if target:
                left[target] += line.amount_currency
            else:
                loose[line.currency_id] = loose.get(line.currency_id, 0.0) + line.amount_currency
        for line in sources:
            used = min(max(-loose.get(line.currency_id, 0.0), 0.0), max(left[line], 0.0))
            if used:
                left[line] -= used
                loose[line.currency_id] += used
        return left

    def _vendor_dp_balances(self):
        return {line: amount for line, amount in self._vendor_dp_usage().items() if line.currency_id.compare_amounts(amount, 0) > 0}

    # ------------------------------------------------------------------ jaga pasangannya
    def _post(self, soft=True):
        for move in self.filtered(lambda m: m.move_type in BILLS):
            used = move.invoice_line_ids.vendor_dp_source_id
            left = move.sudo()._vendor_dp_usage() if used else {}
            for source in used:
                if source.currency_id.compare_amounts(left.get(source, 0.0), 0) < 0:
                    raise UserError(self.env._('Potongan uang muka %s melebihi sisanya. Kurangi atau hapus baris potongannya, lalu konfirmasi lagi.', source.move_id.name))
        return super()._post(soft)

    def button_draft(self):
        used = self.env['account.move.line'].sudo().search([('vendor_dp_source_id.move_id', 'in', self.ids), ('parent_state', '!=', 'cancel')], limit=1)
        if used:
            raise UserError(self.env._('Uang muka %(dp)s sudah dipotong di %(bill)s. Hapus potongannya di sana dulu.', dp=used.vendor_dp_source_id.move_id.name, bill=used.move_id.display_name))
        return super().button_draft()

    def copy(self, default=None):
        """Salinan tagihan tidak ikut memotong uang muka yang sama. Nota kredit pembaliknya tetap memuatnya, supaya uang mukanya kembali."""
        copies = super().copy(default)
        if (default or {}).get('reversed_entry_id'):
            return copies
        for move, twin in zip(self, copies):
            accounts = move.invoice_line_ids.filtered('vendor_dp_source_id').account_id
            if accounts:
                twin.invoice_line_ids.filtered(lambda l: l.account_id in accounts and l.price_subtotal < 0).unlink()
        return copies
