"""Penawaran yang tertahan karena harga sekaligus syaratnya: satu jendela dan satu catatan, tetapi dua pengajuan dan dua keputusan.

Tiap penyetuju melihat ringkasan pengajuan pasangannya. Yang memegang kedua hak dapat memutuskan keduanya dari satu layar, lewat jalan keputusan
yang sama dengan layar aslinya, jadi hak, atasan yang memutuskan, dan jejaknya tidak berubah."""
from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.addons.clickerp_pi_pricing.models.override import APPROVER_WRITABLE as PRICE_WRITABLE, COST

from .control import APPROVER

DISCOUNT, EXCEPTION = 'clickerp.quotation.discount', 'clickerp.sale.exception'
PRICE_WRITABLE.add('pair_decision_note')     # isinya diteruskan ke pengajuan pasangannya, yang memeriksa hak penyetujunya sendiri


class RequestPair(models.AbstractModel):
    _name = 'clickerp.sale.request.pair'
    _description = 'Pengajuan yang Diajukan Bersama'

    pair_summary = fields.Text('Diajukan Bersama', compute='_compute_pair')
    pair_is_discount = fields.Boolean(compute='_compute_pair')
    pair_can_decide = fields.Boolean(compute='_compute_pair')
    pair_self_warning = fields.Boolean(compute='_compute_pair')
    pair_decision_note = fields.Text('Catatan Keputusan Pasangan', compute='_compute_pair_decision_note', inverse='_inverse_pair_decision_note')

    def _pair(self):
        """Pengajuan pasangannya (sudo), atau None."""
        raise NotImplementedError

    @api.depends_context('uid')
    def _compute_pair(self):
        for rec in self:
            pair = rec._pair()
            rec.pair_summary = pair._pair_text() if pair else False
            rec.pair_is_discount = bool(pair) and pair._name == DISCOUNT
            rec.pair_can_decide = bool(pair) and pair.can_decide     # `sudo` tidak mengganti penggunanya, jadi yang dinilai tetap orang ini
            rec.pair_self_warning = rec.pair_is_discount and pair.self_warning

    def _compute_pair_decision_note(self):
        for rec in self:
            pair = rec._pair()
            rec.pair_decision_note = pair.decision_note if pair else False

    def _inverse_pair_decision_note(self):
        for rec in self:
            if rec.pair_decision_note or rec._pair():     # layar mengirim isian kosong ini juga saat permintaan biasa disimpan
                rec._my_pair().decision_note = rec.pair_decision_note

    def _my_pair(self):
        """Pasangannya dengan hak pengguna sendiri: yang bukan penyetujunya ditolak di sana."""
        self.ensure_one()
        pair = self._pair()
        if not pair:
            raise UserError(self.env._('Tidak ada pengajuan lain yang diajukan bersama ini.'))
        return pair.sudo(self.env.su)

    def action_pair_approve(self):
        return self._my_pair().decide('approve')

    def action_pair_reject(self):
        return self._my_pair().decide('reject')


