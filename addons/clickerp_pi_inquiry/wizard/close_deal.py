"""Tutup Peluang: satu jendela dan satu alasan untuk penawaran, peluang, dan Inquiry yang saling tertaut.

Memperluas jendela Gagal bawaan CRM, jadi peluang yang ditutup dari daftar atau formulirnya memakai jendela yang sama. Dokumen tertaut yang masih
punya penawaran aktif, atau yang tidak boleh diubah orangnya, tetap terbuka dan sebabnya disebutkan."""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.mail import is_html_empty
from odoo.tools.misc import formatLang

from ..models.inquiry import CLOSED

KINDS = [('sale.order', 'Penawaran'), ('pi.inquiry', 'Inquiry'), ('crm.lead', 'Peluang')]
OPEN_QUOTES = ('draft', 'sent')


class CrmLeadLost(models.TransientModel):
    _inherit = 'crm.lead.lost'

    order_id = fields.Many2one('sale.order', 'Penawaran', readonly=True, ondelete='cascade')
    inquiry_id = fields.Many2one('pi.inquiry', 'Inquiry', readonly=True, ondelete='cascade')
    cancelling = fields.Boolean(readonly=True)      # dari “Batalkan” di Inquiry: statusnya Dibatalkan, bukan Kalah
    competitor = fields.Char('Pesaing')
    competitor_price = fields.Monetary('Harga Pesaing')
    currency_id = fields.Many2one('res.currency', compute='_compute_currency_id')
    line_ids = fields.One2many('crm.lead.lost.line', 'wizard_id', 'Ikut Ditutup', compute='_compute_line_ids', compute_sudo=False, store=True, readonly=False)
    reason_needed = fields.Boolean(compute='_compute_reason_needed')

    @api.model_create_multi
    def create(self, vals_list):
        wizards = super().create(vals_list)
        wizards.mapped('line_ids')      # disusun sekarang atas nama pemakainya, supaya barisnya memang miliknya
        return wizards

    @api.model
    def _open(self, **values):
        wizard = self.create(values)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tutup Peluang'), 'res_model': self._name, 'res_id': wizard.id, 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'context': {'dialog_size': 'medium'}}

    @api.depends('order_id', 'inquiry_id', 'lead_ids')
    def _compute_currency_id(self):
        for wizard in self:
            wizard.currency_id = wizard.order_id.currency_id or wizard.inquiry_id.currency_id or wizard.lead_ids[:1].company_currency or self.env.company.currency_id

    @api.depends('cancelling', 'line_ids.selected')
    def _compute_reason_needed(self):
        """Membatalkan Inquiry yang salah ketik tidak perlu alasan kalah, kecuali peluang atau penawarannya ikut ditutup."""
        for wizard in self:
            wizard.reason_needed = not wizard.cancelling or bool(wizard.line_ids.filtered(lambda line: line.selected and not line.is_source))

    # ------------------------------------------------------------------ dokumen tertaut
    def _documents(self):
        """[(dokumen, asalnya?)] yang masih terbuka. Dicari dengan hak sistem; hak orangnya diperiksa di `_plan`."""
        self.ensure_one()
        env = self.sudo().with_context(active_test=False).env
        order, inquiry = env['sale.order'].browse(self.order_id._origin.id), env['pi.inquiry'].browse(self.inquiry_id._origin.id)
        leads = env['crm.lead'].browse(self.lead_ids._origin.ids)
        if order:
            source, orders = order, order
            inquiries = env['pi.inquiry.line'].search([('sale_line_id', 'in', order.order_line.ids)]).inquiry_id
            leads = order.opportunity_id or inquiries.lead_id
            inquiries = inquiries or leads.pi_inquiry_ids       # penawaran yang dibuat langsung dari peluangnya
        elif inquiry:
            source, inquiries, leads = inquiry, inquiry, inquiry.lead_id
            orders = inquiry.sale_order_ids or (leads.order_ids if leads.pi_inquiry_ids == inquiry else env['sale.order'])
        else:
            source, inquiries = leads, leads.pi_inquiry_ids
            orders = leads.order_ids | inquiries.sale_order_ids
        linked = [*orders.filtered(lambda o: o.state in OPEN_QUOTES), *inquiries.filtered(lambda i: i.state not in CLOSED),
                  *leads.filtered(lambda l: l in source if source._name == l._name else l.won_status == 'pending' and l.active)]
        return [(doc, doc._name == source._name and doc in source) for doc in linked]

    def _plan(self, chosen=None):
        """[(dokumen, asalnya?, sebab tetap terbuka, ditutup?)]. `chosen`: {(model, id)} yang dicentang; kosong berarti semua yang boleh."""
        closing, plan = set(), []
        for doc, is_source in self._documents():     # penawaran lebih dulu, lalu Inquiry, lalu peluangnya
            reason = self._stays_open(doc, is_source, closing)
            closes = not reason and (is_source or chosen is None or (doc._name, doc.id) in chosen)
            if closes:
                closing.add((doc._name, doc.id))
            plan.append((doc, is_source, reason, closes))
        return plan

    def _stays_open(self, doc, is_source, closing):
        if not doc.with_env(self.env).has_access('write'):
            return self.env._('Tetap terbuka: Anda tidak punya hak mengubahnya.')
        if is_source or doc._name == 'sale.order':
            return False
        orders = doc.sale_order_ids if doc._name == 'pi.inquiry' else doc.order_ids | doc.pi_inquiry_ids.sale_order_ids
        left = orders.filtered(lambda o: o.state != 'cancel' and (o._name, o.id) not in closing)
        if left:
            sold = left.filtered(lambda o: o.state == 'sale')
            return self.env._('Tetap terbuka: sudah ada pesanan %s.', ', '.join(sold.mapped('name'))) if sold else \
                self.env._('Tetap terbuka: masih ada penawaran aktif %s.', ', '.join(left.mapped('name')))
        others = doc._name == 'crm.lead' and doc.pi_inquiry_ids.filtered(lambda i: i.state not in CLOSED and (i._name, i.id) not in closing)
        return self.env._('Tetap terbuka: masih ada Inquiry %s yang berjalan.', ', '.join(others.mapped('name'))) if others else False

    def _name_of(self, doc):
        """Dokumen yang tidak boleh dibaca orangnya hanya disebut pemiliknya."""
        if doc.with_env(self.env).has_access('read'):
            return doc.display_name
        owner = doc.owner_id if doc._name == 'pi.inquiry' else doc.user_id
        return self.env._('%(kind)s milik %(owner)s', kind=dict(KINDS)[doc._name], owner=owner.name or '-')

    @api.depends('order_id', 'inquiry_id', 'lead_ids')
    def _compute_line_ids(self):
        """Batalkan biasanya untuk Inquiry dobel atau salah ketik, jadi dokumen lainnya baru ikut bila dicentang orang."""
        for wizard in self:
            wizard.line_ids = [(5, 0, 0)] + [(0, 0, {'res_model': doc._name, 'res_id': doc.id, 'name': wizard._name_of(doc), 'is_source': is_source, 'selected': closes and (is_source or not wizard.cancelling)})
                                             for doc, is_source, _reason, closes in wizard._plan()]

    # ------------------------------------------------------------------ menutup
    def action_lost_reason_apply(self):
        self.ensure_one()
        if self.reason_needed and not self.lost_reason_id:
            raise UserError(self.env._('Pilih alasannya dulu. Daftarnya dikelola Manajer Penjualan.'))
        # Daftarnya disusun ulang di sini: yang dicentang hanya berlaku untuk dokumen yang memang tertaut dan boleh diubah.
        plan = self._plan({(line.res_model, line.res_id) for line in self.line_ids if line.selected})
        closing = {model: self.env[model].browse([doc.id for doc, _source, _reason, closes in plan if closes and doc._name == model]) for model, _label in KINDS}
        if not any(closing.values()):
            raise UserError(' '.join([self.env._('Tidak ada yang bisa ditutup.'), *(reason for _doc, _source, reason, _closes in plan if reason)]))
        facts = {'lost_competitor': (self.competitor or '').strip() or False, 'lost_competitor_price': self.competitor_price,
                 'lost_currency_id': self.competitor_price and self.currency_id.id}
        for order in closing['sale.order']:
            order.action_cancel()
            order.write({**facts, 'lost_reason_id': self.lost_reason_id.id})
            order.message_post(body=self._log_text())
        for inquiry in closing['pi.inquiry']:
            # Nama alasannya ditulis dalam bahasa laporan, supaya tergabung dengan alasan yang sama dari peluangnya.
            inquiry.write({**facts, **({'lost_reason': self._report_reason()} if self.lost_reason_id else {})})
            inquiry._set_state('cancelled' if self.cancelling else 'lost')
            inquiry.message_post(body=self._log_text())
        leads = closing['crm.lead']
        if leads:
            leads.write(facts)
            for lead in leads if facts['lost_competitor'] else ():
                lead.message_post(body=self._competitor_text())
            self.lead_ids = leads
            super().action_lost_reason_apply()      # catatan penutupnya ditulis jendela bawaan
        kept = [f'{self._name_of(doc)}: {reason}' for doc, _source, reason, _closes in plan if reason]
        done = self.env._('Ditutup: %s.', ', '.join(self._name_of(doc) for doc, _source, _reason, closes in plan if closes))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'warning' if kept else 'success', 'sticky': bool(kept), 'title': self.env._('Peluang ditutup'), 'message': '\n'.join([done, *kept]),
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def _report_reason(self):
        self.lost_reason_id.ensure_one()
        return self.lost_reason_id.with_context(lang='id_ID' if self.env['res.lang']._get_data(code='id_ID') else None).name

    def _competitor_text(self):
        price = self.competitor_price and formatLang(self.env, self.competitor_price, currency_obj=self.currency_id)
        return self.env._('Pesaing: %s.', ', '.join(filter(None, [self.competitor.strip(), price])))

    def _log_text(self):
        parts = [self.env._('Dibatalkan.') if self.cancelling else self.env._('Ditutup karena kalah.')]
        if self.lost_reason_id:
            parts.append(self.env._('Alasan: %s.', self.lost_reason_id.name))
        if (self.competitor or '').strip():
            parts.append(self._competitor_text())
        return Markup('<p>%s</p>%s') % (' '.join(parts), '' if is_html_empty(self.lost_feedback) else self.lost_feedback)


class CrmLeadLostLine(models.TransientModel):
    _name = 'crm.lead.lost.line'
    _description = 'Dokumen yang Ikut Ditutup'

    wizard_id = fields.Many2one('crm.lead.lost', required=True, ondelete='cascade')
    res_model = fields.Selection(KINDS, 'Jenis', required=True)
    res_id = fields.Integer(required=True)
    name = fields.Char('Dokumen')
    is_source = fields.Boolean()
    selected = fields.Boolean('Tutup')
    note = fields.Char('Keterangan', compute='_compute_note')

    @api.depends('wizard_id.line_ids.selected')
    def _compute_note(self):
        for wizard, lines in self.grouped('wizard_id').items():
            plan = wizard._plan({(line.res_model, line.res_id) for line in wizard.line_ids if line.selected}) if wizard else []
            notes = {(doc._name, doc.id): reason for doc, _source, reason, _closes in plan}
            for line in lines:
                line.note = notes.get((line.res_model, line.res_id)) or False
