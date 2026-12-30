from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error, guide_toast


class RefundConfirm(models.TransientModel):
    """Yang dilihat pelaksana saat mentransfer: ke mana, berapa, dan berita transfernya. Setelah terkirim, ia mengisi referensi dan buktinya di sini juga."""
    _name = 'clickerp.refund.confirm'
    _description = 'Bayar Pengembalian'

    disbursement_ids = fields.Many2many('clickerp.refund.disbursement', string='Pembayaran', readonly=True)
    account_text = fields.Text('Transfer ke', compute='_compute_texts')
    memo_text = fields.Char('Berita transfer', compute='_compute_texts', help='Dengan nomor ini, mutasi banknya dikenali sendiri di Rekonsiliasi.')
    booked = fields.Boolean(compute='_compute_texts')
    journal_id = fields.Many2one('account.journal', 'Dari rekening', domain="[('type', '=', 'bank')]", compute='_compute_journal_id', store=True, readonly=False)
    bank_date = fields.Date('Tanggal transfer', default=fields.Date.context_today)
    bank_reference = fields.Char('Nomor referensi bank')
    proof = fields.Binary('Bukti transfer', attachment=False)
    proof_name = fields.Char()

    def _open(self, title):
        return {'type': 'ir.actions.act_window', 'name': title, 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def _mine(self):
        """Percobaan yang masih berjalan dan milik pengguna ini; barisnya dikunci supaya tidak dikonfirmasi dua kali."""
        self.ensure_one()
        attempts = self.sudo().disbursement_ids
        if not attempts or any(attempt.payer_id != self.env.user for attempt in attempts):
            raise UserError(self.env._('Pembayaran ini sedang dikerjakan orang lain.'))
        for request in attempts.request_id:
            request.with_env(self.env)._need_finance('paying')
        attempts.invalidate_recordset()
        if any(attempt.phase != 'process' for attempt in attempts):
            raise UserError(self.env._('Pembayaran ini sudah dikonfirmasi atau dinyatakan gagal. Muat ulang halamannya.'))
        return attempts.with_env(self.env)

    @api.depends('disbursement_ids')
    def _compute_texts(self):
        for wizard in self:
            attempts = wizard.sudo().disbursement_ids.filtered(lambda d: d.payer_id == self.env.user)
            rows = []
            for attempt in attempts:
                request = attempt.request_id
                rows.append(f'{request.dest_bank or self.env._("Rekening asal pelanggan")} {request._account_number()}\n{request.dest_holder or request.partner_id.name}\n{attempt._money()}')
            wizard.account_text = '\n\n'.join(rows)
            wizard.memo_text = ', '.join(attempts.request_id.mapped('name'))
            wizard.booked = bool(attempts.payment_id)

    @api.depends('disbursement_ids')
    def _compute_journal_id(self):
        for wizard in self:
            wizard.journal_id = wizard.sudo().disbursement_ids.journal_id[:1]

    def _use_journal(self, attempts):
        """Pelaksana membayar dari rekening lain daripada yang diusulkan."""
        for attempt in attempts.sudo().filtered(lambda d: not d.payment_id and d.journal_id != self.journal_id):
            journal, request = self.journal_id.sudo(), attempt.request_id
            if journal.type != 'bank' or journal.company_id != request.company_id or (journal.currency_id or journal.company_id.currency_id) != request.currency_id:
                raise UserError(self.env._('Pilih rekening bank perusahaan ini dengan mata uang %s.', request.currency_id.name))
            attempt.journal_id = journal

    def action_confirm(self):
        attempts, today = self._mine(), fields.Date.context_today(self)
        if not self.bank_date or self.bank_date > today:
            raise UserError(self.env._('Isi tanggal transfernya. Tanggalnya tidak boleh di masa depan.'))
        if not self.proof:
            raise UserError(self.env._('Unggah bukti transfernya.'))
        self._use_journal(attempts)
        shared = len(attempts) > 1
        attempts._finish(self.bank_date, (self.bank_reference or '').strip(), self.proof_name or 'bukti-bayar', self.proof.content, shared)
        self.sudo().unlink()        # salinan bukti yang belum bersandi tidak disimpan
        return {'type': 'ir.actions.act_window_close'}

    def action_bank_file(self):
        """Dibayar lewat berkas bank: pembayarannya dibukukan sekarang, lalu dimasukkan ke Pembayaran Batch."""
        attempts = self._mine()
        if attempts.sudo().payment_id:
            raise guide_error(self.env, self.env._('Pembayaran ini sudah dibukukan. Masukkan ke Vendor ▸ Pembayaran Batch, lalu konfirmasi setelah berkasnya diproses bank.'),
                              'clickerp_payment_batch.action_batch_payment_outbound', self.env._('Buka Pembayaran Batch'), operation='read')
        self._use_journal(attempts)
        for attempt in attempts:
            payment = attempt._book(fields.Date.context_today(self), attempt._bank_account())
            attempt.sudo().request_id.with_env(self.env)._event('refund_paying', self.env._('Lewat berkas bank, pembayaran %s', payment.name))
        return guide_toast(self.env, self.env._('Pilih pembayarannya di daftar Pembayaran, lalu klik Tindakan dan “Buat pembayaran batch”. Setelah bank memprosesnya, klik “Konfirmasi Pengembalian” di batch itu.'),
                           'account.action_account_payments', self.env._('Buka Pembayaran'), sticky=True, title=self.env._('Siap dimasukkan ke berkas bank'),
                           next={'type': 'ir.actions.act_window_close'})


class RefundFail(models.TransientModel):
    _name = 'clickerp.refund.fail'
    _description = 'Pembayaran Gagal'

    request_id = fields.Many2one('clickerp.refund.request', required=True, readonly=True, ondelete='cascade')
    reason = fields.Char('Sebabnya')

    def action_confirm(self):
        self.ensure_one()
        request, reason = self.request_id, (self.reason or '').strip()
        request.action_pay_failed()     # hak dan keadaannya diperiksa lagi saat ini juga
        if not reason:
            raise UserError(self.env._('Tulis sebabnya, misalnya “Rekening tujuan ditolak bank”.'))
        request._fail(reason)
        return {'type': 'ir.actions.act_window_close'}
