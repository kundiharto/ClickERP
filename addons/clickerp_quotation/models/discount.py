"""Pengajuan diskon dari penawaran. Satu pengajuan untuk seluruh penawaran, diputuskan sekali lewat Persetujuan ClickERP.

Yang memutuskan hanya pemegang peran Penyetuju Diskon. Pengajuannya sendiri diputuskan atasannya; tanpa atasan yang
memegang peran itu, ia memutuskan sendiri dan riwayatnya ditandai "Disetujui Sendiri".
Setelah disetujui, harga baru langsung masuk ke penawaran yang sama sebagai revisi, dan tiap baris di bawah batas mendapat
`pi.price.override` sebagai bukti yang dikenali aturan harga."""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS
from odoo.addons.clickerp_pi_core.models.util import INTERNAL, internal, is_internal
from odoo.addons.clickerp_pi_pricing.models.override import APPROVER, APPROVER_WRITABLE, COST, REASONS, TIERS

LIMIT_VIEWERS = 'clickerp_pi_core.group_pi_sales,clickerp_pi_core.group_pi_cost'
STATES = [('pending', 'Menunggu Keputusan'), ('direct', 'Langsung Berlaku'), ('approved', 'Disetujui'), ('rejected', 'Ditolak'),
          ('cancelled', 'Dibatalkan'), ('invalidated', 'Tidak Berlaku Lagi')]

# Diskon hanya diajukan dan diputuskan manusia.
WRITE_DENIED_MODELS.update({'clickerp.quotation.discount', 'clickerp.quotation.discount.line'})
WRITE_DENIED_FIELDS.setdefault('sale.order.line', set()).add('quote_cleared_price')


