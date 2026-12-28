"""Masa kontrak dan pengingatnya. Kontrak berjalan terus sampai ditutup, jadi tanpa ini masanya lewat tanpa sempat ditinjau harganya."""
from datetime import datetime, time, timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.fields import Domain

from odoo.addons.clickerp_project.models.my_work import LIMIT

ACTIVE = ('progress', 'paused')
SHOWN = 5      # kontrak yang tampil sendiri-sendiri; sisanya satu baris supaya Pekerjaan Saya tidak penuh


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    sub_term_end = fields.Date('Masa Kontrak Berakhir', compute='_compute_sub_term_end', store=True, index='btree_not_null',
                               help='Akhir masa kontrak yang sedang berjalan. Kontraknya tetap berlanjut sampai ditutup; tanggal ini saatnya meninjau harga dan menawarkan perpanjangan.')
    sub_term_due = fields.Boolean('Hampir Berakhir', compute='_compute_sub_term_due', search='_search_sub_term_due', compute_sudo=True)

    @api.depends('sub_state', 'sub_start_date', 'sub_next_invoice_date', 'plan_id.billing_number', 'plan_id.billing_unit', 'company_id')
    def _compute_sub_term_end(self):
        months = {}
        for order in self:
            start, paid_until, plan = order.sub_start_date, order.sub_next_invoice_date, order.plan_id
            if not (plan and start and paid_until and order.sub_state in ACTIVE):
                order.sub_term_end = False
                continue
            company = order.company_id
            if company not in months:
                months[company] = self.env['clickerp.subscription.policy']._term_months(company)
            if plan._months_per_period() >= months[company]:
                order.sub_term_end = paid_until if paid_until > start else start + plan._delta()
                continue
            count = 1
            while start + relativedelta(months=months[company] * count) < paid_until:
                count += 1
            order.sub_term_end = start + relativedelta(months=months[company] * count)

    # ------------------------------------------------------------------ perlu diperpanjang
    @api.model
    def _sub_term_domain(self):
        """Kontrak yang masanya berakhir dalam jangka pengingat dan belum diurus: belum ditawarkan perpanjangannya dan belum dijadwalkan berhenti."""
        parts = []
        for company in self.env.companies:
            policy = self.env['clickerp.subscription.policy']._for(company)
            if policy.remind:
                parts.append(Domain('company_id', '=', company.id) & Domain('sub_term_end', '<=', company._clickerp_local_day() + timedelta(days=policy.ahead_days)))
        domain = Domain.OR(parts) & Domain('sub_state', 'in', ACTIVE) & Domain('sub_close_date', '=', False)
        return domain & Domain('id', 'not in', self._sub_renewing(domain).ids)

    @api.model
    def _sub_renewing(self, domain):
        """Kontrak yang penawaran perpanjangannya masih berlaku. Yang batal, kedaluwarsa, atau sisa masa sebelumnya tidak dihitung."""
        # sudo: penawarannya bisa dipegang orang lain. Yang dipakai hanya ada atau tidaknya.
        offers = self.sudo().search([('sub_kind', '=', 'renewal'), ('state', '!=', 'cancel'), ('sub_origin_id', 'any', domain)])
        today = self.env.company._clickerp_local_day()

        def alive(offer):
            origin = offer.sub_origin_id
            term = max(self.env['clickerp.subscription.policy']._term_months(origin.company_id), origin.plan_id._months_per_period())
            began = datetime.combine(origin.sub_term_end - relativedelta(months=int(term)), time())
            return offer.create_date >= began and (not offer.validity_date or offer.validity_date >= today)
        return offers.filtered(alive).sub_origin_id

    @api.depends('sub_term_end', 'sub_state', 'sub_close_date')
    def _compute_sub_term_due(self):
        due = self.search(self._sub_term_domain() & Domain('id', 'in', self.ids))
        for order in self:
            order.sub_term_due = order._origin in due

    @api.model
    def _search_sub_term_due(self, operator, value):
        if operator != 'in':
            return NotImplemented
        domain = self._sub_term_domain()
        return domain if True in value else ~domain


class MyWork(models.AbstractModel):
    _inherit = 'clickerp.my.work'

    def _documents(self, taken):
        return super()._documents(taken) + self._ending_contracts()

    def _ending_contracts(self):
        """Tetap tampil walaupun kontraknya punya aktivitas lain: aktivitas penagihan atau yang dijadwalkan jauh tidak berarti perpanjangannya sudah diurus."""
        Order = self.env['sale.order']
        if not Order.has_access('read'):
            return []
        own = [('sub_term_due', '=', True), ('user_id', '=', self.env.uid)]
        mine = Order.search(own, order='sub_term_end, id', limit=LIMIT)
        origin = 'Kontrak hampir berakhir'
        out = [self._item('document', f'sale.order-term-{order.id}', f'{order.name} · {order.partner_id.sudo().commercial_partner_id.name}', order.sub_term_end, origin=origin,
                          sub='Tinjau harganya, lalu klik “Perpanjang”. Tidak dilanjutkan? Klik “Tutup Langganan”', model=order._name, res_id=order.id) for order in mine[:SHOWN]]
        rest = mine[SHOWN:]
        if rest:
            out.append(self._contract_row('rest', f'{len(rest)} kontrak lain hampir berakhir', rest, own, origin))
        if self.env.user.has_group('sales_team.group_sale_manager'):
            # Kontrak tanpa sales, atau yang salesnya sudah keluar, tidak punya daftar untuk tampil; manajer yang menunjuk penggantinya.
            ownerless = [('sub_term_due', '=', True), '|', ('user_id', '=', False), ('user_id.active', '=', False)]
            orphans = Order.search(ownerless, order='sub_term_end, id', limit=LIMIT)
            if orphans:
                out.append(self._contract_row('orphan', f'{len(orphans)} kontrak hampir berakhir belum punya sales', orphans, ownerless, 'Kontrak tanpa sales', sub='Pilih salesnya di tiap kontrak'))
        return out

    def _contract_row(self, key, title, orders, domain, origin, sub='Buka daftarnya'):
        return self._item('document', f'sale.order-term-{key}', title, orders[0].sub_term_end, sub=sub, origin=origin, model='sale.order', res_id=False, action={
            'type': 'ir.actions.act_window', 'name': origin, 'res_model': 'sale.order', 'domain': domain, 'views': [(self.env.ref('clickerp_subscriptions.view_order_list_subscription').id, 'list'), (False, 'form')]})