class QuotationDiscount(models.Model):
    _name = DISCOUNT
    _inherit = ['clickerp.sale.request.pair', DISCOUNT]

    exception_id = fields.Many2one(EXCEPTION, 'Syarat Khusus Bersamanya', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    def _pair(self):
        return self.sudo().exception_id or None

    def _pair_text(self):
        """Untuk penyetuju syarat: harga yang diminta, tanpa batas harga, biaya, atau laba. Yang berhak melihat biaya mendapat dasar keputusannya."""
        self.ensure_one()
        money = lambda value: formatLang(self.env, value, currency_obj=self.currency_id)
        label = lambda name: dict(self._fields[name]._description_selection(self.env)).get(self[name])
        rows = [self.env._('Diskon: %s', label('state')), self.env._('Total potongan: %s', money(self.amount_cut))]
        rows += [f'{line.product_id.name}: {money(line.old_price)} → {money(line.ok_price)}' for line in self.line_ids]
        rows.append(self.env._('Alasan: %s', '. '.join(filter(None, [label('reason_code'), self.competitor_ref, self.reason_note]))))
        if self.env.user.has_group(COST):
            rows.append(self.env._('Proyeksi laba bersih: %s', money(self.net_profit)) + (self.env._(' (biaya sebagian produk belum diketahui)') if self.cost_missing else ''))
        return '\n'.join(rows)

    @api.model
    def _request(self, order, *args, **kwargs):
        request = super()._request(order, *args, **kwargs)
        waiting = order.sudo().exception_ids.filtered(lambda e: e.state in ('pending', 'approved') and not e.after_confirm)     # diskon yang diajukan ulang tetap melihat syaratnya
        if waiting and request.state == 'pending' and not request.after_confirm:
            internal(request.sudo()).write({'exception_id': waiting[0].id})
        return request


class SaleException(models.Model):
    _name = EXCEPTION
    _inherit = ['clickerp.sale.request.pair', EXCEPTION]

    discount_ids = fields.One2many(DISCOUNT, 'exception_id', 'Diskon Bersamanya', readonly=True)

    def _pair(self):
        return self.sudo().discount_ids[:1] or None     # terbaru lebih dulu

    def _pair_text(self):
        self.ensure_one()
        money = lambda value: formatLang(self.env, value, currency_obj=self.company_currency_id)
        rows = [self.env._('Syarat khusus: %s', dict(self._fields['state']._description_selection(self.env)).get(self.state)), self.summary, self.env._('Alasan: %s', self.reason_note)]
        if self.env.user.has_group(APPROVER):
            rows.append(self.env._('Piutang belum lunas: %(due)s, lewat jatuh tempo: %(late)s', due=money(self.partner_due), late=money(self.partner_overdue)))
            if self.credit_needed:
                rows.append(self.env._('Batas kredit: %(limit)s, terpakai dengan penawaran ini: %(used)s', limit=money(self.partner_credit_limit), used=money(self.partner_credit_used)))
        return '\n'.join(filter(None, rows))

    @api.model
    def _request(self, order, *args, **kwargs):
        request = super()._request(order, *args, **kwargs)
        waiting = order.sudo().discount_ids.filtered(lambda d: d.state == 'pending' and not d.after_confirm)
        if waiting and not request.after_confirm:
            internal(waiting[:1]).write({'exception_id': request.id})
        return request


class ApprovalRequest(models.Model):
    _name = 'clickerp.approval.request'
    _inherit = ['clickerp.sale.request.pair', 'clickerp.approval.request']

    def _pair(self):
        self.ensure_one()
        own = self._discounts() or self._exceptions()
        return own._pair() if own else None


class DiscountWizard(models.TransientModel):
    _inherit = 'clickerp.quotation.discount.wizard'

    terms_summary = fields.Text('Syarat yang Ikut Diajukan', compute='_compute_terms_summary')
    terms_self_approve = fields.Boolean(compute='_compute_terms_summary')     # "Ajukan & Setujui" juga memutuskan syaratnya

    @api.depends_context('uid')
    @api.depends('order_id', 'needs_approval', 'can_self_approve')
    def _compute_terms_summary(self):
        """Hanya bila harganya memang perlu disetujui; potongan yang langsung berlaku tidak menyeret pengajuan syarat."""
        for wizard in self:
            issues = wizard.needs_approval and wizard.order_id._terms_to_request()
            wizard.terms_summary = '\n'.join(wizard.order_id._control_texts(issues)) if issues else False
            wizard.terms_self_approve = bool(issues) and wizard.can_self_approve and self.env[EXCEPTION]._deciders(wizard.order_id.company_id)[0]

    def _submit(self, self_approve=False):
        self.ensure_one()
        if not self.terms_summary:
            return super()._submit(self_approve=self_approve)
        order, note = self.order_id, (self.reason_note or '').strip()
        if not note:
            raise UserError(self.env._('Tulis catatannya. Penyetuju termin, DP, dan minimum pesanan memutuskan dari catatan ini.'))
        both = self_approve and self.terms_self_approve
        result = super()._submit(self_approve=self_approve)
        discount = self.env[DISCOUNT].search([('order_id', '=', order.id)], limit=1)
        terms = self.env[EXCEPTION]._request(order, note, self_approve=both)
        internal(discount.sudo()).write({'exception_id': terms.id})
        if both:
            result['params'].update(title=self.env._('Diskon dan syarat khusus disetujui'), message=order._quote_ready_text())
            return result

        def who(request, role):
            people = request.sudo().approval_request_id.approver_ids.user_id
            return people.name if len(people) == 1 else role
        params = result['params']
        if discount.state == 'pending':
            params.update(title=self.env._('Diskon dan syarat khusus diajukan'), message=self.env._(
                'Diskon menunggu keputusan %(price)s, dan syarat khusus menunggu %(terms)s. Anda akan diberi tahu.', price=who(discount, self.env._('Penyetuju Diskon')),
                terms=who(terms, self.env._('penyetujunya'))))
        else:
            params.update(type='info', message=self.env._('Diskon sudah disetujui, dan syarat khusus menunggu keputusan %s. Anda akan diberi tahu.', who(terms, self.env._('penyetujunya'))))
        return result
