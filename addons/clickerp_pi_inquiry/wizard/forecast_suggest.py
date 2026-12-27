"""Isi dari Penawaran: nilai dan Perkiraan Penutupan peluang diusulkan dari penawarannya, lalu diisi sekaligus.

Angka yang diisi orang tidak ditimpa. Hasil isian dari sini diingat di peluangnya, supaya penawaran yang direvisi bisa diusulkan lagi."""
from odoo import api, fields, models

LIMIT = 1000
OPEN = [('type', '=', 'opportunity'), ('active', '=', True), ('won_status', '=', 'pending')]


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    quote_value_applied = fields.Monetary('Nilai dari Penawaran', currency_field='company_currency', readonly=True, copy=False)
    quote_date_applied = fields.Date('Tanggal dari Penawaran', readonly=True, copy=False)

    def _forecast_orders(self):
        """Penawaran yang mewakili tiap peluang: yang terakhir dikirim, atau draf terakhir bila belum ada yang dikirim."""
        orders = self.env['sale.order'].search([('opportunity_id', 'in', self.ids), ('state', 'in', ('draft', 'sent'))])
        return {lead: found.sorted(lambda o: (o.state == 'sent', o.date_order, o.id))
                for lead, found in orders.grouped('opportunity_id').items()}

    def _forecast_value(self, order):
        """Nilai penawaran sebelum pajak dalam mata uang peluang; None bila kursnya belum ada, supaya 100 dolar tidak tercatat 100 rupiah."""
        self.ensure_one()
        target, company = self.company_currency, order.company_id
        for currency in (order.currency_id | target) if order.currency_id != target else ():
            if currency != company.currency_id and not self.env['res.currency.rate'].sudo().search_count(
                    [('currency_id', '=', currency.id), ('company_id', 'in', (False, company.root_id.id))], limit=1):
                return None
        return target.round(order.currency_id._convert(order.amount_untaxed, target, company, order.date_order))

    def _forecast_line(self, orders):
        """Isi satu baris usulan, atau None bila peluang ini tidak perlu disentuh."""
        self.ensure_one()
        order, today, notes = orders[-1], fields.Date.context_today(self), []
        old_value, old_date, currency = self.expected_revenue, self.date_deadline, self.company_currency
        value, date = old_value, old_date
        amount = self._forecast_value(order)
        if not old_value or (self.quote_value_applied and not currency.compare_amounts(old_value, self.quote_value_applied)):
            value = amount or old_value
            if amount is None:
                notes.append(self.env._('Kurs %s belum diisi', order.currency_id.name))
        if not old_date or old_date == self.quote_date_applied:
            if order.validity_date and order.validity_date >= today:
                date = order.validity_date
            elif not old_date or old_date < today:
                notes.append(self.env._('Penawaran lewat masa berlaku') if order.validity_date else self.env._('Penawaran tanpa masa berlaku'))
        elif old_date < today:
            notes.append(self.env._('Tanggalnya sudah lewat'))
        if value and not currency.compare_amounts(value, old_value) and date == old_date and date and date >= today:
            return None
        if len(orders) > 1:
            notes.append(self.env._('Terakhir dari %s penawaran', len(orders)))
        return {'lead_id': self.id, 'order_id': order.id, 'old_value': old_value, 'old_date': old_date,
                'suggested_value': value, 'suggested_date': date, 'value': value, 'date': date, 'note': ' · '.join(notes)}

    def action_forecast_suggest(self):
        """Peluang yang dipilih, atau semua yang sedang tampil di layar."""
        shown = [('id', 'in', self.ids)] if self else self.env.context.get('active_domain') or [('user_id', '=', self.env.uid)]
        leads = self.search([*OPEN, ('order_ids', 'any', [('state', 'in', ('draft', 'sent'))]), ('id', 'in', self._search(shown))])
        lines = [line for lead, orders in leads._forecast_orders().items() if (line := lead._forecast_line(orders))]
        if not lines:
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
                'type': 'info', 'message': self.env._('Tidak ada yang perlu diisi. Nilai dan tanggalnya sudah ada, atau peluangnya belum punya penawaran.')}}
        # Yang ada usulannya di atas, dari nilai terbesar.
        lines.sort(key=lambda l: (not (l['value'] != l['old_value'] or l['date'] != l['old_date']), -l['value'], l['lead_id']))
        wizard = self.env['crm.forecast.suggest'].create({
            'more': max(len(lines) - LIMIT, 0), 'line_ids': [(0, 0, line) for line in lines[:LIMIT]]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Isi dari Penawaran'), 'res_model': wizard._name,
                'res_id': wizard.id, 'views': [(False, 'form')], 'target': 'new'}


class ForecastSuggest(models.TransientModel):
    _name = 'crm.forecast.suggest'
    _description = 'Isi Prakiraan dari Penawaran'

    line_ids = fields.One2many('crm.forecast.suggest.line', 'wizard_id', 'Peluang')
    more = fields.Integer('Belum Ditampilkan', readonly=True)

    def action_apply(self):
        self.ensure_one()
        done = skipped = 0
        self.line_ids.lead_id.lock_for_update(allow_referencing=True)
        self.line_ids.lead_id.invalidate_recordset(['expected_revenue', 'date_deadline', 'won_status', 'active'])
        for line in self.line_ids:
            values = line._changes()
            if not values:
                continue
            if not line._still_valid():
                skipped += 1
                continue
            line.lead_id._track_set_log_message(self.env._('Diisi dari penawaran %s.', line.order_id.name))
            line.lead_id.write(values)
            done += 1
        message = self.env._('%s peluang diisi.', done) if done else self.env._('Tidak ada yang berubah.')
        if skipped:
            message += ' ' + self.env._('%s dilewati karena peluangnya baru saja diubah.', skipped)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'warning' if skipped else 'success' if done else 'info', 'message': message, 'next': {'type': 'ir.actions.act_window_close'}}}


