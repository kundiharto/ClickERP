"""Perlindungan pelanggan: mengapa, sejak kapan, dan sampai kapan sebuah pelanggan tetap dipegang PJ-nya.

Barisnya dihitung ulang dari penawaran, pesanan, dan faktur, jadi aman dijalankan berkali-kali. Yang berakhir tidak dihapus.
Pemilik pelanggannya sendiri tetap `res.partner.user_id`; di sini hanya alasan dan masa berlakunya."""
from collections import defaultdict
from datetime import timedelta

from dateutil.relativedelta import relativedelta
from psycopg2.errors import UniqueViolation

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL, format_date, mute_logger

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .control import APPROVER

WRITE_DENIED_MODELS.update({'clickerp.customer.protection', 'clickerp.customer.transfer', 'clickerp.customer.delegate'})
BASES = [('buy', 'Pembelian'), ('order', 'Pesanan Berjalan'), ('quote', 'Penawaran'), ('deal', 'Kesepakatan')]
BATCH = 2000


class CustomerProtection(models.Model):
    _name = 'clickerp.customer.protection'
    _description = 'Perlindungan Pelanggan'
    _order = 'active_now desc, date_to desc, id desc'

    partner_id = fields.Many2one('res.partner', 'Pelanggan', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True)
    basis = fields.Selection(BASES, 'Dasar', required=True, readonly=True)
    owner_id = fields.Many2one('res.users', 'PJ Saat Dimulai', readonly=True, ondelete='set null')
    current_owner_id = fields.Many2one(related='partner_id.user_id', string='PJ Sekarang')
    date_from = fields.Date('Sejak', required=True, readonly=True)
    date_to = fields.Date('Sampai', required=True, readonly=True)
    order_id = fields.Many2one('sale.order', 'Pesanan', readonly=True, ondelete='set null', index='btree_not_null')
    move_id = fields.Many2one('account.move', 'Faktur', readonly=True, ondelete='set null', index='btree_not_null')
    note = fields.Char('Keterangan', readonly=True)
    active_now = fields.Boolean('Berlaku', readonly=True, default=True, index=True)
    ended_on = fields.Date('Berakhir', readonly=True)
    end_reason = fields.Char('Sebab Berakhir', readonly=True)

    _live = models.UniqueIndex("(partner_id, company_id, basis, COALESCE(order_id, 0), COALESCE(move_id, 0)) WHERE active_now AND basis != 'deal'")

    @api.depends('partner_id', 'basis')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.partner_id.sudo().name or "-"} · {rec._basis_text()}'

    def _basis_text(self):
        self.ensure_one()
        return dict(self._fields['basis']._description_selection(self.env))[self.basis]

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Perlindungan dihitung sendiri dari penawaran dan pembelian.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Perlindungan tidak dapat diubah langsung.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Riwayat perlindungan tidak dapat dihapus.'))

    # ------------------------------------------------------------------ membaca
    @api.model
    def _live_for(self, partners, company):
        """{id pelanggan utama: baris yang berlaku, yang paling lama lebih dulu}."""
        today, result = company._clickerp_local_day(), defaultdict(self.browse)
        for rec in self.sudo().search([('partner_id', 'in', partners.commercial_partner_id.ids), ('company_id', '=', company.id), ('active_now', '=', True), ('date_to', '>=', today)],
                                      order='date_to desc, id desc'):
            result[rec.partner_id.id] += rec
        return result

    def _text(self):
        """Contoh: sampai 12 Jan 2027 karena pembelian 12 Jan 2026."""
        rec = self[:1]
        if not rec:
            return ''
        day = lambda value: format_date(self.env, value, date_format='d MMM y')
        why = {'buy': self.env._('pembelian %s', day(rec.date_from)), 'order': self.env._('pesanan %s yang belum selesai', rec.order_id.sudo().name or ''),
               'quote': self.env._('penawaran %s', rec.order_id.sudo().name or day(rec.date_from)), 'deal': rec.note or self.env._('kesepakatan')}[rec.basis]
        return self.env._('sampai %(day)s karena %(why)s', day=day(rec.date_to), why=why)

    # ------------------------------------------------------------------ menghitung
    @api.model
    def _sources(self, partner_ids, company, rules):
        """{(pelanggan, dasar, id dokumen): (mulai, sampai)} dari dokumen yang ada sekarang. Bagian anak perusahaan masuk ke pelanggan utamanya."""
        self.env.flush_all()
        only = SQL('AND p.commercial_partner_id = ANY(%s)', list(partner_ids)) if partner_ids is not None else SQL('')
        local, wanted, bought = company._clickerp_local_day, {}, defaultdict(list)
        if rules.protect_mode == 'off':
            return wanted
        if rules.protect_buy_months:
            if rules.protect_buy_on == 'order':
                rows = self.env.execute_query(SQL("""SELECT p.commercial_partner_id, so.id, so.date_order FROM sale_order so JOIN res_partner p ON p.id = so.partner_id
                    WHERE so.company_id = %s AND so.state = 'sale' AND so.amount_untaxed > 0 %s""", company.id, only))
                rows = [(partner, 'order_id', doc, local(moment)) for partner, doc, moment in rows]
            else:
                paid = SQL("AND m.payment_state IN ('paid', 'in_payment')") if rules.protect_buy_on == 'paid' else SQL('')
                rows = self.env.execute_query(SQL("""SELECT p.commercial_partner_id, m.id, m.invoice_date FROM account_move m JOIN res_partner p ON p.id = m.partner_id
                    WHERE m.company_id = %s AND m.move_type = 'out_invoice' AND m.state = 'posted' AND m.invoice_date IS NOT NULL %s %s
                      AND EXISTS (SELECT 1 FROM account_move_line l WHERE l.move_id = m.id AND l.display_type = 'product' AND NOT COALESCE(l.is_downpayment, FALSE) AND l.price_subtotal > 0)
                      AND NOT EXISTS (SELECT 1 FROM account_move r WHERE r.reversed_entry_id = m.id AND r.state = 'posted' HAVING -SUM(r.amount_total_signed) >= m.amount_total_signed)""",
                    company.id, paid, only))
                rows = [(partner, 'move_id', doc, day) for partner, doc, day in rows]
            latest = {}
            for partner, field, doc, day in rows:
                bought[partner].append(day)
                if partner not in latest or (day, doc) > latest[partner][:2]:
                    latest[partner] = (day, doc, field)
            for partner, (day, doc, field) in latest.items():
                wanted[partner, 'buy', field, doc] = (day, day + relativedelta(months=rules.protect_buy_months))
            if rules.protect_open_order and rules.protect_buy_on != 'order':
                for partner, doc, moment in self.env.execute_query(SQL("""SELECT p.commercial_partner_id, so.id, so.date_order FROM sale_order so JOIN res_partner p ON p.id = so.partner_id
                        WHERE so.company_id = %s AND so.state = 'sale' AND so.amount_untaxed > 0 AND so.invoice_status IN ('to invoice', 'no') %s
                          AND NOT EXISTS (SELECT 1 FROM sale_order_line sl JOIN sale_order_line_invoice_rel x ON x.order_line_id = sl.id JOIN account_move_line l ON l.id = x.invoice_line_id JOIN account_move m ON m.id = l.move_id
                                          WHERE sl.order_id = so.id AND NOT COALESCE(sl.is_downpayment, FALSE) AND m.state = 'posted' AND m.move_type = 'out_invoice')""", company.id, only)):
                    day = local(moment)
                    wanted[partner, 'order', 'order_id', doc] = (day, day + relativedelta(months=rules.protect_buy_months))
        if rules.protect_quote_days:
            quotes = defaultdict(list)
            for partner, doc, moment, state in self.env.execute_query(SQL("""SELECT p.commercial_partner_id, so.id, COALESCE(MIN(v.sent_at), so.date_order), so.state
                    FROM sale_order so JOIN res_partner p ON p.id = so.partner_id JOIN res_partner c ON c.id = p.commercial_partner_id LEFT JOIN clickerp_quotation_version v ON v.order_id = so.id
                    WHERE so.company_id = %s AND (so.state = 'sent' OR v.id IS NOT NULL)
                      AND (so.user_id = c.user_id OR EXISTS (SELECT 1 FROM clickerp_customer_delegate d WHERE d.partner_id = c.id AND d.user_id = so.user_id AND d.company_id = so.company_id)) %s GROUP BY p.commercial_partner_id, so.id""", company.id, only)):
                quotes[partner].append((local(moment), doc, state))
            for partner, rows in quotes.items():      # hanya penawaran PJ-nya atau pendampingnya yang melindungi
                begin = last = None
                for day, doc, state in sorted(rows):
                    # Penawaran yang susul-menyusul satu rangkaian; pembelian di antaranya memulai rangkaian baru.
                    if begin is None or day > last + timedelta(days=1) or any(begin < buy <= day for buy in bought[partner]):
                        begin = day
                    until = day + timedelta(days=rules.protect_quote_days)
                    last = max(last or until, until)
                    if rules.protect_quote_limit:       # rangkaiannya tetap satu walau batasnya sudah lewat
                        until = min(until, begin + timedelta(days=max(rules.protect_quote_limit, rules.protect_quote_days)))
                    if state in ('draft', 'sent') and until >= day:
                        wanted[partner, 'quote', 'order_id', doc] = (day, until)
        return wanted

    @api.model
    def _sync(self, partners, company):
        """Samakan barisnya dengan dokumen pelanggan ini."""
        ids = partners.sudo().commercial_partner_id.ids
        if ids:
            self._reconcile(ids, company)

    @api.model
    def _sync_all(self, companies=None):
        for company in companies or self.env['res.company'].sudo().search([]):
            self._reconcile(None, company)

    @api.model
    def _reconcile(self, partner_ids, company):
        Protection, today = internal(self.sudo()), company._clickerp_local_day()
        rules = self.env['clickerp.sale.control'].sudo()._protection(company)
        wanted = {key: span for key, span in self._sources(partner_ids, company, rules).items() if span[1] >= today}
        domain = [('company_id', '=', company.id), ('active_now', '=', True)] + ([('partner_id', 'in', partner_ids)] if partner_ids is not None else [])
        ended = defaultdict(Protection.browse)
        for rec in Protection.search(domain):
            if rec.basis == 'deal':
                if rec.date_to < today:
                    ended[self.env._('Masanya habis')] += rec
                continue
            field = 'move_id' if rec.move_id else 'order_id'
            span = wanted.pop((rec.partner_id.id, rec.basis, field, rec[field].id), None)
            if span is None:
                ended[rec._why_ended(today)] += rec
            elif span != (rec.date_from, rec.date_to):
                rec.write({'date_from': span[0], 'date_to': span[1]})
        for reason, records in ended.items():
            records.write({'active_now': False, 'ended_on': today, 'end_reason': reason})
        rows = list(wanted.items())
        owners = {p.id: p.user_id.id for p in self.env['res.partner'].sudo().browse({key[0] for key, _span in rows})}
        for start in range(0, len(rows), BATCH):
            values = [{'partner_id': partner, 'company_id': company.id, 'basis': basis, field: doc, 'owner_id': owners.get(partner), 'date_from': span[0], 'date_to': span[1]}
                      for (partner, basis, field, doc), span in rows[start:start + BATCH]]
            try:
                with self.env.cr.savepoint(), mute_logger('odoo.sql_db'):
                    Protection.create(values)
            except UniqueViolation:     # proses lain sedang mencatat dokumen yang sama
                for value in values:
                    try:
                        with self.env.cr.savepoint(), mute_logger('odoo.sql_db'):
                            Protection.create(value)
                    except UniqueViolation:
                        continue

    def _why_ended(self, today):
        self.ensure_one()
        if self.date_to < today:
            return self.env._('Masanya habis')
        if self.basis == 'quote' and self.order_id.state == 'sale':
            return self.env._('Penawarannya menjadi pesanan')
        if self.basis == 'order' and self.order_id.state == 'sale':
            return self.env._('Pesanannya sudah ditagih')
        if self.basis == 'buy':
            return self.env._('Diperbarui oleh pembelian lain, atau fakturnya tidak berlaku lagi')
        return self.env._('Dokumennya batal atau aturannya berubah')

    @api.model
    def _cron_sync(self):
        for company in self.env['res.company'].sudo().search([]):
            self._sync_all(company)
            self.env['ir.cron']._commit_progress(1)

    def action_open_source(self):
        self.ensure_one()
        record = self.move_id or self.order_id or self.partner_id
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id, 'views': [(False, 'form')]}

    def action_end_deal(self):
        """Kesepakatan khusus boleh diakhiri penyetuju. Yang dihitung dari dokumen berakhir sendiri."""
        if not self.env.user.has_group(APPROVER) or self.filtered(lambda r: r.basis != 'deal'):
            raise AccessError(self.env._('Hanya penyetuju yang dapat mengakhiri kesepakatan khusus.'))
        internal(self.sudo()).write({'active_now': False, 'ended_on': fields.Date.context_today(self), 'end_reason': self.env._('Diakhiri oleh %s', self.env.user.name)})
