"""Pengajuan diskon dari penawaran. Satu pengajuan untuk seluruh penawaran, diputuskan sekali lewat Persetujuan ClickERP.

Yang memutuskan hanya pemegang peran Penyetuju Diskon. Pengajuannya sendiri diputuskan atasannya; tanpa atasan yang
memegang peran itu, ia memutuskan sendiri dan riwayatnya ditandai "Disetujui Sendiri".
Penyetuju boleh mengubah harga dan jumlah minimalnya sebelum menyetujui; yang diminta dan yang disetujui sama-sama tersimpan, dan yang
disetujui itulah yang mengikat: sales boleh menaikkan harga atau jumlah, tetapi tidak menurunkannya tanpa pengajuan baru.
Setelah disetujui, harga baru langsung masuk ke penawaran yang sama sebagai revisi, dan tiap baris di bawah batas mendapat
`pi.price.override` sebagai bukti yang dikenali aturan harga."""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_compare
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS
from odoo.addons.clickerp_pi_core.models.util import INTERNAL, internal, is_internal
from odoo.addons.clickerp_pi_pricing.models.override import APPROVER, APPROVER_WRITABLE, COST, REASONS, TIERS

LIMIT_VIEWERS = 'clickerp_pi_core.group_pi_sales,clickerp_pi_core.group_pi_cost'
DECIDER = {'ok_price', 'ok_discount', 'ok_min_qty', 'ok_max_qty'}      # yang boleh diubah penyetuju di tiap baris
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
    changed = fields.Boolean('Disetujui dengan Perubahan', readonly=True, help='Harga atau jumlah yang disetujui berbeda dari yang diminta.')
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
            # Isi barisnya diperiksa di baris itu sendiri; menambah atau menghapus baris tetap ditolak di sana.
            if set(vals) - APPROVER_WRITABLE - {'line_ids'}:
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
                'net_profit': float(info['profit']['net_profit']) if info['profit'] else 0.0,
                'ok_price': new, 'ok_discount': line._quote_discount_of(price_unit, new), 'ok_min_qty': line.product_uom_qty,
                'ok_max_qty': line.product_uom_qty if info['profit'] and info['profit']['net_profit'] < 0 else 0.0}))
        if not rows:
            raise UserError(self.env._('Belum ada harga yang diturunkan. Isi diskon atau harga baru pada baris yang diminta pelanggan.'))
        tier = 'l2' if 'l2' in tiers else 'l1' if 'l1' in tiers else False
        note = (note or '').strip()
        if tier and reason not in dict(REASONS):
            raise UserError(self.env._('Pilih alasan. Diskon ini di bawah batas, jadi perlu persetujuan.'))
        if tier and reason == 'other' and not note:
            raise UserError(self.env._('Tulis catatan untuk alasan “Lainnya”.'))
        company = order.company_id
        request = internal(self.sudo()).create({
            'order_id': order.id, 'company_id': company.id, 'currency_id': currency.id, 'partner_id': order.partner_id.id,
            'submitter_id': self.env.uid, 'after_confirm': order.state == 'sale', 'reason_code': reason or False, 'reason_note': note or False,
            'competitor_ref': (competitor or '').strip()[:200] or False, 'tier': tier, 'state': 'pending' if tier else 'direct', 'line_ids': rows,
            'cost_missing': not all(profits)})
        request._sum_up()
        if tier and self_approve:
            request.with_env(self.env)._submit_approval(only=self.env.user)
            request.with_env(self.env).decide('approve')
        elif tier:
            request.with_env(self.env)._submit_approval()
            order.message_post(body=self.env._('Diskon diajukan dan menunggu keputusan. Harganya belum berubah.') + request._rows_html())
        else:
            request._apply()
        return request.with_env(self.env)

    def _sum_up(self):
        """Total, laba, dan besar selisih menurut angka yang (akan) disetujui."""
        for rec in self.sudo():
            lines, company = rec.line_ids, rec.company_id
            tiers = set(lines.mapped('tier'))
            internal(rec).write({
                'amount_cut': sum((line.old_price - line.ok_price) * line._ok_qty() for line in lines), 'amount_new': sum(line.ok_price * line._ok_qty() for line in lines),
                'net_profit': company.currency_id._convert(sum(line.net_profit for line in lines if line.cost_known), rec.currency_id, company, fields.Date.context_today(self)),
                'below_cost': any(line.cost_known and line.net_profit < 0 for line in lines), 'changed': any(line._ok_changed() for line in lines),
                **({'tier': 'l2' if 'l2' in tiers else 'l1' if 'l1' in tiers else rec.tier} if rec.state == 'pending' else {})})

    def _rows_html(self, rows=None):
        money = lambda value: formatLang(self.env, value, currency_obj=self.currency_id)
        items = []
        for line in (self.line_ids if rows is None else rows).sudo():
            item = Markup('<li>%s: %s → <b>%s</b>') % (line.product_id.name, money(line.old_price), money(line.ok_price))
            if self.state == 'approved':
                item += Markup(' (%s)') % line._ok_text()
            items.append(item + Markup('</li>'))
        return Markup('<ul>%s</ul>') % Markup('').join(items)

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
        self.line_ids._check_ok()
        self._decide('approved', request, actor)
        rows, money = [], lambda value: formatLang(self.env, value, currency_obj=self.currency_id)
        for line in self.line_ids.filtered(lambda row: row._ok_changed()):
            rows += [(self.env._('Harga %s', line.product_id.name), money(line.new_price), money(line.ok_price), 'up' if line.ok_price > line.new_price else 'down'),
                     (self.env._('Jumlah minimal %s', line.product_id.name), formatLang(self.env, line.qty, digits=0), formatLang(self.env, line.ok_min_qty, digits=0), 'up' if line.ok_min_qty > line.qty else 'down')]
        self.env['clickerp.approval.change']._log(self, rows, actor, self.submitter_id, self.decision_note)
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
        label = self.env._('disetujui pemohonnya sendiri') if own else self.env._('ditolak') if state != 'approved' \
            else self.env._('disetujui dengan perubahan') if self.changed else self.env._('disetujui')
        self.env['pi.decision']._log(
            'price_override', self, state, self.env._('Diskon %(n)s %(s)s', n=self.display_name, s=label), reason=self.decision_note,
            approval=request, user=actor, evidence={   # evidence_json hanya terbaca pemilik hak biaya
                'tier': self.tier, 'self_approved': own, 'amount_cut': self.amount_cut, 'net_profit': self.net_profit, 'cost_missing': self.cost_missing,
                'below_cost': self.below_cost,
                'lines': [{'product': l.product_id.id, 'qty': l.qty, 'from': l.old_price, 'asked': l.new_price, 'to': l.ok_price, 'min_qty': l.ok_min_qty,
                           'max_qty': l.ok_max_qty, 'floor': l.floor_price, 'gap_pct': l.gap_pct}
                          for l in self.line_ids]})

    # ------------------------------------------------------------------ menerapkan
    def _apply(self, rows=None):
        """Harga yang disetujui masuk ke penawaran. Bila pelanggan sudah menerima versi lama, penawaran kembali ke draf sebagai revisi berikutnya.
        Pesanan yang sudah dikonfirmasi tetap berjalan; hanya harganya yang diganti.

        Baris yang jumlahnya di luar jumlah yang disetujui belum memakai harga itu; sales memakainya lewat “Pakai Harga Disetujui” (`rows`),
        yang sekaligus menyesuaikan jumlahnya."""
        self.ensure_one()
        order = self.order_id.sudo().with_context(discount_applying=True)
        chosen = rows is not None
        ready = rows if chosen else self.line_ids.filtered(lambda r: self.state == 'direct' or r._fits(r.qty))
        waiting = self.line_ids.filtered(lambda r: not r.applied) - ready
        revised = bool(ready) and order.state == 'sent'
        if revised:
            order.action_draft()   # nomor revisi dan masa berlaku diurus `sale.order.write`
            order.quote_revision_note = self.env._('Diskon')
        for row in ready:
            override = internal(self.env['pi.price.override'].sudo()).create(row._override_values()) if row.tier else self.env['pi.price.override']
            price_unit, discount = row._ok_terms()
            values = {'price_unit': price_unit, 'discount': discount, 'pi_price_override_id': override.id}
            line = row.order_line_id.sudo().with_context(discount_applying=True, pi_price_link=INTERNAL)
            if chosen and not row._fits(line.product_uom_qty):
                values['product_uom_qty'] = row._nearest(line.product_uom_qty)
            line.write(values)
        internal(ready).write({'applied': True})
        internal(self).write({'revision': order.quote_revision})
        if chosen:
            head = self.env._('Harga yang disetujui %s dipakai.', self.decided_by.name)
        elif self.self_approved:
            head = self.env._('Diskon diajukan dan disetujui sendiri oleh %s.', self.decided_by.name)
        elif self.state == 'approved':
            head = self.env._('Diskon disetujui dengan perubahan oleh %s.', self.decided_by.name) if self.changed else self.env._('Diskon disetujui oleh %s.', self.decided_by.name)
        else:
            head = self.env._('Diskon diterapkan. Harganya masih di atas batas, jadi tidak perlu persetujuan.')
        tail = [] if not ready else [self.env._('Pesanan langsung memakai harga baru.') if self.after_confirm or order.state == 'sale' else order._quote_ready_text(revised)]
        if waiting and not chosen:
            tail.append(self.env._('Jumlah %s belum memenuhi yang disetujui, jadi harganya belum berubah. Klik “Pakai Harga Disetujui” untuk menyesuaikan jumlahnya.',
                                   ', '.join(waiting.product_id.mapped('name'))))
        body = Markup('<p>%s %s</p>%s') % (head, ' '.join(tail), self._rows_html(ready if chosen else None))
        body += self._why_html()
        notify = {'partner_ids': self.submitter_id.partner_id.ids, 'message_type': 'comment', 'subtype_xmlid': 'mail.mt_note'} if self.state == 'approved' and not chosen else {}
        order.message_post(body=body, author_id=self.env.user.partner_id.id, **notify)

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
    ok_price = fields.Monetary('Harga Disetujui', help='Diisi harga yang diminta. Penyetuju boleh mengubahnya.')
    ok_discount = fields.Float('Disc.% Disetujui', digits='Discount')
    ok_min_qty = fields.Float('Min. Jumlah', digits='Product Unit', help='Harga ini berlaku mulai jumlah ini. Pesanan yang kurang dari ini tidak dapat memakainya.')
    ok_max_qty = fields.Float('Maks. Jumlah', digits='Product Unit', help='0: tanpa batas atas.')
    applied = fields.Boolean('Sudah Dipakai', readonly=True, help='Harga yang disetujui sudah masuk ke penawaran atau pesanannya.')

    # ------------------------------------------------------------------ angka yang disetujui
    def _ok_changed(self):
        self.ensure_one()
        return bool(self.currency_id.compare_amounts(self.ok_price, self.new_price) or self.uom_id.compare(self.ok_min_qty, self.qty) or self.ok_max_qty and self.uom_id.compare(self.ok_max_qty, self.qty))

    def _ok_qty(self):
        """Jumlah untuk menghitung dampaknya: jumlah di penawaran, atau yang diwajibkan penyetuju bila lebih banyak."""
        self.ensure_one()
        return max(self.qty, self.ok_min_qty)

    def _ok_terms(self):
        """(harga satuan, diskon %) yang ditulis ke penawaran. Persennya dipakai bila hasilnya persis, supaya harga asal tetap terlihat pelanggan."""
        self.ensure_one()
        if not self.currency_id.compare_amounts(self.ok_price, self.new_price):
            return self.new_price_unit, self.new_discount
        exact = self.old_price_unit and not self.currency_id.compare_amounts(self.old_price_unit * (1 - self.ok_discount / 100), self.ok_price)
        return (self.old_price_unit, self.ok_discount) if exact else (self.ok_price, 0.0)

    def _ok_text(self):
        self.ensure_one()
        number = lambda qty: f'{qty:.4f}'.rstrip('0').rstrip('.')
        text = self.env._('minimal %(q)s %(u)s', q=number(self.ok_min_qty), u=self.uom_id.name)
        if self.ok_max_qty:
            text = self.env._('%(min)s, maksimal %(max)s', min=text, max=number(self.ok_max_qty))
        if self.currency_id.compare_amounts(self.ok_price, self.new_price):
            text = self.env._('diminta %(price)s, %(rest)s', price=formatLang(self.env, self.new_price, currency_obj=self.currency_id), rest=text)
        return text

    def _fits(self, qty):
        self.ensure_one()
        return self.uom_id.compare(qty, self.ok_min_qty) >= 0 and (not self.ok_max_qty or self.uom_id.compare(qty, self.ok_max_qty) <= 0)

    def _nearest(self, qty):
        self.ensure_one()
        return min(max(qty, self.ok_min_qty), self.ok_max_qty or max(qty, self.ok_min_qty))

    def _check_ok(self):
        for line in self:
            if line.ok_price < 0 or not 0 <= line.ok_discount <= 100:
                raise ValidationError(self.env._('Harga yang disetujui untuk “%s” tidak masuk akal. Periksa angkanya.', line.product_id.name))
            if line.uom_id.compare(line.ok_min_qty, 0) <= 0:
                raise ValidationError(self.env._('Isi jumlah minimal untuk “%s”, paling sedikit di atas 0.', line.product_id.name))
            if line.ok_max_qty and line.uom_id.compare(line.ok_max_qty, line.ok_min_qty) < 0:
                raise ValidationError(self.env._('Jumlah maksimal “%s” lebih kecil daripada minimalnya.', line.product_id.name))

    def _ok_evaluate(self):
        """Batas, selisih, dan laba dihitung ulang untuk angka yang diubah penyetuju."""
        for row in self.sudo().filtered('order_line_id'):
            info = row.order_line_id._quote_limit(row.ok_price, row._ok_qty())
            super(QuotationDiscountLine, internal(row)).write({
                'floor_price': info['limit'], 'limit_known': info['known'], 'gap_amount': info['gap'], 'gap_pct': info['gap_pct'], 'tier': info['tier'],
                'cost_known': bool(info['profit']), 'margin_pct': float(info['profit']['margin'] * 100) if info['profit'] else 0.0,
                'net_profit': float(info['profit']['net_profit']) if info['profit'] else 0.0})
        self.discount_id._sum_up()

    # Kedua isian saling mengisi, seperti di “Ajukan Diskon”.
    @api.onchange('ok_discount')
    def _onchange_ok_discount(self):
        for line in self.filtered('old_price_unit'):
            if float_compare(line.ok_discount, line._ok_implied(), precision_digits=2):
                line.ok_price = line.currency_id.round(line.old_price_unit * (1 - line.ok_discount / 100))

    @api.onchange('ok_price')
    def _onchange_ok_price(self):
        for line in self.filtered('old_price_unit'):
            if line.currency_id.compare_amounts(line.old_price_unit * (1 - line.ok_discount / 100), line.ok_price):
                line.ok_discount = line._ok_implied()

    @api.onchange('ok_min_qty')
    def _onchange_ok_min_qty(self):
        """Menaikkan jumlah minimal melewati maksimalnya berarti maksimalnya ikut naik."""
        for line in self.filtered(lambda l: l.ok_max_qty and l.ok_max_qty < l.ok_min_qty):
            line.ok_max_qty = line.ok_min_qty

    def _ok_implied(self):
        self.ensure_one()
        return round(min(max((1 - self.ok_price / self.old_price_unit) * 100, 0.0), 100.0), 2) if self.old_price_unit else 0.0

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Diskon diajukan dari tombol “Ajukan Diskon” di penawaran.'))
        return super().create(vals_list)

    def write(self, vals):
        if is_internal(self.env):
            return super().write(vals)
        if set(vals) - DECIDER:
            raise AccessError(self.env._('Isi pengajuan tidak dapat diubah. Ajukan diskon baru dari penawaran.'))
        if self.discount_id.filtered(lambda d: not d.can_decide):
            raise AccessError(self.env._('Angka yang disetujui hanya dapat diubah oleh penyetuju yang sedang ditunggu.'))
        result = super().write(vals)
        if 'ok_price' in vals and 'ok_discount' not in vals:
            for line in self:
                super(QuotationDiscountLine, line).write({'ok_discount': line._ok_implied()})
        elif 'ok_discount' in vals and 'ok_price' not in vals:
            for line in self.filtered('old_price_unit'):
                super(QuotationDiscountLine, line).write({'ok_price': line.currency_id.round(line.old_price_unit * (1 - line.ok_discount / 100))})
        if 'ok_max_qty' not in vals:
            for line in self.filtered(lambda l: l.ok_max_qty and l.ok_max_qty < l.ok_min_qty):
                super(QuotationDiscountLine, line).write({'ok_max_qty': line.ok_min_qty})
        self._check_ok()
        safe = self.sudo().filtered(lambda l: not l.cost_known or l.net_profit >= 0)
        self._ok_evaluate()
        for line in safe.filtered(lambda l: l.cost_known and l.net_profit < 0 and not l.ok_max_qty) if 'ok_max_qty' not in vals else ():
            super(QuotationDiscountLine, internal(line)).write({'ok_max_qty': line._ok_qty()})      # baru menjadi rugi karena angka penyetuju
        return result

    def unlink(self):
        raise AccessError(self.env._('Riwayat pengajuan diskon tidak dapat dihapus.'))

    def _override_values(self):
        """Bukti persetujuan per baris: aturan harga hanya mengenali `pi.price.override`."""
        self.ensure_one()
        head = self.discount_id
        return {
            'discount_id': head.id, 'product_tmpl_id': self.product_id.product_tmpl_id.id, 'partner_id': head.partner_id.id, 'company_id': head.company_id.id,
            'currency_id': head.currency_id.id, 'qty': self._ok_qty(), 'min_qty': self.ok_min_qty, 'max_qty': self.ok_max_qty, 'uom_id': self.uom_id.id, 'requested_price': self.ok_price, 'floor_price': self.floor_price,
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
    discount_line_ids = fields.One2many(related='discount_id.line_ids', string='Baris Diskon', readonly=False)     # penyetuju mengubah angkanya; haknya diperiksa di barisnya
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