class ForecastSuggestLine(models.TransientModel):
    _name = 'crm.forecast.suggest.line'
    _description = 'Usulan Nilai dan Tanggal Peluang'

    wizard_id = fields.Many2one('crm.forecast.suggest', required=True, ondelete='cascade')
    lead_id = fields.Many2one('crm.lead', 'Peluang', required=True, readonly=True, ondelete='cascade')
    partner_id = fields.Many2one(related='lead_id.partner_id', string='Pelanggan')
    user_id = fields.Many2one(related='lead_id.user_id', string='Salesperson')
    order_id = fields.Many2one('sale.order', 'Penawaran', readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='lead_id.company_currency')
    old_value = fields.Monetary('Nilai Sekarang', readonly=True)
    old_date = fields.Date('Tanggal Sekarang', readonly=True)
    suggested_value = fields.Monetary(readonly=True)
    suggested_date = fields.Date(readonly=True)
    value = fields.Monetary('Perkiraan Pendapatan')
    date = fields.Date('Perkiraan Penutupan')
    note = fields.Char('Catatan', readonly=True)

    def _changes(self):
        """Yang berubah saja. Angka yang dikoreksi di layar dianggap angka orang, jadi tidak diusulkan ulang."""
        self.ensure_one()
        same, values = self.currency_id.compare_amounts, {}
        if same(self.value, self.old_value):
            values.update(expected_revenue=self.value, quote_value_applied=0 if same(self.value, self.suggested_value) else self.value)
        if self.date != self.old_date:
            values.update(date_deadline=self.date, quote_date_applied=self.date if self.date == self.suggested_date else False)
        return values

    def _still_valid(self):
        lead = self.lead_id
        return lead.active and lead.won_status == 'pending' and lead.date_deadline == self.old_date \
            and not self.currency_id.compare_amounts(lead.expected_revenue, self.old_value)
