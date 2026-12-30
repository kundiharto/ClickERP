"""Jurnal yang ditulis atau diubah tangan, dan nota kredit pelanggan, diposting setelah disetujui.

Jurnal yang dibuat aplikasi (penyusutan, gaji, pajak, persediaan, selisih kurs, dan lainnya) tidak ikut ditahan. Yang membedakannya bukan daftar
jenis jurnal, tetapi dari mana isinya datang: dikirim langsung oleh orang atau program lain, atau disusun fitur aplikasi.

Penjaganya ada di perubahan status menjadi Diposting, jadi tidak ada jalan lain menuju pembukuan. Untuk jurnal milik pembayaran, yang dicocokkan
adalah jurnal akhirnya, bukan hanya nilai yang tertulis di pembayaran."""
import json
from xmlrpc.client import loads

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.navigation import guide_error

BY_HAND = object()      # dikenali dari objeknya, jadi tidak bisa dikirim lewat context dari luar
OWN_JOURNAL_MODELS = ('account.payment', 'account.bank.statement.line')
HAND_METHODS = {'create', 'write', 'unlink', 'copy', 'load', 'web_save', 'web_save_multi', 'web_save_offline', 'name_create', 'execute_import'}
LINE_KEYS = ('line_ids', 'journal_line_ids', 'invoice_line_ids')
AMOUNT_FIELDS = {*LINE_KEYS, 'journal_id', 'currency_id', 'move_type', 'date', 'auto_post', 'auto_post_until', 'origin_payment_id', 'statement_line_id'}
LINE_AMOUNTS = {'account_id', 'partner_id', 'debit', 'credit', 'balance', 'amount_currency', 'currency_id', 'quantity', 'price_unit', 'tax_ids', 'is_storno', 'move_id'}
LINKS = {'origin_payment_id', 'statement_line_id'}
REPEATS = ('monthly', 'quarterly', 'yearly')


def _called():
    """(model, metode, isi) permintaan yang sedang dilayani."""
    path, params = request.httprequest.path, request.params
    if path.startswith('/json/2/'):
        model, _slash, method = path[len('/json/2/'):].partition('/')
        return model, method, params
    if path.startswith(('/jsonrpc', '/xmlrpc')):
        args = params.get('args') if path.startswith('/jsonrpc') else loads(request.httprequest.get_data())[0]
        return (args[3], args[4], args[5:]) if args and len(args) > 4 else (None, None, None)
    return params.get('model'), params.get('method'), [params.get('args'), {k: v for k, v in (params.get('kwargs') or {}).items() if k not in ('context', 'specification')}]


