"""Persetujuan harga di bawah batas. Memakai mesin Persetujuan ClickERP lewat pola `pi.sourcing.approvable`:
hanya pemegang peran Penyetuju Diskon yang memutuskan. Pengajuannya sendiri diputuskan atasannya; tanpa atasan yang memegang peran itu,
ia memutuskan sendiri dan itu ditandai. Persetujuan paksa tidak berlaku,
keputusan dicatat di pi.decision."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from ..lib.calculator import D, ZERO, override_tier

COST = 'clickerp_pi_core.group_pi_cost'
TIERS = [('l1', 'Sampai 5% di bawah batas'), ('l2', 'Lebih dari 5%, rugi, atau biaya belum diketahui')]   # hanya keterangan; penyetujunya sama
APPROVER = 'clickerp_pi_pricing.group_discount_approver'
REASONS = [('competitor', 'Menyamai harga pesaing'), ('strategic', 'Pelanggan atau proyek strategis'), ('volume', 'Jumlah besar / kontrak'),
           ('clearance', 'Menghabiskan stok'), ('relationship', 'Menjaga hubungan pelanggan'), ('other', 'Lainnya (tulis di catatan)')]
STATES = [('pending', 'Menunggu Keputusan'), ('approved', 'Disetujui'), ('rejected', 'Ditolak'), ('cancelled', 'Dibatalkan'),
          ('invalidated', 'Tidak Berlaku Lagi')]
APPROVER_WRITABLE = {'decision_note', 'message_follower_ids', 'activity_ids', 'message_ids', 'message_main_attachment_id'}


class PriceOverride(models.Model):
    _name = 'pi.price.override'
    _description = 'Override Harga'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'pi.sourcing.approvable']
    _order = 'id desc'

    line_id = fields.Many2one('pi.inquiry.line', 'Baris Inquiry', readonly=True, index=True, ondelete='set null')
    inquiry_id = fields.Many2one('pi.inquiry', 'Inquiry', readonly=True, index=True, ondelete='set null')
    recommendation_id = fields.Many2one('pi.price.recommendation', 'Perhitungan', readonly=True, ondelete='restrict')
    product_tmpl_id = fields.Many2one('product.template', 'Produk', readonly=True, ondelete='restrict')
    partner_id = fields.Many2one('res.partner', 'Pelanggan', readonly=True, ondelete='set null')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True)
    currency_id = fields.Many2one('res.currency', required=True, readonly=True)
    submitter_id = fields.Many2one(string='Pemohon')
    qty = fields.Float('Jumlah', readonly=True)
    uom_id = fields.Many2one('uom.uom', 'Satuan', readonly=True)
    min_qty = fields.Float('Minimal Jumlah', digits='Product Unit', readonly=True, help='Harga ini berlaku mulai jumlah ini. 0: hanya untuk jumlah yang diajukan.')
    max_qty = fields.Float('Maksimal Jumlah', digits='Product Unit', readonly=True, help='0: tanpa batas atas.')
    requested_price = fields.Monetary('Harga Diminta', readonly=True)
    ok_price = fields.Monetary('Harga Disetujui', help='Diisi harga yang diminta. Penyetuju boleh menaikkannya; harga itu langsung masuk ke barisnya.')
    changed = fields.Boolean('Disetujui dengan Perubahan', compute='_compute_changed')
    floor_price = fields.Monetary('Batas Bawah', readonly=True)
    gap_amount = fields.Monetary('Selisih', readonly=True)
    gap_pct = fields.Float('Selisih %', readonly=True, digits=(16, 2))
    cost_known = fields.Boolean('Biaya Diketahui', readonly=True, groups=COST)
    projected_margin_pct = fields.Float('Proyeksi Margin %', readonly=True, digits=(16, 2), groups=COST)
    projected_net_profit = fields.Monetary('Proyeksi Laba Bersih', readonly=True, groups=COST, help='Untuk seluruh jumlah pada baris ini.')
    reason_code = fields.Selection(REASONS, 'Alasan', required=True, readonly=True)
    reason_note = fields.Text('Catatan Pemohon', readonly=True)
    competitor_ref = fields.Char('Referensi Pesaing', readonly=True)
    approver_role_required = fields.Selection(TIERS, 'Besar Selisih', required=True, readonly=True)
    state = fields.Selection(STATES, 'Status', default='pending', required=True, readonly=True, index=True, tracking=True, copy=False)
    decision_note = fields.Text('Catatan Keputusan')
    decided_by = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True, copy=False)
    decided_at = fields.Datetime('Diputuskan Pada', readonly=True, copy=False)
    self_approved = fields.Boolean('Disetujui Sendiri', readonly=True, copy=False, help='Pemohon dan penyetujunya orang yang sama.')
    can_decide = fields.Boolean(compute='_compute_can_decide')
    self_warning = fields.Boolean(compute='_compute_can_decide')   # pengajuan sendiri yang rugi atau biayanya belum diketahui

    @api.depends('product_tmpl_id', 'inquiry_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.product_tmpl_id.name or "-"} · {rec.inquiry_id.sudo().name or "-"}'

    @api.depends_context('uid')
    @api.depends('state', 'approval_request_id.approver_ids.status')
    def _compute_can_decide(self):
        for rec in self:
            waiting = rec.sudo().approval_request_id.approver_ids.filtered(lambda a: a.status == 'pending').user_id
            rec.can_decide = rec.state == 'pending' and self.env.user in waiting and not (
                rec.submitter_id == self.env.user and rec._approval_superior(self.env.user, rec.company_id))
            rec.self_warning = rec.can_decide and rec.submitter_id == self.env.user and rec._without_profit()

    @api.depends('ok_price', 'requested_price')
    def _compute_changed(self):
        for rec in self:
            rec.changed = bool(rec.ok_price and rec.currency_id and rec.currency_id.compare_amounts(rec.ok_price, rec.requested_price))

    def _price(self):
        """Harga terendah yang disetujui. Override dari pengajuan diskon tidak mengisi `ok_price`."""
        self.ensure_one()
        return self.ok_price or self.requested_price

    def _without_profit(self):
        rec = self.sudo()
        return not rec.cost_known or rec.projected_net_profit < 0

    # ------------------------------------------------------------------ CRUD: hanya sistem
    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Override harga diajukan dari Rincian Harga pada baris Inquiry.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if set(vals) - APPROVER_WRITABLE - {'ok_price'}:
                raise AccessError(self.env._('Isi override tidak dapat diubah. Ajukan override baru dari baris Inquiry.'))
            if 'decision_note' in vals and self.filtered(lambda r: not r.can_decide):
                raise AccessError(self.env._('Catatan keputusan hanya dapat diisi oleh penyetuju yang sedang ditunggu.'))
            if 'ok_price' in vals:
                if self.filtered(lambda r: not r.can_decide or not r.line_id):
                    raise AccessError(self.env._('Harga yang disetujui hanya dapat diubah oleh penyetuju yang sedang ditunggu.'))
                if self.filtered(lambda r: r.currency_id.compare_amounts(vals['ok_price'], r.requested_price) < 0):
                    raise UserError(self.env._('Harga yang disetujui tidak boleh lebih rendah dari yang diminta.'))
                result = super().write(vals)
                for rec in self:
                    internal(rec.sudo()).write(rec._impact(rec.ok_price))
                return result
        return super().write(vals)

    def _impact(self, price):
        """Selisih ke batas dan proyeksi laba pada harga ini, dengan jumlah dan biaya baris Inquiry-nya sekarang."""
        self.ensure_one()
        rec, Service = self.sudo(), self.env['pi.pricing.service']
        ctx = rec.line_id._pricing_context()
        res = Service._calculate(ctx)
        profit = Service._profit_at(res, D(price), ctx['qty'])
        gap, gap_pct, tier = override_tier(D(price), D(rec.floor_price), profit['net_profit'] if profit else D(-1))
        return {'gap_amount': float(max(gap, ZERO)), 'gap_pct': float(max(gap_pct, ZERO) * 100), 'cost_known': bool(profit), 'projected_margin_pct': float(profit['margin'] * 100) if profit else 0.0,
                'projected_net_profit': float(profit['net_profit']) if profit else 0.0, 'approver_role_required': tier or rec.approver_role_required}

    @api.onchange('ok_price')
    def _onchange_ok_price(self):
        if self.ok_price and self.line_id and self.can_decide:
            impact = self._origin._impact(self.ok_price)
            self.update({name: value for name, value in impact.items() if self.has_field_access(self._fields[name], 'read')})

    def unlink(self):
        raise AccessError(self.env._('Riwayat override harga tidak dapat dihapus.'))

    # ------------------------------------------------------------------ mengajukan
    @api.model
    def _request(self, line, values):
        rec = line.sudo()
        reason = values.get('reason_code')
        note = (values.get('reason_note') or '').strip()
        if reason not in dict(REASONS):
            raise UserError(self.env._('Pilih alasan pengajuan.'))
        if reason == 'other' and not note:
            raise UserError(self.env._('Tulis catatan untuk alasan "Lainnya".'))
        if rec.price_override_id.state == 'pending':
            raise UserError(self.env._('Pengajuan untuk harga ini sudah menunggu keputusan.'))
        Service = self.env['pi.pricing.service']
        ctx = line._pricing_context()
        res, price = Service._calculate(ctx), D(rec.selected_unit_price)
        profit = Service._profit_at(res, price, ctx['qty'])
        # Biaya tidak diketahui → dampak laba tidak diketahui → tingkat tertinggi.
        gap, gap_pct, tier = override_tier(price, res['floor_price'], profit['net_profit'] if profit else D(-1))
        override = internal(self.sudo()).create({
            'line_id': line.id, 'inquiry_id': rec.inquiry_id.id, 'recommendation_id': rec.latest_recommendation_id.id,
            'product_tmpl_id': rec.product_tmpl_id.id, 'partner_id': ctx['partner'].id, 'company_id': ctx['company'].id,
            'currency_id': ctx['currency'].id, 'qty': float(ctx['qty']), 'uom_id': ctx['uom'].id, 'requested_price': float(price), 'ok_price': float(price),
            'floor_price': float(res['floor_price']), 'gap_amount': float(gap), 'gap_pct': float(gap_pct * 100), 'cost_known': bool(profit),
            'projected_margin_pct': float(profit['margin'] * 100) if profit else 0.0,
            'projected_net_profit': float(profit['net_profit']) if profit else 0.0, 'reason_code': reason, 'reason_note': note or False,
            'competitor_ref': (values.get('competitor_ref') or '').strip()[:200] or False, 'approver_role_required': tier})
        line._pricing_store({'price_override_id': override.id})
        if values.get('approve'):
            override.with_env(self.env)._submit_approval(only=self.env.user)
            override.with_env(self.env).decide('approve')
            return override
        override.with_env(self.env)._submit_approval()
        rec.inquiry_id.message_post(body=self.env._('Persetujuan harga %(p)s diminta untuk "%(l)s" (batas %(f)s).', p=line._pricing_money(price),
                                                    f=line._pricing_money(res['floor_price']), l=rec.name))
        return override

    # ------------------------------------------------------------------ masih berlaku?
    def _allows_qty(self, qty):
        """Jumlah (dalam satuan yang disetujui) masih di dalam yang disetujui."""
        self.ensure_one()
        if not self.min_qty:
            return D(self.qty) == D(qty)
        return self.uom_id.compare(qty, self.min_qty) >= 0 and (not self.max_qty or self.uom_id.compare(qty, self.max_qty) <= 0)

    def _covers(self, res, price, ctx):
        """Persetujuan hanya untuk produk, jumlah, dan satuan yang sama; harga tidak lebih rendah; selisih ke batas tidak melebar."""
        if not self or self.state != 'approved':
            return False
        return self._still_applies(res, price, ctx)

    def _still_applies(self, res, price, ctx):
        self.ensure_one()
        rec = self.sudo()
        floor = res['floor_price']
        return bool(price and rec.product_tmpl_id == ctx['product'] and rec.partner_id == ctx['partner'] and rec.uom_id == ctx['uom']
                    and D(rec.qty) == ctx['qty'] and price >= D(rec._price())
                    and max(floor - price, ZERO) <= D(rec.gap_amount))

    def _sync(self, res, price, ctx):
        """Batalkan persetujuan (atau pengajuan) yang tidak lagi cocok dengan baris. Mengembalikan override yang tetap tertaut."""
        if not self or self.state not in ('pending', 'approved') or self._still_applies(res, price, ctx):
            return self
        rec = self.sudo()
        waiting = rec.state == 'pending'
        internal(rec).write({'state': 'invalidated'})
        if waiting:
            rec._close_request()
        rec.message_post(body=self.env._('Tidak berlaku lagi: harga, jumlah, pelanggan, atau biaya berubah sejak diajukan.'))
        rec.inquiry_id.message_post(body=self.env._('Persetujuan harga untuk "%s" tidak berlaku lagi karena harga, jumlah, pelanggan, atau biaya berubah. '
                                                    'Ajukan ulang bila harganya masih di bawah batas.', rec.line_id.name))
        self.env['pi.decision']._log('price_override', rec, 'invalidated', self.env._('%s tidak berlaku lagi', rec.display_name),
                                     approval=rec.approval_request_id)
        return self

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
        return 'clickerp_pi_pricing.category_price_override'

    def _approval_amount(self):
        return self.requested_price

    def _approval_pending_state(self):
        return 'pending'

    def _on_approved(self, request, actor):
        self._decide('approved', request, actor)

    def _on_refused(self, request, actor):
        self._decide('rejected', request, actor)

    def _on_cancelled(self, request):
        internal(self).write({'state': 'cancelled'})

    def _decide(self, state, request, actor):
        if state == 'rejected' and not (self.decision_note or '').strip():
            raise UserError(self.env._('Tulis alasan penolakan di "Catatan Keputusan", lalu klik "Tolak".'))
        own = state == 'approved' and actor == self.submitter_id
        internal(self).write({'state': state, 'decided_by': actor.id, 'decided_at': self.env.cr.now(), 'self_approved': own})
        changed = state == 'approved' and self.changed
        label = self.env._('diajukan dan disetujui sendiri') if own else self.env._('ditolak') if state != 'approved' else self.env._('disetujui dengan perubahan') if changed else self.env._('disetujui')
        self.env['pi.decision']._log(
            'price_override', self, state, self.env._('Override %(n)s %(s)s', n=self.display_name, s=label), reason=self.decision_note,
            approval=request, user=actor, evidence={   # evidence_json hanya terbaca pemilik hak biaya
                'requested_price': self.requested_price, 'ok_price': self._price(), 'floor_price': self.floor_price, 'gap_pct': self.gap_pct, 'tier': self.approver_role_required,
                'self_approved': own,
                'margin_pct': self.projected_margin_pct if self.cost_known else None,
                'net_profit': self.projected_net_profit if self.cost_known else None})
        why = ' '.join(filter(None, [self.env._('Alasan: %s.', '. '.join(filter(None, [dict(REASONS)[self.reason_code], self.competitor_ref, self.reason_note]))),
                                     self.decision_note]))
        money, line = self.line_id._pricing_money, self.line_id.sudo()
        shown = money(self._price() if state == 'approved' else self.requested_price)
        if changed:
            shown = self.env._('%(b)s (diminta %(a)s)', a=money(self.requested_price), b=shown)
            self.env['clickerp.approval.change']._log(self, [(self.env._('Harga'), money(self.requested_price), money(self.ok_price), 'up')], actor, self.submitter_id, self.decision_note)
            if line.price_override_id == self and not line.sale_line_id:
                line._pricing_store({'selected_unit_price': self.ok_price, 'price_source': 'manual'})
        self.inquiry_id.message_post(
            body=self.env._('Harga %(p)s untuk "%(l)s" %(s)s oleh %(u)s. %(n)s', p=shown,
                            l=self.line_id.name or self.product_tmpl_id.name, s=label, u=actor.name, n=why),
            partner_ids=self.submitter_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')
        if self.line_id.price_override_id == self:
            self.line_id._pricing_run()

    # ------------------------------------------------------------------ keputusan
    def decide(self, decision, note=None):
        """decision: approve | reject."""
        self.ensure_one()
        self.check_access('read')
        if decision not in ('approve', 'reject'):
            raise UserError(self.env._('Keputusan tidak dikenal.'))
        if self.state != 'pending':
            raise UserError(self.env._('Pengajuan ini sudah diputuskan atau tidak berlaku lagi.'))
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

    def action_open_line(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'pi.inquiry', 'res_id': self.inquiry_id.id, 'view_mode': 'form'}

    def _panel_data(self):
        if not self:
            return False
        rec = self.sudo()
        return {'id': rec.id, 'state': rec.state, 'state_label': dict(STATES)[rec.state], 'tier': dict(TIERS)[rec.approver_role_required],
                'price_display': rec.line_id._pricing_money(rec.requested_price), 'decision_note': rec.decision_note or '',
                'decided_by': rec.decided_by.name or '', 'self_approved': rec.self_approved, 'approvers': rec.approval_request_id.approver_ids.user_id.mapped('name') if rec.state == 'pending' else []}


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    price_override_id = fields.Many2one('pi.price.override', 'Override Harga', compute='_compute_price_override_id', compute_sudo=True,
                                        search='_search_price_override_id')
    price_currency_id = fields.Many2one(related='price_override_id.currency_id')
    price_partner_id = fields.Many2one(related='price_override_id.partner_id', string='Pelanggan')
    price_reason_code = fields.Selection(related='price_override_id.reason_code', string='Alasan')
    price_reason_note = fields.Text(related='price_override_id.reason_note', string='Catatan Pemohon')
    price_competitor_ref = fields.Char(related='price_override_id.competitor_ref', string='Referensi Pesaing')
    price_requested = fields.Monetary(related='price_override_id.requested_price', string='Harga Diminta', currency_field='price_currency_id')
    price_floor = fields.Monetary(related='price_override_id.floor_price', string='Batas Bawah', currency_field='price_currency_id')
    price_gap_pct = fields.Float(related='price_override_id.gap_pct', string='Selisih %')
    price_tier = fields.Selection(related='price_override_id.approver_role_required', string='Besar Selisih')
    price_cost_known = fields.Boolean(related='price_override_id.cost_known', string='Biaya Diketahui', groups=COST)
    price_margin_pct = fields.Float(related='price_override_id.projected_margin_pct', string='Proyeksi Margin %', groups=COST)
    price_net_profit = fields.Monetary(related='price_override_id.projected_net_profit', string='Proyeksi Laba Bersih',
                                       currency_field='price_currency_id', groups=COST)
    price_decision_note = fields.Text('Catatan Keputusan', compute='_compute_price_decision_note', inverse='_inverse_price_decision_note')

    @api.depends('res_model', 'res_id')
    def _compute_price_override_id(self):
        for rec in self:
            rec.price_override_id = rec.res_id if rec.res_model == 'pi.price.override' else False

    @api.model
    def _search_price_override_id(self, operator, value):
        return [('res_model', '=', 'pi.price.override'), ('res_id', operator, value)]

    @api.depends('price_override_id.decision_note')
    def _compute_price_decision_note(self):
        for rec in self:
            rec.price_decision_note = rec.price_override_id.sudo().decision_note

    def _inverse_price_decision_note(self):
        for rec in self:
            if rec.price_override_id:
                rec.price_override_id.decision_note = rec.price_decision_note   # hak penyetuju diperiksa di model override

    def _pricing_overrides(self):
        return self.env['pi.price.override'].sudo().browse(self.filtered(lambda r: r.res_model == 'pi.price.override').mapped('res_id')).exists()

    def action_cancel(self):
        overrides = self._pricing_overrides()
        if overrides.filtered(lambda o: o.state in ('approved', 'rejected', 'invalidated')):
            raise UserError(self.env._('Keputusan override harga tidak dapat dibatalkan dari sini. Ubah harga pada baris Inquiry, lalu ajukan ulang bila perlu.'))
        res = super().action_cancel()
        for override in overrides.filtered(lambda o: o.state == 'pending'):
            override._on_cancelled(override.approval_request_id)
        return res

    def action_withdraw(self):
        if self._pricing_overrides().filtered(lambda o: o.state != 'pending'):
            raise UserError(self.env._('Keputusan override harga sudah tercatat. Penjualan perlu mengajukan ulang untuk keputusan baru.'))
        return super().action_withdraw()

    def action_draft(self):
        if self._pricing_overrides():
            raise UserError(self.env._('Ajukan ulang override harga dari baris Inquiry; permintaan lama tidak dapat dibuka lagi.'))
        return super().action_draft()


class Decision(models.Model):
    _inherit = 'pi.decision'

    decision_type = fields.Selection(selection_add=[('price_override', 'Override Harga')], ondelete={'price_override': 'cascade'})
