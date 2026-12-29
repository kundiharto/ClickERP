from odoo import api, fields, models


class BondExtend(models.TransientModel):
    _name = 'clickerp.tender.bond.extend'
    _description = 'Perpanjang Jaminan'

    bond_id = fields.Many2one('clickerp.tender.bond', 'Jaminan', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='bond_id.currency_id')
    date_old = fields.Date(related='bond_id.date_end', string='Berlaku Sekarang Sampai')
    date_new = fields.Date('Diperpanjang Sampai', required=True)
    claim_until = fields.Date('Batas Klaim', compute='_compute_claim_until', store=True, readonly=False)
    number = fields.Char('Nomor Baru', help='Isi bila penerbitnya memberi nomor lain.')
    fee = fields.Monetary('Biaya Provisi')
    deposit = fields.Monetary('Tambahan Uang yang Ditahan')
    note = fields.Char('Catatan')
    file_ids = fields.Many2many('ir.attachment', 'clickerp_tender_bond_extend_file', string='Berkas')

    @api.depends('date_new')
    def _compute_claim_until(self):
        """Jarak batas klaimnya mengikuti jaminan yang lama."""
        for wizard in self:
            old = wizard.bond_id
            wizard.claim_until = wizard.date_new + (old.claim_until - old.date_end) if wizard.date_new and old.claim_until and old.date_end else False

    def action_confirm(self):
        self.ensure_one()
        self.bond_id._extend({'date_new': self.date_new, 'claim_until': self.claim_until, 'number': (self.number or '').strip() or False, 'fee': self.fee, 'deposit': self.deposit, 'note': self.note, 'files': self.file_ids.ids})
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
