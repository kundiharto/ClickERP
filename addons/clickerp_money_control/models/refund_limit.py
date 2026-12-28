"""Berapa yang benar-benar bisa dikembalikan, dan pemesanannya supaya uang yang sama tidak dijanjikan dua kali.

Batasnya selalu dihitung dari jurnal: yang terkecil antara sisa yang masih terbuka dan uang yang terbukti masuk ke bank. Pernyataan pelanggan
tidak pernah menaikkannya. Nota kredit dan faktur asalnya memakai uang yang sama, jadi keduanya memesan di jangkar faktur itu."""
from odoo import api, fields, models
from odoo.exceptions import LockError, UserError
from odoo.fields import NO_ACCESS
from odoo.tools.misc import formatLang


class RefundAnchor(models.Model):
    """Satu baris per dokumen uang. Database sendiri menolak pesanan di atas batasnya, walaupun dua petugas bekerja bersamaan."""
    _name = 'clickerp.refund.anchor'
    _description = 'Pemesanan Nilai per Dokumen'
    _log_access = False

    move_id = fields.Many2one('account.move', required=True, ondelete='restrict')
    currency_id = fields.Many2one('res.currency', required=True)
    ceiling = fields.Monetary(required=True, default=0.0)
    reserved = fields.Monetary(required=True, default=0.0)
    hold_ids = fields.One2many('clickerp.refund.hold', 'anchor_id')

    _move = models.Constraint('unique(move_id)', 'Satu jangkar per dokumen.')
    _booked = models.Constraint('CHECK (reserved >= 0 AND reserved <= ceiling)', 'Nilai yang dipesan melebihi uang yang tersedia.')

    @api.model
    def _locked(self, move):
        """Jangkar dokumen ini, terkunci sampai transaksinya selesai."""
        self.env.flush_all()
        self.env.cr.execute("""INSERT INTO clickerp_refund_anchor (move_id, currency_id, ceiling, reserved) VALUES (%s, %s, 0, 0) ON CONFLICT (move_id) DO NOTHING""", [move.id, move.currency_id.id])
        anchor = self.search([('move_id', '=', move.id)])
        try:
            anchor.lock_for_update()
        except LockError as error:
            raise UserError(self.env._('Uang ini sedang diproses di pengajuan lain. Coba lagi sebentar.')) from error
        anchor.invalidate_recordset()
        return anchor


class RefundHold(models.Model):
    _name = 'clickerp.refund.hold'
    _description = 'Nilai yang Dipesan'
    _log_access = False

    request_id = fields.Many2one('clickerp.refund.request', required=True, ondelete='restrict', index=True)
    anchor_id = fields.Many2one('clickerp.refund.anchor', required=True, ondelete='restrict', index=True)
    currency_id = fields.Many2one(related='anchor_id.currency_id')
    amount = fields.Monetary(required=True)

    _once = models.Constraint('unique(request_id, anchor_id)', 'Satu pesanan per dokumen.')
    _positive = models.Constraint('CHECK (amount > 0)', 'Nilai yang dipesan harus lebih dari nol.')