class QuotationDiscount(models.Model):
    _name = 'clickerp.quotation.discount'
    _description = 'Pengajuan Diskon'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'pi.sourcing.approvable']
    _order = 'id desc'

    order_id = fields.Many2one('sale.order', 'Penawaran', required=True, readonly=True, index=True, ondelete='cascade')
    order_name = fields.Char('Nomor Penawaran', related='order_id.name', related_sudo=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True)
    currency_id = fields.Many2one('res.currency', required=True, readonly=True)
    partner_id = fields.Many2one('res.partner', 'Pelanggan', readonly=True, ondelete='restrict')
    submitter_id = fields.Many2one(string='Pemohon')
    line_ids = fields.One2many('clickerp.quotation.discount.line', 'discount_id', 'Baris', readonly=True)
    reason_code = fields.Selection(REASONS, 'Alasan', readonly=True)
    reason_note = fields.Text('Catatan Pemohon', readonly=True)
    competitor_ref = fields.Char('Referensi Pesaing', readonly=True)
    tier = fields.Selection(TIERS, 'Besar Selisih', readonly=True)
    amount_cut = fields.Monetary('Total Potongan', readonly=True, help='Selisih harga lama dan baru untuk seluruh jumlah.')
    amount_new = fields.Monetary('Nilai Setelah Diskon', readonly=True, help='Hanya baris yang didiskon.')
    net_profit = fields.Monetary('Proyeksi Laba Bersih', readonly=True, groups=COST, help='Hanya baris yang didiskon dan biayanya diketahui.')
    cost_missing = fields.Boolean('Ada Biaya Belum Diketahui', readonly=True, groups=COST)
    revision = fields.Integer('Revisi', readonly=True)
    after_confirm = fields.Boolean('Setelah Konfirmasi', readonly=True, help='Diajukan dari pesanan yang sudah dikonfirmasi.')
    state = fields.Selection(STATES, 'Status', default='pending', required=True, readonly=True, index=True, tracking=True)
    decision_note = fields.Text('Catatan Keputusan')
    decided_by = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True)
    decided_at = fields.Datetime('Diputuskan Pada', readonly=True)
    self_approved = fields.Boolean('Disetujui Sendiri', readonly=True, help='Pemohon dan penyetujunya orang yang sama.')
    below_cost = fields.Boolean('Di Bawah Biaya', readonly=True, groups=COST, help='Sedikitnya satu baris dijual rugi.')
    can_decide = fields.Boolean(compute='_compute_can_decide')
    self_warning = fields.Boolean(compute='_compute_can_decide')   # pengajuan sendiri yang rugi atau biayanya belum diketahui

    @api.depends('order_id', 'partner_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.order_name or "-"} · {rec.partner_id.sudo().name or "-"}'

    @api.depends_context('uid')
    @api.depends('state', 'approval_request_id.approver_ids.status')
    def _compute_can_decide(self):
        for rec in self:
            waiting = rec.sudo().approval_request_id.approver_ids.filtered(lambda a: a.status == 'pending').user_id
            rec.can_decide = rec.state == 'pending' and self.env.user in waiting and not (
                rec.submitter_id == self.env.user and rec._approval_superior(self.env.user, rec.company_id))
            rec.self_warning = rec.can_decide and rec.submitter_id == self.env.user and (rec.sudo().below_cost or rec.sudo().cost_missing)

    # ------------------------------------------------------------------ CRUD: hanya sistem
    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Diskon diajukan dari tombol “Ajukan Diskon” di penawaran.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if set(vals) - APPROVER_WRITABLE:
                raise AccessError(self.env._('Isi pengajuan tidak dapat diubah. Ajukan diskon baru dari penawaran.'))
            if 'decision_note' in vals and self.filtered(lambda r: not r.can_decide):
                raise AccessError(self.env._('Catatan keputusan hanya dapat diisi oleh penyetuju yang sedang ditunggu.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(self.env._('Riwayat pengajuan diskon tidak dapat dihapus.'))

    # ------------------------------------------------------------------ mengajukan
    @api.model
    def _request(self, order, changes, reason=False, note=False, competitor=False, self_approve=False):
        """`changes`: [(baris penawaran, harga satuan baru, diskon % baru)]. Yang tidak perlu persetujuan langsung berlaku.
        `self_approve`: pemohon sekaligus memutuskan, hanya bila ia Penyetuju Diskon tanpa atasan yang memutuskan."""
        order.check_access('write')
        order.env.cr.execute('SELECT id FROM sale_order WHERE id = %s FOR UPDATE', [order.id])
        blocker = order._discount_blocker()
        if blocker:
            raise UserError(blocker)
        rows, tiers, profits, allowed = [], set(), [], order._discount_lines()
        currency = order.currency_id
        for line, price_unit, discount in changes:
            if line not in allowed:
                raise UserError(self.env._('Baris “%s” tidak dapat didiskon dari sini.', line.name))
            new = currency.round(price_unit * (1 - discount / 100))
            info = line._quote_limit(new)
            tiers.add(info['tier'])
            profits.append(info['profit'])
            rows.append((0, 0, {
                'order_line_id': line.id, 'product_id': line.product_id.id, 'qty': line.product_uom_qty, 'uom_id': line.product_uom_id.id,
                'old_price_unit': line.price_unit, 'old_discount': line.discount, 'old_price': line._quote_net_price(),
                'new_price_unit': price_unit, 'new_discount': discount, 'new_price': new, 'floor_price': info['limit'], 'limit_known': info['known'],
                'gap_amount': info['gap'], 'gap_pct': info['gap_pct'], 'tier': info['tier'], 'cost_known': bool(info['profit']),
                'margin_pct': float(info['profit']['margin'] * 100) if info['profit'] else 0.0,
                'net_profit': float(info['profit']['net_profit']) if info['profit'] else 0.0}))
        if not rows:
            raise UserError(self.env._('Belum ada harga yang diturunkan. Isi diskon atau harga baru pada baris yang diminta pelanggan.'))
        tier = 'l2' if 'l2' in tiers else 'l1' if 'l1' in tiers else False
        note = (note or '').strip()
        if tier and reason not in dict(REASONS):
            raise UserError(self.env._('Pilih alasan. Diskon ini di bawah batas, jadi perlu persetujuan.'))
        if tier and reason == 'other' and not note:
            raise UserError(self.env._('Tulis catatan untuk alasan “Lainnya”.'))
        company = order.company_id
        profit = company.currency_id._convert(float(sum(p['net_profit'] for p in profits if p)), currency, company, fields.Date.context_today(self))
        request = internal(self.sudo()).create({
            'order_id': order.id, 'company_id': company.id, 'currency_id': currency.id, 'partner_id': order.partner_id.id,
            'submitter_id': self.env.uid, 'after_confirm': order.state == 'sale', 'reason_code': reason or False, 'reason_note': note or False,
            'competitor_ref': (competitor or '').strip()[:200] or False, 'tier': tier, 'state': 'pending' if tier else 'direct', 'line_ids': rows,
            'amount_cut': sum((r[2]['old_price'] - r[2]['new_price']) * r[2]['qty'] for r in rows),
            'amount_new': sum(r[2]['new_price'] * r[2]['qty'] for r in rows), 'net_profit': profit, 'cost_missing': not all(profits),
            'below_cost': any(p and p['net_profit'] < 0 for p in profits)})
        if tier and self_approve:
            request.with_env(self.env)._submit_approval(only=self.env.user)
            request.with_env(self.env).decide('approve')
        elif tier:
            request.with_env(self.env)._submit_approval()
            order.message_post(body=self.env._('Diskon diajukan dan menunggu keputusan. Harganya belum berubah.') + request._rows_html())
        else:
            request._apply()
        return request.with_env(self.env)

    def _rows_html(self):
        money = lambda value: formatLang(self.env, value, currency_obj=self.currency_id)
        return Markup('<ul>%s</ul>') % Markup('').join(
            Markup('<li>%s: %s → <b>%s</b></li>') % (line.product_id.name, money(line.old_price), money(line.new_price)) for line in self.sudo().line_ids)

    # ------------------------------------------------------------------ masih cocok dengan penawarannya?
    def _mismatch(self):
        self.ensure_one()
        order, currency = self.order_id, self.currency_id
        if order.state not in (('sale',) if self.after_confirm else ('draft', 'sent')) or (self.after_confirm and order.locked) or order.partner_id != self.partner_id or order.currency_id != currency:
            return True
        return any(
            not row.order_line_id or row.order_line_id.product_id != row.product_id or row.order_line_id.product_uom_id != row.uom_id
            or row.uom_id.compare(row.order_line_id.product_uom_qty, row.qty) or currency.compare_amounts(row.order_line_id._quote_net_price(), row.old_price)
            or self.after_confirm and row.order_line_id.qty_invoiced
            for row in self.line_ids)

    def _invalidate(self):
        self.ensure_one()
        internal(self).write({'state': 'invalidated'})
        self._close_request()
        self.env['pi.decision']._log('price_override', self, 'invalidated', self.env._('Diskon %s tidak berlaku lagi', self.display_name),
                                     approval=self.approval_request_id)
        if self.order_id.state == 'sale' and not self.after_confirm:
            text = self.env._('Pengajuan diskon gugur karena penawarannya sudah dikonfirmasi dengan harga lama. Ajukan lagi dari pesanannya bila masih diperlukan.')
        else:
            text = self.env._('Pengajuan diskon gugur karena isi penawaran berubah. Ajukan lagi bila masih diperlukan.')
        self.order_id.message_post(body=text,
                                   partner_ids=self.submitter_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    def _close_request(self):
        request = self.sudo().approval_request_id
        if request.state == 'pending':
            request.approver_ids.write({'status': 'cancel'})
            request._clear_activities()
            request.state = 'cancel'

    # ------------------------------------------------------------------ kait persetujuan
    def _approval_group(self):
        return APPROVER

    def _approval_allow_self(self):
        return True

    def _approval_category(self):
        return 'clickerp_quotation.category_discount'

    def _approval_amount(self):
        return self.amount_cut

    def _approval_pending_state(self):
        return 'pending'

    def _on_approved(self, request, actor):
        if self._mismatch():
            raise UserError(self.env._('Isinya sudah berubah, difakturkan, atau dikunci sejak diajukan. Minta pemohon mengajukan ulang.'))
        self._decide('approved', request, actor)
        self._apply()

    def _on_refused(self, request, actor):
        if not (self.decision_note or '').strip():
            raise UserError(self.env._('Tulis alasan penolakan di “Catatan Keputusan”, lalu klik “Tolak”.'))
        self._decide('rejected', request, actor)
        self.order_id.message_post(
            body=self.env._('Diskon ditolak oleh %(u)s: %(n)s Harganya tidak berubah.', u=actor.name, n=self.decision_note),
            partner_ids=self.submitter_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    def _on_cancelled(self, request):
        internal(self).write({'state': 'cancelled'})
        self.order_id.message_post(body=self.env._('Pengajuan diskon ditarik.'))

    def _decide(self, state, request, actor):
        own = state == 'approved' and actor == self.submitter_id
        internal(self).write({'state': state, 'decided_by': actor.id, 'decided_at': self.env.cr.now(), 'self_approved': own})
        label = self.env._('disetujui pemohonnya sendiri') if own else self.env._('disetujui') if state == 'approved' else self.env._('ditolak')
        self.env['pi.decision']._log(
            'price_override', self, state, self.env._('Diskon %(n)s %(s)s', n=self.display_name, s=label), reason=self.decision_note,
            approval=request, user=actor, evidence={   # evidence_json hanya terbaca pemilik hak biaya
                'tier': self.tier, 'self_approved': own, 'amount_cut': self.amount_cut, 'net_profit': self.net_profit, 'cost_missing': self.cost_missing,
                'below_cost': self.below_cost,
                'lines': [{'product': l.product_id.id, 'qty': l.qty, 'from': l.old_price, 'to': l.new_price, 'floor': l.floor_price, 'gap_pct': l.gap_pct}
                          for l in self.line_ids]})

    # ------------------------------------------------------------------ menerapkan
    def _apply(self):
        """Harga baru masuk ke penawaran. Bila pelanggan sudah menerima versi lama, penawaran kembali ke draf sebagai revisi berikutnya.
        Pesanan yang sudah dikonfirmasi tetap berjalan; hanya harganya yang diganti."""
        self.ensure_one()
        order = self.order_id.sudo().with_context(discount_applying=True)
        revised = order.state == 'sent'
        if revised:
            order.action_draft()   # nomor revisi dan masa berlaku diurus `sale.order.write`
            order.quote_revision_note = self.env._('Diskon')
        for row in self.line_ids:
            override = internal(self.env['pi.price.override'].sudo()).create(row._override_values()) if row.tier else self.env['pi.price.override']
            row.order_line_id.sudo().with_context(discount_applying=True, pi_price_link=INTERNAL).write({
                'price_unit': row.new_price_unit, 'discount': row.new_discount, 'pi_price_override_id': override.id})
        internal(self).write({'revision': order.quote_revision})
        if self.self_approved:
            head = self.env._('Diskon diajukan dan disetujui sendiri oleh %s.', self.decided_by.name)
        elif self.state == 'approved':
            head = self.env._('Diskon disetujui oleh %s.', self.decided_by.name)
        else:
            head = self.env._('Diskon diterapkan. Harganya masih di atas batas, jadi tidak perlu persetujuan.')
        if self.after_confirm:
            tail = self.env._('Pesanan langsung memakai harga baru.')
        else:
            tail = self.env._('Revisi %s siap dikirim ulang.', order.quote_revision) if revised else self.env._('Penawaran siap dikirim.')
        body = Markup('<p>%s %s</p>%s') % (head, tail, self._rows_html())
        body += self._why_html()
        notify = {'partner_ids': self.submitter_id.partner_id.ids, 'message_type': 'comment', 'subtype_xmlid': 'mail.mt_note'} if self.state == 'approved' else {}
        order.message_post(body=body, **notify)

    def _why_html(self):
        """Alasan pemohon dan catatan penyetuju, supaya riwayat penawaran lengkap tanpa membuka pengajuannya."""
        reason = dict(REASONS).get(self.reason_code)
        parts = [self.env._('Alasan: %s', '. '.join(filter(None, [reason, self.competitor_ref, self.reason_note])))] if reason else []
        if self.decision_note:
            parts.append(self.env._('Catatan keputusan: %s', self.decision_note))
        return Markup('').join(Markup('<p>%s</p>') % part for part in parts)

    # ------------------------------------------------------------------ tombol
    def decide(self, decision, note=None):
        """decision: approve | reject."""
        self.ensure_one()
        self.check_access('read')
        if decision not in ('approve', 'reject'):
            raise UserError(self.env._('Keputusan tidak dikenal.'))
        if self.state != 'pending':
            raise UserError(self.env._('Pengajuan ini sudah diputuskan atau tidak berlaku lagi.'))
        if not self.can_decide:
            raise AccessError(self.env._('Anda bukan penyetuju yang ditunggu pada pengajuan ini.'))
        note = (note if note is not None else self.decision_note or '').strip()
        internal(self.sudo()).write({'decision_note': note or False})
        request = self.approval_request_id
        return request.action_approve() if decision == 'approve' else request.action_refuse()

    def action_approve(self):
        return self.decide('approve')

    def action_reject(self):
        return self.decide('reject')

    def action_cancel_request(self):
        """Pemohon menarik pengajuannya."""
        self.ensure_one()
        return self.approval_request_id.action_cancel()

    def action_open_order(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.order_id.id, 'view_mode': 'form'}


class QuotationDiscountLine(models.Model):
    _name = 'clickerp.quotation.discount.line'
    _description = 'Baris Pengajuan Diskon'

    discount_id = fields.Many2one('clickerp.quotation.discount', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='discount_id.company_id', store=True)
    currency_id = fields.Many2one(related='discount_id.currency_id')
    order_line_id = fields.Many2one('sale.order.line', readonly=True, index=True, ondelete='set null')
    product_id = fields.Many2one('product.product', 'Produk', required=True, readonly=True, ondelete='restrict')
    qty = fields.Float('Jumlah', readonly=True)
    uom_id = fields.Many2one('uom.uom', 'Satuan', readonly=True)
    old_price_unit = fields.Float(readonly=True)
    old_discount = fields.Float(readonly=True)
    old_price = fields.Monetary('Harga Lama', readonly=True)
    new_price_unit = fields.Float(readonly=True)
    new_discount = fields.Float('Disc.%', readonly=True)
    new_price = fields.Monetary('Harga Baru', readonly=True)
    limit_known = fields.Boolean('Batas Diketahui', readonly=True)
    floor_price = fields.Monetary('Batas Bawah', readonly=True, groups=LIMIT_VIEWERS, help='Bila biaya belum diketahui, pembandingnya daftar harga.')
    gap_amount = fields.Monetary('Selisih', readonly=True, groups=LIMIT_VIEWERS)
    gap_pct = fields.Float('Selisih %', readonly=True, digits=(16, 2), groups=LIMIT_VIEWERS)
    tier = fields.Selection(TIERS, 'Besar Selisih', readonly=True)
    cost_known = fields.Boolean('Biaya Diketahui', readonly=True, groups=COST)
    margin_pct = fields.Float('Proyeksi Margin %', readonly=True, digits=(16, 2), groups=COST)
    net_profit = fields.Monetary('Proyeksi Laba Bersih', readonly=True, groups=COST)

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Diskon diajukan dari tombol “Ajukan Diskon” di penawaran.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Isi pengajuan tidak dapat diubah. Ajukan diskon baru dari penawaran.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(self.env._('Riwayat pengajuan diskon tidak dapat dihapus.'))

    def _override_values(self):
        """Bukti persetujuan per baris: aturan harga hanya mengenali `pi.price.override`."""
        self.ensure_one()
        head = self.discount_id
        return {
            'discount_id': head.id, 'product_tmpl_id': self.product_id.product_tmpl_id.id, 'partner_id': head.partner_id.id, 'company_id': head.company_id.id,
            'currency_id': head.currency_id.id, 'qty': self.qty, 'uom_id': self.uom_id.id, 'requested_price': self.new_price, 'floor_price': self.floor_price,
            'gap_amount': self.gap_amount, 'gap_pct': self.gap_pct, 'cost_known': self.cost_known, 'projected_margin_pct': self.margin_pct,
            'projected_net_profit': self.net_profit, 'reason_code': head.reason_code, 'reason_note': head.reason_note, 'competitor_ref': head.competitor_ref,
            'approver_role_required': self.tier, 'state': 'approved', 'submitter_id': head.submitter_id.id, 'approval_request_id': head.approval_request_id.id,
            'approved_by': head.decided_by.id, 'approved_at': head.decided_at, 'decided_by': head.decided_by.id, 'decided_at': head.decided_at,
            'decision_note': head.decision_note}


class PriceOverride(models.Model):
    _inherit = 'pi.price.override'

    discount_id = fields.Many2one('clickerp.quotation.discount', 'Pengajuan Diskon', readonly=True, index=True, ondelete='restrict')

    @api.depends('discount_id')
    def _compute_display_name(self):
        super()._compute_display_name()
        for rec in self.filtered('discount_id'):
            rec.display_name = f'{rec.product_tmpl_id.name or "-"} · {rec.discount_id.sudo().order_name or "-"}'


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    discount_id = fields.Many2one('clickerp.quotation.discount', 'Pengajuan Diskon', compute='_compute_discount_id', compute_sudo=True,
                                  search='_search_discount_id')
    discount_currency_id = fields.Many2one(related='discount_id.currency_id', string='Mata Uang Diskon')
    discount_partner_id = fields.Many2one(related='discount_id.partner_id', string='Pelanggan Diskon')
    discount_reason_code = fields.Selection(related='discount_id.reason_code', string='Alasan Diskon')
    discount_reason_note = fields.Text(related='discount_id.reason_note', string='Catatan Pemohon Diskon')
    discount_competitor_ref = fields.Char(related='discount_id.competitor_ref', string='Referensi Pesaing Diskon')
    discount_tier = fields.Selection(related='discount_id.tier', string='Besar Selisih Diskon')
    discount_line_ids = fields.One2many(related='discount_id.line_ids', string='Baris Diskon')
    discount_amount_cut = fields.Monetary(related='discount_id.amount_cut', string='Total Potongan', currency_field='discount_currency_id')
    discount_net_profit = fields.Monetary(related='discount_id.net_profit', string='Proyeksi Laba Bersih Diskon', currency_field='discount_currency_id', groups=COST)
    discount_cost_missing = fields.Boolean(related='discount_id.cost_missing', string='Ada Biaya Diskon Belum Diketahui', groups=COST)
    discount_decision_note = fields.Text('Catatan Keputusan Diskon', compute='_compute_discount_decision_note', inverse='_inverse_discount_decision_note')

    @api.depends('res_model', 'res_id')
    def _compute_discount_id(self):
        for rec in self:
            rec.discount_id = rec.res_id if rec.res_model == 'clickerp.quotation.discount' else False

    @api.model
    def _search_discount_id(self, operator, value):
        return [('res_model', '=', 'clickerp.quotation.discount'), ('res_id', operator, value)]

    @api.depends('discount_id.decision_note')
    def _compute_discount_decision_note(self):
        for rec in self:
            rec.discount_decision_note = rec.discount_id.sudo().decision_note

    def _inverse_discount_decision_note(self):
        for rec in self.filtered('discount_id'):
            rec.discount_id.decision_note = rec.discount_decision_note   # hak penyetuju diperiksa di model pengajuan

    def _discounts(self):
        return self.env['clickerp.quotation.discount'].sudo().browse(
            self.filtered(lambda r: r.res_model == 'clickerp.quotation.discount').mapped('res_id')).exists()

    def action_cancel(self):
        discounts = self._discounts()
        if discounts.filtered(lambda d: d.state != 'pending'):
            raise UserError(self.env._('Keputusan diskon tidak dapat dibatalkan dari sini. Ubah harga di penawaran, atau ajukan diskon baru.'))
        result = super().action_cancel()
        for discount in discounts:
            discount._on_cancelled(discount.approval_request_id)
        return result

    def action_withdraw(self):
        if self._discounts().filtered(lambda d: d.state != 'pending'):
            raise UserError(self.env._('Keputusan diskon sudah tercatat. Penjualan perlu mengajukan ulang untuk keputusan baru.'))
        return super().action_withdraw()

    def action_draft(self):
        if self._discounts():
            raise UserError(self.env._('Ajukan ulang diskon dari penawaran; permintaan lama tidak dapat dibuka lagi.'))
        return super().action_draft()
