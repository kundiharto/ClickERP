from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error

from ..models.fund_case import BASIS, TODO


class FundOwner(models.TransientModel):
    _name = 'clickerp.fund.owner'
    _description = 'Konfirmasi Pemilik Uang'

    case_id = fields.Many2one('clickerp.fund.case', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='case_id.currency_id')
    amount = fields.Monetary('Jumlah', related='case_id.open_amount')
    partner_id = fields.Many2one('res.partner', 'Pemilik')
    basis = fields.Selection(BASIS, 'Dasar', help='Bukti yang Anda pakai. Tersimpan di jejak kejadian.')
    note = fields.Char('Bukti', help='Misalnya nomor referensi di bukti transfernya, atau siapa yang membenarkan.')
    treatment = fields.Selection([('credit', 'Simpan sebagai kredit pelanggan'), ('deposit', 'Titipan yang harus dikembalikan'), ('later', 'Catat pemiliknya saja')], 'Uangnya', default='later',
                                 help='Kredit pelanggan bisa dipasang ke fakturnya. Titipan untuk salah transfer yang tidak terkait penjualan. '
                                      'Pilihan terakhir tidak membukukan apa pun; fakturnya Anda pilih di Rekonsiliasi.')

    def action_confirm(self):
        self.ensure_one()
        case, note = self.case_id, (self.note or '').strip()
        case._need_finance()
        if not self.partner_id or not self.basis:
            raise UserError(self.env._('Isi pemilik dan dasarnya.'))
        if self.basis in ('proof', 'other') and not note:
            raise UserError(self.env._('Tulis buktinya, misalnya nomor referensi di bukti transfer.'))
        if case.partner_id and case.partner_id != self.partner_id and case._booked():
            raise guide_error(self.env, self.env._('Uangnya sudah dibukukan atas nama %s. Batalkan dulu pencocokannya di Akuntansi ▸ Rekonsiliasi.', case.partner_id.name),
                              'clickerp_bank_reconcile.action_clickerp_bank_matching', self.env._('Buka Rekonsiliasi'), operation='read')
        before = case.partner_id.name or ''
        case._own(self.partner_id, self.basis, note)
        case._event('owner_confirmed', self.partner_id.display_name, before=before, basis=self.basis, note=note, treatment=self.treatment)
        line = case.statement_line_id
        if not line.is_reconciled:
            line.partner_id = self.partner_id
        if self.treatment == 'deposit':
            account = case.company_id.sudo().money_deposit_account_id
            if not account:
                raise guide_error(self.env, self.env._('Akun titipan belum dipilih. Isi di Keuangan & Akuntansi ▸ Uang Masuk & Pengembalian ▸ Pengaturan.'),
                                  'clickerp_money_control.action_setup_open', self.env._('Buka Pengaturan'))
            case._book(account, self.env._('Titipan %s', case.name))
        elif self.treatment == 'credit':
            case._book(self.partner_id.with_company(case.company_id).property_account_receivable_id, self.env._('Kredit pelanggan %s', case.name))
        elif not line.is_reconciled:
            return case.action_open_matching()
        return {'type': 'ir.actions.act_window_close'}


