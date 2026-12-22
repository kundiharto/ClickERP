"""Penandaan dampak revisi spesifikasi pada dokumen terbuka (penawaran pelanggan). Konten/aset (Fase 5–6) berlangganan peristiwa yang sama."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal


class SpecImpact(models.Model):
    _name = 'pi.spec.impact'
    _description = 'Dampak Revisi Spesifikasi'
    _order = 'state, id desc'
    _rec_name = 'target_name'

    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, ondelete='cascade', index=True, readonly=True)
    revision = fields.Integer('Revisi Spesifikasi', readonly=True)
    res_model = fields.Char('Model Terdampak', readonly=True, index=True)
    res_id = fields.Many2oneReference('Rekaman Terdampak', model_field='res_model', readonly=True, index=True)
    target_name = fields.Char('Terdampak', readonly=True)
    state = fields.Selection([('open', 'Perlu Diperiksa'), ('done', 'Sudah Diperiksa')], 'Status', default='open', required=True,
                             readonly=True, index=True, copy=False)
    note = fields.Char('Keterangan', readonly=True)
    resolved_by = fields.Many2one('res.users', 'Diperiksa Oleh', readonly=True)
    resolved_at = fields.Datetime('Diperiksa Pada', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company, readonly=True)

    _unique_target = models.Constraint('unique(product_tmpl_id, revision, res_model, res_id)', 'Dampak ini sudah tercatat.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Penandaan dampak dibuat otomatis oleh sistem saat spesifikasi berubah.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Gunakan tombol "Tandai Sudah Diperiksa".'))
        return super().write(vals)

    def action_open_target(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': self.res_model, 'res_id': self.res_id, 'view_mode': 'form'}

    def action_done(self):
        self.check_access('read')
        for rec in self.filtered(lambda r: r.state == 'open'):
            internal(rec.sudo()).write({'state': 'done', 'resolved_by': self.env.uid, 'resolved_at': self.env.cr.now()})
        return True

    @api.model
    def _flag_open_documents(self, product, revision, reason, occurred_at=None):
        """Tandai penawaran pelanggan yang masih terbuka (draf/terkirim) memuat produk ini.
        Hanya baris yang dibuat SEBELUM perubahan (yang dibuat sesudahnya sudah memakai spesifikasi terbaru).
        Satu penandaan terbuka per penawaran: revisi berikutnya memperbarui nomor revisinya, bukan menumpuk."""
        domain = [('product_id.product_tmpl_id', '=', product.id), ('order_id.state', 'in', ('draft', 'sent'))]
        if occurred_at:
            domain.append(('create_date', '<=', occurred_at))
        lines = self.env['sale.order.line'].sudo().search(domain)
        made = self.browse()
        for order in lines.order_id:
            same = self.sudo().search([('product_tmpl_id', '=', product.id), ('res_model', '=', 'sale.order'), ('res_id', '=', order.id)])
            if same.filtered(lambda r: r.revision >= revision):
                continue
            open_one = same.filtered(lambda r: r.state == 'open')
            if open_one:
                internal(open_one[:1]).write({'revision': revision, 'note': reason})
                continue
            made |= internal(self.sudo()).create({
                'product_tmpl_id': product.id, 'revision': revision, 'res_model': 'sale.order', 'res_id': order.id,
                'target_name': order.name, 'company_id': order.company_id.id, 'note': reason})
            order.message_post(body=self.env._(
                'Spesifikasi produk %(p)s berubah (revisi %(r)s). Periksa ulang isi penawaran sebelum dikirim ke pelanggan.',
                p=product.display_name, r=revision))
        return made