def _has_lines(value):
    """Ada baris jurnal di dalam isi yang dikirim, juga bila diselipkan lewat dokumen lain."""
    if isinstance(value, dict):
        return any(_has_lines(key) or _has_lines(item) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(_has_lines(item) for item in value)
    return isinstance(value, str) and any(part in LINE_KEYS for part in value.split('/'))


def written_directly():
    """Apakah isi jurnalnya datang langsung dari pengirim permintaan: formulir, impor, atau program lain.

    Menyimpan dokumen apa pun yang ikut menulis jurnal dianggap tulisan tangan, karena isinya bisa diselipkan lewat kolom dokumen itu. Fitur
    aplikasi bekerja lewat tombol. Pengecualiannya pembayaran dan mutasi bank, yang jurnalnya memang disusun inti saat disimpan."""
    if not request:
        return False
    if not hasattr(request, '_clickerp_direct'):
        model, method, payload = _called()
        request._clickerp_direct = method in HAND_METHODS and (model not in OWN_JOURNAL_MODELS or _has_lines(payload))
    return request._clickerp_direct


class AccountMove(models.Model):
    _inherit = 'account.move'

    entry_by_hand = fields.Boolean('Ditulis Tangan', readonly=True, copy=False)
    entry_held = fields.Selection([('ask', 'Perlu Diajukan'), ('wait', 'Menunggu')], compute='_compute_entry_held')
    entry_note = fields.Char(compute='_compute_entry_held')

    @api.depends_context('uid')
    @api.depends('state', 'move_type', 'line_ids.balance', 'line_ids.account_id', 'line_ids.partner_id', 'amount_total', 'partner_id', 'auto_post', 'auto_post_until')
    def _compute_entry_held(self):
        for move in self:
            move.entry_held, move.entry_note = False, False
            if not (move.id and move.state == 'draft' and move._approval_scope() and move._approval_required()):
                continue
            state, last = move._approval_state(), move._approval_requests()[:1]
            what = self.env._('Nota kredit') if move.move_type == 'out_refund' else self.env._('Jurnal manual')
            if state == 'approved':
                move.entry_note = self.env._('%s ini sudah disetujui dan bisa dikonfirmasi.', what)
            elif state == 'pending':
                move.entry_held, move.entry_note = 'wait', self.env._('%s ini menunggu persetujuan.', what)
            else:
                move.entry_held = 'ask'
                changes = move._approval_changes()
                move.entry_note = self.env._('Isinya berubah sejak disetujui atau diajukan: %s. Klik “Minta Persetujuan” supaya dinilai ulang.', '; '.join(changes)) if changes \
                    else self.env._('Permintaan terakhir ditolak. Perbaiki isinya, lalu klik “Minta Persetujuan”.') if last.state == 'refused' \
                    else self.env._('%s mulai dari nilai ini diposting setelah disetujui. Klik “Minta Persetujuan”.', what)

    # ------------------------------------------------------------------ dari mana isinya
    def _written_by_hand(self):
        return self.env.context.get('entry_by_hand') is BY_HAND or (not self.env.su and written_directly())

    @api.model_create_multi
    def create(self, vals_list):
        hand = self._written_by_hand()
        if hand:
            self._check_links(vals_list)
        return super().create([{**{k: v for k, v in vals.items() if k != 'entry_by_hand' or self.env.su}, **({'entry_by_hand': True} if hand else {})} for vals in vals_list])

    def write(self, vals):
        if 'entry_by_hand' in vals and not self.env.su:
            vals = {k: v for k, v in vals.items() if k != 'entry_by_hand'}
        if LINKS & set(vals) and self._written_by_hand():
            self._check_links([vals])
        going = self.filtered(lambda move: move.state != 'posted') if vals.get('state') == 'posted' else self.browse()
        if going:
            rest = {k: v for k, v in vals.items() if k not in ('state', 'posted_before')}
            if set(rest) - {'made_sequence_gap', 'name'}:      # nilai yang dikirim bersamaan ikut diperiksa
                self.write(rest)
                vals = {k: v for k, v in vals.items() if k not in rest}
            going._check_may_post()
        res = super().write(vals)
        if AMOUNT_FIELDS & set(vals) and self._written_by_hand():
            self._mark_by_hand()
        return res

    def _check_links(self, vals_list):
        if not self.env.su and any(vals.get(name) for vals in vals_list for name in LINKS):
            raise AccessError(self.env._('Tautan jurnal ke pembayaran atau mutasi bank dibuat sistem, jadi tidak bisa diisi sendiri.'))

    def _mark_by_hand(self):
        fresh = self.filtered(lambda move: move.state == 'draft' and not move.entry_by_hand)
        if fresh:
            fresh.sudo().with_context(entry_by_hand=None).write({'entry_by_hand': True})

    @api.model
    def load(self, fields, data):
        return super(AccountMove, self.with_context(entry_by_hand=BY_HAND)).load(fields, data)

    def _own_payment(self):
        """Pembayaran yang jurnalnya memang ini. Tautan yang ditulis sendiri ke pembayaran lain tidak dipercaya."""
        payment = self.sudo().origin_payment_id
        return payment if payment.move_id == self._origin else payment.browse()

    # ------------------------------------------------------------------ gerbangnya
    def _approval_scope(self):
        if self.move_type == 'out_refund':
            return 'credit_note'
        return 'entry' if self.move_type == 'entry' else super()._approval_scope()

    def _approval_gate(self):
        if self.move_type == 'entry' and not self._entry_is_typed():
            return self.env['clickerp.approval.gate']
        return super()._approval_gate()

    def _entry_is_typed(self):
        move = self.sudo()
        if move.statement_line_id:
            return move.entry_by_hand or move.statement_line_id.move_id != self._origin
        return move.entry_by_hand or (bool(move.origin_payment_id) and not self._own_payment())

    def _approval_applicable(self):
        return self.state == 'draft' if self._approval_scope() else super()._approval_applicable()

    def _approval_parts(self, gate):
        if self._approval_scope():      # nilai yang benar-benar dibukukan, bukan total di kepala dokumennya
            return [(sum(max(balance, 0.0) for balance in self.line_ids.mapped('balance')), self.company_id.currency_id)]
        return super()._approval_parts(gate)

    def _approval_date(self):
        return self.date if self._approval_scope() and self.date else super()._approval_date()

    def _approval_items(self):
        """Untuk jurnal, setiap akun beserta nilainya: memindahkan nilai antarakun sama artinya dengan jurnal baru."""
        if self.move_type != 'entry':
            return super()._approval_items()
        currency, items = self.company_id.currency_id, {}
        for (account, partner), balance in self._entry_totals().items():
            items[json.dumps([account.id, partner.id, currency.round(balance)])] = ' '.join(filter(None, [account.code, account.name, partner.name]))
        if self.auto_post in REPEATS:
            items[f'{self.auto_post}:{self.auto_post_until or ""}'] = self._entry_repeat()
        return items

    def _entry_totals(self):
        totals = {}
        for line in self.line_ids:
            key = (line.account_id, line.partner_id.commercial_partner_id)
            totals[key] = totals.get(key, 0.0) + line.balance
        return {key: balance for key, balance in totals.items() if not self.company_id.currency_id.is_zero(balance)}

    def _entry_repeat(self):
        label = dict(self._fields['auto_post']._description_selection(self.env))[self.auto_post]
        return self.env._('berulang %(how)s sampai %(end)s', how=label.lower(), end=self.auto_post_until) if self.auto_post_until else self.env._('berulang %s tanpa batas akhir', label.lower())

    def _approval_title(self):
        move, scope = self.sudo(), self._approval_scope()
        if not scope:
            return super()._approval_title()
        amount = formatLang(self.env, sum(max(balance, 0.0) for balance in move.line_ids.mapped('balance')), currency_obj=move.company_id.currency_id)
        return self.env._('Nota kredit untuk %(who)s, %(amount)s', who=move.partner_id.display_name or '-', amount=amount) if scope == 'credit_note' \
            else ', '.join(filter(None, [self.env._('Jurnal manual %s', amount), move.ref]))

    def _approval_send(self, gate, content, amount, reason=False):
        """Penyetuju melihat akun, mitra, dan nilainya tanpa perlu akses pembukuan."""
        if not self._approval_scope():
            return super()._approval_send(gate, content, amount, reason)
        move, _ = self.sudo(), self.env._
        money = lambda value, currency: formatLang(self.env, value, currency_obj=currency)
        rows = [(_('Tanggal'), str(move.date or '-')), (_('Keterangan'), move.ref or '-')]
        if move.move_type == 'entry':
            rows += [(' · '.join(filter(None, [f'{account.code} {account.name}', partner.name])), _('debit %s', money(balance, move.company_id.currency_id)) if balance > 0 else _('kredit %s', money(-balance, move.company_id.currency_id)))
                     for (account, partner), balance in move._entry_totals().items()]
            if move.auto_post in REPEATS:
                rows.append((_('Jadwal'), move._entry_repeat()))
        else:
            rows += [(_('Pelanggan'), move.partner_id.display_name or '-'), (_('Faktur asal'), move.reversed_entry_id.name or _('tidak ada'))]
            rows += [(line.name or line.product_id.display_name or '-', money(line.price_total, move.currency_id)) for line in move.invoice_line_ids.filtered(lambda line: line.display_type == 'product')]
        return super()._approval_send(gate, content, amount, self.env['clickerp.approval.mixin']._approval_details(reason, rows))

    # ------------------------------------------------------------------ penjaga
    def _check_may_post(self):
        for move in self:
            payment = move._own_payment()
            if payment.state in ('canceled', 'rejected') and payment.payment_type == 'outbound' and payment._controlled():
                raise UserError(self.env._('Pembayaran %s sudah ditolak atau dibatalkan, jadi jurnalnya tidak bisa diposting. Buat pembayaran baru.', payment.display_name))
            if payment:
                payment._check_journal(move)
            if move._approval_scope():
                move._approval_check()
        self._own_payments()._check_may_leave()

    def _own_payments(self):
        return self.env['account.payment'].union(*(move._own_payment().with_env(self.env) for move in self))

    def _post(self, soft=True):
        self._check_may_post()      # sebelum inti mengerjakan yang lain, supaya pesannya jelas
        posted = super()._post(soft)
        posted._own_payments()._after_leaving()
        return posted


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    def _mark_moves(self):
        if self.env['account.move']._written_by_hand():
            self.move_id._mark_by_hand()

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._mark_moves()
        return lines

    def write(self, vals):
        res = super().write(vals)
        if LINE_AMOUNTS & set(vals):
            self._mark_moves()
        return res

    def unlink(self):
        self._mark_moves()
        return super().unlink()

    @api.model
    def load(self, fields, data):
        return super(AccountMoveLine, self.with_context(entry_by_hand=BY_HAND)).load(fields, data)


class AutomaticEntryWizard(models.TransientModel):
    _inherit = 'account.automatic.entry.wizard'

    def do_action(self):
        """Akun atau periode tujuannya dipilih orang, jadi sama dengan jurnal manual."""
        gate = self.env['account.move'].new({'move_type': 'entry', 'entry_by_hand': True, 'company_id': self.company_id.id})._approval_gate()
        total = max(sum(max(line.balance, 0) for line in self.move_line_ids), sum(max(-line.balance, 0) for line in self.move_line_ids)) * (self.percentage or 100) / 100
        if gate and total >= gate.min_amount:
            raise guide_error(self.env, self.env._('Pemindahan senilai ini perlu disetujui. Buat sebagai jurnal di Keuangan & Akuntansi ▸ Akuntansi ▸ Entri Jurnal, lalu klik “Minta Persetujuan”.'),
                              'account.action_move_journal_line', self.env._('Buka Entri Jurnal'), operation='create')
        return super().do_action()


class AiAction(models.Model):
    _inherit = 'clickerp.ai.action'

    def _execute(self):
        """Usulan AI disetujui orang yang memintanya, jadi jurnalnya diperlakukan seperti tulisannya sendiri."""
        return super(AiAction, self.with_context(entry_by_hand=BY_HAND) if self.kind != 'method' else self)._execute()
