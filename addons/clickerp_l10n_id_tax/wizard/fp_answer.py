from odoo import api, fields, models
from odoo.exceptions import UserError


ANSWERS = [('replaced', 'Sudah diganti'), ('cancelled', 'Sudah dibatalkan'), ('pending', 'Belum diurus, ingatkan saya')]


class FakturPajakAnswer(models.TransientModel):
    _name = 'clickerp.tax.fp.answer'
    _description = 'Keadaan Faktur Pajak di Coretax'

    move_id = fields.Many2one('account.move', 'Faktur', required=True, readonly=True, ondelete='cascade')
    number = fields.Char('Nomor Faktur Pajak', compute='_compute_number')
    has_number = fields.Boolean(compute='_compute_number')
    answer = fields.Selection(ANSWERS, 'Keadaannya di Coretax')
    # Faktur yang belum bernomor bisa saja berkasnya belum pernah diunggah. Yang sudah bernomor pasti sudah terbit, jadi pilihan itu tidak ditawarkan.
    answer_exported = fields.Selection([*ANSWERS, ('never', 'Berkasnya belum pernah diunggah ke Coretax')], 'Keadaannya di Coretax ')

    @api.depends('move_id')
    def _compute_number(self):
        for wizard in self:
            wizard.has_number = bool(wizard.move_id.clickerp_fp_number)
            wizard.number = wizard.move_id.clickerp_fp_number or wizard.move_id.l10n_id_coretax_document.name

    def action_confirm(self):
        self.ensure_one()
        answer = self.answer if self.has_number else self.answer_exported
        if not answer:
            raise UserError(self.env._('Pilih keadaan Faktur Pajaknya di Coretax lebih dulu.'))
        self.move_id._clickerp_fp_withdraw(answer)
        return {'type': 'ir.actions.act_window_close'}
