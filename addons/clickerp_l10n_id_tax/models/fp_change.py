"""Faktur Pajak yang fakturnya ditarik: nomor lamanya tidak hilang, dan urusannya di Coretax tidak terlupa.

Faktur yang dikembalikan ke draf atau dibatalkan di sini tetap berlaku di Coretax, dan PPN-nya tetap harus disetor, sampai Faktur Pajaknya
diganti atau dibatalkan di sana. Aplikasi tidak tersambung ke Coretax, jadi keadaannya ditanyakan kepada orangnya.
"""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import RedirectWarning, UserError

USAGE = 'clickerp_fp_change'
RESULTS = [('replaced', 'Sudah diganti di Coretax'), ('cancelled', 'Sudah dibatalkan di Coretax')]


class FakturPajakChange(models.Model):
    _name = 'clickerp.tax.fp.change'
    _description = 'Faktur Pajak yang Fakturnya Ditarik'
    _order = 'id desc'
    _rec_name = 'number'

    move_id = fields.Many2one('account.move', 'Faktur', required=True, readonly=True, index=True, ondelete='restrict')
    company_id = fields.Many2one(related='move_id.company_id', store=True, index=True)
    partner_id = fields.Many2one(related='move_id.commercial_partner_id', string='Pelanggan')
    move_state = fields.Selection(related='move_id.state', string='Keadaan Faktur')
    number = fields.Char('Nomor Faktur Pajak Lama', readonly=True)
    fp_date = fields.Date('Tanggal Faktur Pajak', readonly=True)
    document_name = fields.Char('Berkas Coretax', readonly=True)
    state = fields.Selection([('pending', 'Belum diurus di Coretax'), *RESULTS, ('unchanged', 'Tetap berlaku, isinya tidak berubah'), ('never', 'Belum pernah diunggah')],
                             'Keadaan di Coretax', required=True, readonly=True, index=True)
    deadline = fields.Date('Batas Waktu', readonly=True)
    answered_by = fields.Many2one('res.users', 'Dijawab oleh', readonly=True)
    answered_on = fields.Datetime('Dijawab pada', readonly=True)
    snapshot = fields.Json(readonly=True, help='Isi faktur yang tercetak di Faktur Pajaknya, untuk mengenali apakah fakturnya berubah.')

    def _remind(self):
        """Satu tugas bertenggat per faktur."""
        for change in self:
            move = change.move_id
            if move.activity_ids.filtered(lambda a: a.technical_usage == USAGE):
                continue
            conf = self.env['clickerp.tax.config']._get(change.company_id).sudo()
            keeper = conf.fp_fix_user_id if conf.fp_fix_user_id.active else self.env['res.users']
            change.deadline = fields.Date.context_today(self) + timedelta(days=conf.fp_fix_days)
            move.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=(keeper or self.env.user).id, date_deadline=change.deadline, technical_usage=USAGE,
                                          summary=self.env._('Urus Faktur Pajak %s di Coretax', change.number or change.document_name or ''),
                                          note=self.env._('Fakturnya sudah ditarik, tetapi Faktur Pajaknya masih berlaku. Ganti atau batalkan di Coretax, lalu buka faktur ini dan klik hasilnya.'))

    def _settle(self, state):
        """Urusannya selesai: catat hasilnya, dan tutup tugasnya."""
        for change in self:
            change.write({'state': state, 'answered_by': self.env.uid, 'answered_on': fields.Datetime.now()})
            change.move_id.activity_ids.filtered(lambda a: a.technical_usage == USAGE).unlink()

    def action_open_move(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': self.move_id.id, 'view_mode': 'form'}


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    technical_usage = fields.Selection(selection_add=[(USAGE, 'Urusan Faktur Pajak di Coretax')])


class TaxConfig(models.Model):
    _inherit = 'clickerp.tax.config'

    fp_fix_days = fields.Integer('Batas Mengurus di Coretax (hari)', default=3,
                                 help='Tenggat tugas bila faktur ditarik, tetapi Faktur Pajaknya belum diganti atau dibatalkan di Coretax.')
    fp_fix_user_id = fields.Many2one('res.users', 'Yang Mengurus di Coretax', domain="[('share', '=', False), ('company_ids', 'in', company_id)]",
                                     help='Penerima tugasnya. Kosong = orang yang menarik fakturnya.')

    _fp_fix_days_positive = models.Constraint('CHECK(fp_fix_days >= 0)', 'Batas mengurus di Coretax tidak boleh negatif.')


class AccountMove(models.Model):
    _inherit = 'account.move'

    clickerp_fp_change_ids = fields.One2many('clickerp.tax.fp.change', 'move_id', 'Riwayat Faktur Pajak', readonly=True)
    clickerp_fp_open_id = fields.Many2one('clickerp.tax.fp.change', compute='_compute_clickerp_fp_open')
    clickerp_fp_open_number = fields.Char('Nomor yang Masih Berlaku', compute='_compute_clickerp_fp_open')
    clickerp_fp_open_deadline = fields.Date('Batas Mengurus', compute='_compute_clickerp_fp_open')
    clickerp_fp_live = fields.Boolean('Faktur Pajaknya Sudah Dibuat', compute='_compute_clickerp_fp_live')

    @api.depends('clickerp_fp_change_ids.state', 'clickerp_fp_change_ids.number', 'clickerp_fp_change_ids.deadline')
    def _compute_clickerp_fp_open(self):
        for move in self:
            change = move.clickerp_fp_change_ids.filtered(lambda c: c.state == 'pending')[:1]
            move.clickerp_fp_open_id = change
            move.clickerp_fp_open_number = change.number or change.document_name
            move.clickerp_fp_open_deadline = change.deadline

    @api.depends('move_type', 'state', 'clickerp_fp_number', 'l10n_id_coretax_document')
    def _compute_clickerp_fp_live(self):
        for move in self:
            move.clickerp_fp_live = move.is_sale_document() and move.state == 'posted' and bool(move.clickerp_fp_number or move.l10n_id_coretax_document)

    def _clickerp_fp_snapshot(self):
        """Yang tercetak di Faktur Pajak. Selama ini sama, Faktur Pajaknya masih benar walau fakturnya sempat ditarik."""
        self.ensure_one()
        lines = self.invoice_line_ids.filtered(lambda l: l.display_type == 'product').sorted(lambda l: (l.sequence, l.id))
        return {
            'partner': self.commercial_partner_id.id, 'tax_id': self.commercial_partner_id.vat or '', 'date': str(self.invoice_date or ''),
            'code': self.l10n_id_kode_transaksi or '', 'total': [round(self.amount_untaxed_signed, 2), round(self.amount_tax_signed, 2)],
            'lines': [[line.name or '', round(line.quantity, 4), round(line.price_subtotal, 2)] for line in lines],
        }

    # ------------------------------------------------------------------ bertanya
    def action_fp_draft(self):
        """Tombol “Kembalikan ke Draf” untuk faktur yang Faktur Pajaknya sudah dibuat."""
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Bagaimana Faktur Pajaknya di Coretax?'), 'res_model': 'clickerp.tax.fp.answer',
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new', 'context': {'default_move_id': self.id}}

    def _clickerp_check_fp_answered(self):
        """Semua jalan lain (tindakan massal, tombol Batal, kode lain) berhenti di sini sampai pertanyaannya dijawab."""
        for move in self.filtered('clickerp_fp_live'):
            if move.clickerp_fp_open_id:
                continue
            name = move.clickerp_fp_number or move.l10n_id_coretax_document.name
            raise RedirectWarning(
                self.env._('Faktur Pajak %(n)s untuk %(m)s sudah dibuat. Bila fakturnya ditarik begitu saja, Faktur Pajaknya tetap berlaku di Coretax dan PPN-nya tetap harus disetor.',
                           n=name, m=move.display_name), move.action_fp_draft(), self.env._('Jawab Keadaannya di Coretax'))

    def _clickerp_fp_withdraw(self, answer):
        """Catat jawabannya, lalu kembalikan fakturnya ke draf."""
        self.ensure_one()
        self.check_access('write')
        if answer == 'never' and self.clickerp_fp_number:
            raise UserError(self.env._('Faktur ini sudah punya nomor %s, jadi Faktur Pajaknya sudah terbit di Coretax. Pilih jawaban yang lain.', self.clickerp_fp_number))
        change = self.clickerp_fp_open_id.sudo()
        if not change:
            change = self.env['clickerp.tax.fp.change'].sudo().create({
                'move_id': self.id, 'number': self.clickerp_fp_number, 'fp_date': self.clickerp_fp_date, 'document_name': self.l10n_id_coretax_document.name,
                'state': 'pending', 'answered_by': self.env.uid, 'answered_on': fields.Datetime.now(), 'snapshot': self._clickerp_fp_snapshot()})
        if answer == 'pending':
            change._remind()
            self.button_draft()
        else:
            change._settle(answer)
            self._clickerp_fp_release()
            self.button_draft()
            self.clickerp_fp_date = False
        labels = dict(change._fields['state'].selection)
        self.message_post(body=self.env._('Dikembalikan ke draf. Faktur Pajak %(n)s: %(s)s.', n=change.number or change.document_name or '-', s=labels[change.state].lower()))
        return change

    def _clickerp_fp_release(self):
        """Nomor dan berkas Coretax yang lama dilepas supaya yang baru bisa diisi. Yang lama tersimpan di riwayat."""
        self.write({'clickerp_fp_number': False, 'l10n_id_coretax_document': False})

    # ------------------------------------------------------------------ menyelesaikan
    def action_fp_done(self):
        """Sudah diurus di Coretax: tugasnya selesai dan nomor lamanya dilepas dari faktur."""
        result = self.env.context.get('fp_result')
        if result not in dict(RESULTS):
            raise UserError(self.env._('Pilih apakah Faktur Pajaknya sudah diganti atau sudah dibatalkan.'))
        for move in self.filtered('clickerp_fp_open_id'):
            move.check_access('write')
            change = move.clickerp_fp_open_id.sudo()
            change._settle(result)
            move._clickerp_fp_release()
            move.message_post(body=self.env._('Faktur Pajak %(n)s: %(s)s.', n=change.number or change.document_name or '-', s=dict(RESULTS)[result].lower()))

    def _post(self, soft=True):
        posted = super()._post(soft)
        for move in posted.filtered('clickerp_fp_open_id'):
            change = move.clickerp_fp_open_id.sudo()
            if change.snapshot == move._clickerp_fp_snapshot():
                change._settle('unchanged')
                move.message_post(body=self.env._('Isinya sama seperti sebelum ditarik, jadi Faktur Pajak %s tetap berlaku.', change.number or change.document_name or '-'))
        return posted
