from odoo import api, fields, models
from odoo.fields import Domain

# perubahan yang bisa mengubah kesiapan; spesifikasi, dokumen, dan identitas lewat `_pi_dossier_refresh`
WATCH = {'active', 'sale_ok', 'type', 'pi_state', 'pi_blocked', 'image_1920', 'description_sale', 'categ_id', 'company_id'}


class ProductTemplate(models.Model):
    _name = 'product.template'
    _inherit = ['product.template', 'clickerp.service.source.mixin']

    readiness_ids = fields.One2many('clickerp.product.readiness', 'product_tmpl_id', 'Kesiapan', groups='clickerp_pi_core.group_pi_user')
    web_publishable = fields.Boolean('Siap Tampil di Website', compute='_compute_web_publishable', search='_search_web_publishable',
                                     help='Dihitung dari status, foto, angka teknis, deskripsi, dan datasheet menurut ClickPublish ▸ Pengaturan. Tidak bisa diisi sendiri.')
    web_missing_count = fields.Integer('Syarat yang Kurang', compute='_compute_web_publishable')
    web_state = fields.Selection([('off', 'Tidak dinilai'), ('pending', 'Belum dihitung'), ('lacking', 'Masih kurang'), ('ready', 'Siap tampil')], 'Kesiapan Website', compute='_compute_web_publishable')

    @api.depends_context('company')
    def _compute_web_publishable(self):
        rows = {row.product_tmpl_id.id: row for row in self.env['clickerp.product.readiness'].sudo().search([('product_tmpl_id', 'in', self.ids), ('company_id', '=', self.env.company.id)])}
        company = self.env.company
        judged = self._origin.sudo().filtered_domain(self.env['clickerp.product.readiness']._product_domain(company)) if self.env['clickerp.publish.policy']._for(company).track_readiness else self.browse()
        for rec in self:
            row = rows.get(rec._origin.id)
            rec.web_publishable, rec.web_missing_count = bool(row and row.ready), row.missing_count if row else 0
            rec.web_state = 'off' if rec._origin not in judged else 'pending' if not row or not row.checked_at else 'ready' if row.ready else 'lacking'

    def _search_web_publishable(self, operator, value):
        if operator != 'in':
            return NotImplemented
        ready = Domain('readiness_ids', 'any!', [('company_id', '=', self.env.company.id), ('ready', '=', True)])
        return Domain.OR([ready if wanted else ~ready for wanted in set(map(bool, value))])

    def write(self, vals):
        res = super().write(vals)
        if WATCH & set(vals):
            self.env['clickerp.product.readiness']._mark(self)
        return res

    def _pi_photo_mode(self, company):
        return self.env['clickerp.publish.policy']._for(company).photo_mode

    def _pi_dossier_refresh(self):
        res = super()._pi_dossier_refresh()
        if self:
            self.env['clickerp.product.readiness']._mark(self)
        return res

    def action_pi_open_readiness(self):
        """Awalan `action_pi_` membuatnya juga berjalan dari layar varian."""
        self.ensure_one()
        self.check_access('read')
        row = self.env['clickerp.product.readiness']._for(self)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kesiapan: %s', self.name), 'res_model': row._name, 'res_id': row.id, 'views': [(False, 'form')]}

    # ------------------------------------------------------------------ asal permintaan layanan
    def _service_products(self):
        return self

    def _service_request_domain(self):
        """Juga yang diminta dari dokumen lain untuk produk ini."""
        return ['|', '&', *super()._service_request_domain(), ('product_ids', 'in', self.ids)]


class ProductProduct(models.Model):
    """Layar varian meminta untuk produk induknya, sehingga tidak ada dua daftar permintaan."""
    _name = 'product.product'
    _inherit = ['product.product', 'clickerp.service.source.mixin']

    def _service_request_domain(self):
        return self.product_tmpl_id._service_request_domain()

    def _service_products(self):
        return self.product_tmpl_id

    def action_request_service(self):
        return self.product_tmpl_id.action_request_service()
