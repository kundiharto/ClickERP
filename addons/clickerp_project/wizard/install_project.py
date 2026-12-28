from odoo import api, fields, models
from odoo.exceptions import UserError


class InstallProject(models.TransientModel):
    """Hanya muncul bila perusahaan memakai lebih dari satu templat instalasi."""
    _name = 'clickerp.install.project'
    _description = 'Buat Proyek Instalasi'

    order_id = fields.Many2one('sale.order', 'Pesanan', required=True, readonly=True, ondelete='cascade')
    allowed_template_ids = fields.Many2many('project.project', compute='_compute_allowed_template_ids')
    template_id = fields.Many2one('project.project', 'Templat', required=True, domain="[('id', 'in', allowed_template_ids)]", ondelete='cascade')

    @api.depends('order_id')
    def _compute_allowed_template_ids(self):
        for wizard in self:
            wizard.allowed_template_ids = (wizard.order_id.company_id or self.env.company)._install_templates()

    def action_create(self):
        self.ensure_one()
        self.order_id.check_access('read')
        if self.template_id not in self.allowed_template_ids:
            raise UserError(self.env._('Templat ini tidak dipakai untuk instalasi. Pilih templat lain.'))
        self.order_id._create_install_project(self.template_id)
        return self.order_id.action_open_install_project()


class ProjectTemplateCreateWizard(models.TransientModel):
    """Pengelola proyek yang tidak punya hak Penjualan mengetik nomor pesanannya di jendela proyek baru bawaan Odoo.

    Pesanannya dicari dengan sudo hanya menurut nomor yang persis sama; yang dipakai cuma nama pelanggan dan janji kirimnya, tanpa harga."""
    _inherit = 'project.template.create.wizard'

    install_template = fields.Boolean(compute='_compute_install_template')
    install_order_ref = fields.Char('Nomor Pesanan', help='Isi bila proyek ini untuk pesanan yang sudah dikonfirmasi. Nama, pelanggan, dan tenggatnya terisi sendiri.')

    @api.depends('template_id')
    def _compute_install_template(self):
        templates = self.env.company._install_templates()
        for wizard in self:
            wizard.install_template = wizard.template_id in templates

    def _install_order(self):
        number = (self.install_order_ref or '').strip().upper()
        if not number or not self.install_template:
            return self.env['sale.order'].sudo()
        self.env['project.project'].check_access('create')
        order = self.env['sale.order'].sudo().search([('name', 'in', [number, self.install_order_ref.strip()]), ('company_id', '=', self.env.company.id), ('state', '=', 'sale')], limit=1)
        if not order:
            raise UserError(self.env._('Tidak ada pesanan %s yang sudah dikonfirmasi. Periksa nomornya, atau tanyakan ke Penjualan.', number))
        if order.install_project_id:
            raise UserError(self.env._('Pesanan %(order)s sudah punya proyek: %(project)s.', order=order.name, project=order.install_project_id.name))
        return order

    @api.onchange('install_order_ref')
    def _onchange_install_order_ref(self):
        try:
            order = self._install_order()
        except UserError as error:
            return {'warning': {'title': self.env._('Nomor Pesanan'), 'message': error.args[0]}}
        if order:
            self.update(order._install_values())

    def _create_project_from_template(self):
        order = self._install_order()
        if not order:
            return super()._create_project_from_template()
        values = {name: self[name] for name in ('name', 'date_start', 'date', 'alias_name') if self[name]}
        if self.alias_domain_id:
            values['alias_domain_id'] = self.alias_domain_id.id
        return order.sudo(self.env.su)._create_install_project(self.template_id, values, self.role_to_users_ids)
