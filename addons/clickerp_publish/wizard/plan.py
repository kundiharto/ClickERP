from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.request import CONTENT

PRODUCT_FIELD = {'clickerp.product.readiness': 'product_tmpl_id', 'pi.product.website': 'product_tmpl_id'}


class PublishPlan(models.TransientModel):
    """Rencana tampil untuk beberapa produk di beberapa website sekaligus."""
    _name = 'clickerp.publish.plan'
    _description = 'Tetapkan Rencana Tampil'

    product_ids = fields.Many2many('product.template', 'clickerp_publish_plan_product_rel', string='Produk', required=True)
    website_ids = fields.Many2many('pi.website', 'clickerp_publish_plan_website_rel', string='Website', required=True, domain="[('company_id', 'in', company_ids)]")
    company_ids = fields.Many2many('res.company', compute='_compute_company_ids')
    intent = fields.Selection(lambda self: self.env['pi.product.website']._fields['intent'].selection, 'Rencana', default='publish', required=True)
    reason = fields.Char('Alasan', help='Mis. hak distribusinya hanya untuk website tertentu.')
    request_id = fields.Many2one('pi.creative.request', readonly=True)
    summary = fields.Char(compute='_compute_summary')

    @api.model
    def default_get(self, names):
        """Dibuka dari daftar Produk, Kesiapan Produk, atau Produk × Website: yang dicentang menjadi produknya."""
        values = super().default_get(names)
        model, ids = self.env.context.get('active_model'), self.env.context.get('active_ids') or []
        if 'product_ids' in names and not values.get('product_ids') and ids:
            if model == 'product.template':
                values['product_ids'] = [(6, 0, ids)]
            elif model in PRODUCT_FIELD:
                values['product_ids'] = [(6, 0, self.env[model].browse(ids)[PRODUCT_FIELD[model]].ids)]
        return values

    @api.depends('request_id')
    def _compute_company_ids(self):
        for rec in self:
            rec.company_ids = rec.request_id.sudo().company_id or self.env.companies

    @api.depends('product_ids', 'website_ids', 'intent')
    def _compute_summary(self):
        for rec in self:
            products = rec.product_ids._origin
            pairs, waiting = len(products) * len(rec.website_ids), len(products.filtered(lambda p: not p.web_publishable))
            text = self.env._('%s pasangan produk dan website.', pairs) if pairs else ''
            if pairs and waiting and rec.intent == 'publish':
                text += ' ' + self.env._('%s produk belum siap tampil; rencananya tetap bisa dicatat.', waiting)
            rec.summary = text or False

    def action_apply(self):
        """Yang sudah punya baris diperbarui, yang belum dibuatkan. Alamat halaman dan publikasinya tidak disentuh."""
        self.ensure_one()
        if not (self.env.su or self.env.user.has_group(CONTENT)):
            raise AccessError(self.env._('Hanya tim Konten & Web yang menetapkan rencana tampil.'))
        if not self.product_ids or not self.website_ids:
            raise UserError(self.env._('Pilih produk dan websitenya dulu.'))
        Page, order = self.env['pi.product.website'], self.request_id
        if order:
            order.check_access('read')
            foreign = self.website_ids.filtered(lambda w: w.company_id != order.sudo().company_id)
            if foreign:
                raise UserError(self.env._('%(w)s milik perusahaan lain dari permintaan %(r)s.', w=foreign[0].name, r=order.name))
        for product in self.product_ids:
            wrong = product.company_id and self.website_ids.filtered(lambda w, p=product: w.company_id != p.company_id)
            if wrong:
                raise UserError(self.env._('%(p)s milik perusahaan lain dari %(w)s.', p=product.display_name, w=wrong[0].name))
        # Alasan hanya untuk larangan. Yang kosong tidak menghapus alasan yang sudah ditulis.
        values = {'intent': self.intent, **({'intent_reason': self.reason} if self.reason and self.intent == 'do_not_publish' else {})}
        known = Page.search([('product_tmpl_id', 'in', self.product_ids.ids), ('website_id', 'in', self.website_ids.ids)])
        changed = known.filtered(lambda r: any(r[name] != value for name, value in values.items()))
        changed.write(values)
        have = {(r.product_tmpl_id.id, r.website_id.id) for r in known}
        created = Page.create([{'product_tmpl_id': product.id, 'website_id': site.id, **values}
                               for product in self.product_ids for site in self.website_ids if (product.id, site.id) not in have])
        notes = [self.env._('%(a)s rencana baru, %(b)s diubah, %(c)s sudah sesuai.', a=len(created), b=len(changed), c=len(known) - len(changed))]
        if order:       # pilihan terakhir yang berlaku, supaya website yang salah pilih tidak ditunggu selamanya
            before = order.sudo().website_ids
            after = self.website_ids if self.intent == 'publish' else before - self.website_ids
            order.sudo().write({'website_ids': [(6, 0, after.ids)]})
            left = (before - after).filtered(lambda w: self.intent == 'publish' and Page.search_count([('website_id', '=', w.id), ('product_tmpl_id', 'in', self.product_ids.ids), ('intent', '=', 'publish')], limit=1))
            if left:
                notes.append(self.env._('Rencana di %s masih tercatat Harus tampil; ubah di ClickPublish ▸ Website ▸ Produk × Website bila keliru.', ', '.join(left.mapped('name'))))
        up = (known | created).filtered(lambda r: r.publication_state == 'forbidden')
        if up:
            notes.append(self.env._('%s halaman masih tayang dan harus ditarik. Lihat saringan “Dilarang, masih tayang”.', len(up)))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'warning' if len(notes) > 1 else 'success', 'sticky': len(notes) > 1, 'message': ' '.join(notes),
            'next': {'type': 'ir.actions.act_window_close'}}}