class FundNote(models.TransientModel):
    _name = 'clickerp.fund.note'
    _description = 'Tanyakan, Sengketakan, atau Batalkan Pemilik'

    case_id = fields.Many2one('clickerp.fund.case', required=True, readonly=True, ondelete='cascade')
    kind = fields.Selection([('ask', 'Tanyakan'), ('dispute', 'Sengketakan'), ('clear', 'Batalkan pemilik'), ('bank', 'Kembalikan lewat bank')], required=True, readonly=True)
    user_id = fields.Many2one('res.users', 'Tanyakan ke', domain="[('share', '=', False)]")
    note = fields.Char('Catatan')

    def action_confirm(self):
        self.ensure_one()
        case, note = self.case_id, (self.note or '').strip()
        case._need_finance()
        if self.kind == 'ask':
            return self._ask(case, note)
        if not note:
            raise UserError(self.env._('Tulis alasannya.'))
        if self.kind == 'dispute':
            case.sudo().write({'work_state': 'disputed', 'dispute_reason': note})
            case._event('disputed', note)
        elif self.kind == 'bank':
            case.action_return_via_bank()       # hak dan keadaannya diperiksa lagi
            case.action_park()
            case.sudo().write({'bank_return_note': note, 'work_state': 'investigating'})
            case._event('bank_return', note, amount=case.amount)
        else:
            owner = case.partner_id
            case.sudo().write({'partner_id': False, 'basis': False, 'basis_note': False, 'confirmed_by_id': False, 'confirmed_at': False})
            if not case.statement_line_id.is_reconciled:
                case.statement_line_id.partner_id = False
            case._event('owner_cleared', owner.display_name, reason=note)
            case._analyse()
        return {'type': 'ir.actions.act_window_close'}

    def _ask(self, case, note):
        user = self.user_id
        if not user:
            raise UserError(self.env._('Pilih orang yang ditanya.'))
        if user.share or case.company_id not in user.company_ids:
            raise UserError(self.env._('Pilih karyawan yang punya akses ke perusahaan ini.'))
        case.sudo().activity_ids.filtered(lambda a: a.user_id == case.asked_user_id and a.summary == self._question(case)).unlink()
        case.sudo().write({'asked_user_id': user.id, 'asked_at': fields.Datetime.now(), 'ask_note': note, 'answer': False, 'answer_partner_id': False, 'answer_note': False})
        self.env.flush_all()     # hak bacanya mengikuti kolom di atas
        case.sudo().activity_schedule(TODO, case.deadline, user_id=user.id, summary=self._question(case), note=note)
        case._event('asked', user.name, question=note)
        return {'type': 'ir.actions.act_window_close'}

    @api.model
    def _question(self, case):
        return self.env._('Uang masuk %s milik siapa?', case.name)


class FundAnswer(models.TransientModel):
    _name = 'clickerp.fund.answer'
    _description = 'Jawab Pemilik Uang'

    case_id = fields.Many2one('clickerp.fund.case', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='case_id.currency_id')
    amount = fields.Monetary('Jumlah', related='case_id.amount')
    date = fields.Date('Tanggal', related='case_id.date')
    label = fields.Char('Keterangan Bank', related='case_id.label')
    partner_id = fields.Many2one('res.partner', 'Pelanggan')
    note = fields.Char('Keterangan', help='Misalnya untuk pesanan yang mana, atau siapa yang mengirim.')

    def _answer(self, answer):
        self.ensure_one()
        case, note = self.case_id, (self.note or '').strip()
        if not case.can_answer:
            raise UserError(self.env._('Pertanyaan ini sudah dijawab atau dialihkan.'))
        if answer == 'yes' and not self.partner_id:
            raise UserError(self.env._('Pilih pelanggannya.'))
        partner = self.partner_id if answer == 'yes' else self.partner_id.browse()
        case.sudo().write({'answer': answer, 'answer_partner_id': partner.id, 'answer_note': note})
        case._event('answered', partner.display_name if partner else self.env._('Tidak dikenali'), note=note)
        case.sudo().activity_ids.filtered(lambda a: a.user_id == self.env.user).unlink()
        if case.sudo().user_id and case.sudo().user_id != self.env.user:
            case.sudo().message_notify(partner_ids=case.sudo().user_id.partner_id.ids, subject=self.env._('%s sudah dijawab', case.name),
                                       body=self.env._('%(who)s: %(what)s', who=self.env.user.name, what=' · '.join(filter(None, [partner.display_name or self.env._('Tidak dikenali'), note]))))
        return {'type': 'ir.actions.act_window_close'}

    def action_known(self):
        return self._answer('yes')

    def action_unknown(self):
        return self._answer('no')