class RefundRequest(models.Model):
    _inherit = 'clickerp.refund.request'

    hold_ids = fields.One2many('clickerp.refund.hold', 'request_id', readonly=True, groups=NO_ACCESS)
    payout_move_id = fields.Many2one('account.move', 'Dibayar dari', readonly=True, ondelete='restrict', index='btree_not_null', help='Dokumen yang akan dilunasi saat uangnya dikirim.')

    # ------------------------------------------------------------------ batas
    @api.model
    def _notes_of(self, invoice):
        return invoice.reversal_move_ids.filtered(lambda move: move.move_type == 'out_refund' and move.state == 'posted')

    @api.model
    def _received(self, invoice):
        """Pelunasan faktur ini yang terbukti di mutasi bank, dikurangi nota kreditnya yang sudah dipakai di tempat lain atau sudah dikembalikan."""
        Contact = self.env['clickerp.refund.contact']
        money = sum(partial.debit_amount_currency for partial in invoice.line_ids.matched_credit_ids if Contact._bank_lines(partial.credit_move_id.move_id))
        spent = sum(partial.credit_amount_currency for partial in self._notes_of(invoice).line_ids.matched_debit_ids if partial.debit_move_id.move_id != invoice)
        return money - spent

    @api.model
    def _unsettled(self, moves):
        """Uang yang sudah dibayarkan kembali dari dokumen ini, tetapi pelunasannya dibatalkan orang. Kreditnya terbuka lagi, uangnya sudah keluar."""
        paid = self.sudo().search([('payout_move_id', 'in', moves.ids), ('state', 'in', ('paying', 'paid'))]).disbursement_ids.filtered(lambda d: d.phase != 'failed').payment_id
        return sum(paid.move_id.line_ids.filtered(lambda line: line.account_id in paid.destination_account_id).mapped('amount_residual_currency'))

    @api.model
    def _limits(self, move, partner):
        """[(dokumen, batas)] yang semuanya harus cukup untuk mengembalikan uang di `move`."""
        move = move.sudo()
        still_open = self._open_credit(move, partner) - self._unsettled(move)
        if move.move_type == 'out_refund':
            invoice = move.reversed_entry_id
            if not invoice:
                return [(move, 0.0)]        # tanpa faktur asal, tidak ada uang yang terbukti pernah masuk
            total = sum(self._open_credit(note, partner) - self._unsettled(note) for note in self._notes_of(invoice))
            return [(move, max(still_open, 0.0)), (invoice, max(min(total, self._received(invoice) - self._unsettled(self._notes_of(invoice))), 0.0))]
        return [(move, max(still_open, 0.0) if self.env['clickerp.refund.contact']._bank_lines(move) else 0.0)]

    @api.model
    def _limit(self, move, partner, without=None):
        """Yang masih bisa dijanjikan dari `move`, setelah pesanan pengajuan lain."""
        rows = []
        for doc, ceiling in self._limits(move, partner):
            holds = self.env['clickerp.refund.anchor'].sudo().search([('move_id', '=', doc.id)]).hold_ids
            rows.append(ceiling - sum(holds.filtered(lambda hold: hold.request_id != without).mapped('amount')))
        return max(min(rows), 0.0) if rows else 0.0

    def _payout_move(self):
        """Dokumen yang akan dilunasi: nota kreditnya bila yang dipilih faktur, titipannya bila sudah dipindahkan, selain itu uangnya sendiri."""
        self.ensure_one()
        request = self.sudo()
        move = request.source_move_id
        if request.source_kind == 'invoice' and move.move_type == 'out_invoice':
            choices = self._notes_of(move)
        else:
            choices = move | request.fund_case_id.reclass_move_id
        return max(choices, key=lambda doc: (self._limit(doc, request.partner_id, request), -doc.id), default=choices)

    # ------------------------------------------------------------------ pemesanan
    def _reserve(self):
        """Kunci uangnya untuk pengajuan ini. Batasnya dihitung ulang di dalam kunci, karena kreditnya bisa baru saja dipakai."""
        self.ensure_one()
        request, _ = self.sudo(), self.env._
        request._release()
        move, amount, money = request._payout_move(), request.approved_amount, lambda value: formatLang(self.env, value, currency_obj=request.currency_id)      # noqa: E731
        if not move:
            raise UserError(_('Belum ada dokumen yang bisa dibayar. Buat nota kreditnya, atau hubungkan dulu uangnya.'))
        for doc, ceiling in sorted(self._limits(move, request.partner_id), key=lambda row: row[0].id):
            anchor = self.env['clickerp.refund.anchor'].sudo()._locked(doc)
            left = ceiling - anchor.reserved
            if request.currency_id.compare_amounts(amount, left) > 0:
                others = ', '.join(anchor.hold_ids.request_id.mapped('name'))
                raise UserError(_('Uangnya tidak cukup: diminta %(asked)s, sedangkan yang tersisa di %(doc)s %(left)s.', asked=money(amount), doc=doc.name, left=money(max(left, 0.0)))
                                + (' ' + _('Sebagian sudah dipesan %s.', others) if others else ''))
            anchor.write({'ceiling': ceiling, 'reserved': anchor.reserved + amount})
            self.env['clickerp.refund.hold'].sudo().create({'request_id': request.id, 'anchor_id': anchor.id, 'amount': amount})
        request.payout_move_id = move

    def _release(self, keep=False):
        """Lepaskan pesanannya. `keep`: sudah dibayar, jadi dokumen yang dilunasi tetap dicatat."""
        for hold in self.sudo().hold_ids:
            anchor = self.env['clickerp.refund.anchor'].sudo()._locked(hold.anchor_id.move_id)
            anchor.reserved = max(anchor.reserved - hold.amount, 0.0)
            hold.unlink()
        if not keep:
            self.sudo().filtered('payout_move_id').payout_move_id = False

    def _covered(self):
        """Pesanan pengajuan ini masih tertutup uang yang ada sekarang."""
        self.ensure_one()
        request = self.sudo()
        return bool(request.payout_move_id) and request.currency_id.compare_amounts(self._limit(request.payout_move_id, request.partner_id, request), request.approved_amount) >= 0
