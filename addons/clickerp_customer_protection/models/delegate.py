from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .control import APPROVER

ENDING = object()       # mengakhiri pendampingan sendiri selalu boleh


class CustomerDelegate(models.Model):
    """Sales lain boleh melayani untuk sementara. PJ-nya tidak berubah."""
    _name = 'clickerp.customer.delegate'
    _description = 'Pendamping Pelanggan'
    _order = 'date_to desc, id desc'

    partner_id = fields.Many2one('res.partner', 'Pelanggan', required=True, index=True, ondelete='cascade', domain="[('parent_id', '=', False)]")
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    owner_id = fields.Many2one(related='partner_id.user_id', string='PJ')
    user_id = fields.Many2one('res.users', 'Pendamping', required=True, index=True, domain="[('share', '=', False)]")
    date_to = fields.Date('Sampai', required=True, default=lambda s: fields.Date.add(fields.Date.context_today(s), days=30))
    reason = fields.Char('Alasan', required=True)
    granted_by = fields.Many2one('res.users', 'Diberikan Oleh', readonly=True, default=lambda s: s.env.user)

    @api.depends('partner_id', 'user_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.partner_id.name or "-"} · {rec.user_id.name or "-"}'

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [{**vals, 'partner_id': self.env['res.partner'].browse(vals.get('partner_id')).commercial_partner_id.id, 'granted_by': self.env.uid} for vals in vals_list]
        records = super().create(vals_list)
        records._check_right()
        for rec in records:
            rec._check_length()
            if rec.date_to < fields.Date.context_today(rec):
                raise ValidationError(self.env._('Tanggal akhirnya sudah lewat.'))
            rec.partner_id.sudo().message_post(body=self.env._('%(user)s mendampingi pelanggan ini sampai %(day)s. Alasan: %(why)s', user=rec.user_id.name,
                                                               day=fields.Date.to_string(rec.date_to), why=rec.reason), partner_ids=rec.user_id.partner_id.ids)
        return records

    def write(self, vals):
        self._check_right()
        if {'partner_id', 'user_id', 'granted_by', 'company_id'} & set(vals):
            raise UserError(self.env._('Akhiri pendampingan ini, lalu buat yang baru.'))
        res = super().write(vals)
        self._check_length()
        return res

    def _check_length(self):
        for rec in self:
            limit = self.env['clickerp.sale.control'].sudo()._protection(rec.company_id).delegate_days
            if limit and rec.date_to > fields.Date.add(fields.Date.context_today(rec), days=limit):
                raise ValidationError(self.env._('Pendampingan paling lama %s hari. Untuk seterusnya, klik “Ganti PJ” di kontaknya.', limit))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Klik “Akhiri”. Catatannya tetap tersimpan.'))

    def _check_right(self):
        """PJ-nya sendiri atau penyetuju. Pendamping tidak dapat menunjuk dirinya."""
        if self.env.su:
            return
        if self.env.user in self.user_id and self.env.user.has_group(APPROVER) and not self.env.context.get('delegate_end') is ENDING:
            raise AccessError(self.env._('Anda tidak dapat menunjuk diri sendiri. Minta PJ-nya atau penyetuju lain.'))
        if self.env.user.has_group(APPROVER):
            return
        if self.filtered(lambda r: r.partner_id.sudo().user_id != self.env.user):
            raise AccessError(self.env._('Pendamping hanya dapat ditunjuk PJ pelanggannya atau penyetuju.'))

    def action_end(self):
        self.with_context(delegate_end=ENDING).write({'date_to': fields.Date.subtract(fields.Date.context_today(self), days=1)})
