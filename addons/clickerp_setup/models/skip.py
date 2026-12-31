from odoo import fields, models


class SetupSkip(models.Model):
    """Langkah yang sengaja dilewati, beserta alasannya. Diubah hanya lewat halaman pemandunya."""
    _name = 'clickerp.setup.skip'
    _description = 'Langkah Persiapan yang Dilewati'
    _order = 'id desc'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, ondelete='cascade')
    key = fields.Char('Langkah', required=True, readonly=True)
    reason = fields.Char('Alasan', required=True, readonly=True)
    user_id = fields.Many2one('res.users', 'Dilewati Oleh', required=True, readonly=True, default=lambda self: self.env.user)

    _once = models.Constraint('UNIQUE(company_id, key)', 'Langkah ini sudah dilewati.')
