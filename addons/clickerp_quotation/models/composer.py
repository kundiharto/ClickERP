from odoo import SUPERUSER_ID, api, fields, models

from odoo.addons.clickerp_wa_hub.lib import text

from .sale_order import PICK


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _sales_template_owner(self):
        """Sales yang templat pribadinya boleh dipakai pengguna ini: salesperson penawaran, bila itu dirinya atau ia punya hak “Pilih Salesperson”."""
        self.ensure_one()
        user, owner = self.env.user, self.sudo().user_id
        allowed = owner and self.state in ('draft', 'sent') and (owner == user or user.id == SUPERUSER_ID or user.has_group(PICK))
        return owner if allowed else self.env['res.users']

    def _sales_templates(self, channel):
        owner = self._sales_template_owner()
        Template = self.env['clickerp.sales.template'].sudo()
        return Template.search([('user_id', '=', owner.id), ('channel', '=', channel)]) if owner else Template

    def action_quotation_send(self):
        action = super().action_quotation_send()
        context = action.get('context') or {}
        # Pro forma dan pesanan yang sudah dikonfirmasi tetap memakai templat umum.
        if len(self) == 1 and not self.env.context.get('proforma') and isinstance(context, dict) and context.get('default_template_id'):
            action['context'] = {**context, 'sales_template_base': context['default_template_id']}
        return action


class WaAdapter(models.AbstractModel):
    _inherit = 'clickerp.wa.adapter'

    @api.model
    def _read(self, record):
        data = super()._read(record)
        if record._name == 'sale.order' and record.state in ('draft', 'sent'):
            hold = record._quote_hold_message()
            if hold:
                data['blockers'].append(hold)
        if record._name == 'sale.order':
            who = self.env['clickerp.sales.profile']._identity(record.user_id, data['company'])
            data['variables'].update(salesperson=who['name'], telepon_sales=who['phone'], email_sales=who['email'], website_sales=who['website'])
        return data


class WaComposer(models.TransientModel):
    _inherit = 'clickerp.wa.composer'

    def _template_owner(self):
        record = self._record()
        return record._sales_template_owner() if record._name == 'sale.order' else super()._template_owner()

    def _analyse(self):
        state, record = super()._analyse(), self._record()
        if record._name == 'sale.order' and record.discount_pending:
            note = self.env._('Diskon yang diajukan masih menunggu keputusan. Pesan ini memakai harga lama.')
            state['warning'] = '\n'.join(filter(None, [state['warning'], note]))
        return state


class MailComposeMessage(models.TransientModel):
    _inherit = 'mail.compose.message'

    # sudo: jendela email dipakai semua bagian, dan mengisi kolom ini menuntut hak baca atas templat sales walau isinya kosong. Pemiliknya tetap diperiksa di _sales_template_owner.
    sales_template_ids = fields.Many2many('clickerp.sales.template', compute='_compute_sales_template_ids', compute_sudo=True)
    sales_template_id = fields.Many2one('clickerp.sales.template', 'Templat Sales', compute='_compute_sales_template_id', store=True, readonly=False,
                                        compute_sudo=False, domain="[('id', 'in', sales_template_ids)]", ondelete='set null',
                                        help='Templat pribadi salesperson penawaran ini. Kosongkan untuk memakai templat umum.')

    discount_note = fields.Char(compute='_compute_discount_note', compute_sudo=False)

    @api.depends('model', 'res_ids')
    def _compute_discount_note(self):
        """Pengirim diberi tahu, tidak dihalangi: pelanggan kadang memang menunggu penawaran dengan harga yang sekarang."""
        for composer in self:
            orders = self.env['sale.order'].browse(composer._evaluate_res_ids() if composer.model == 'sale.order' else [])
            composer.discount_note = any(orders.mapped('discount_pending')) and self.env._('Diskon yang diajukan masih menunggu keputusan. Email ini memakai harga lama.')

    def _sales_order(self):
        """Penawaran yang sedang dikirim dari tombol Kirim, selain itu kosong."""
        self.ensure_one()
        ids = self._evaluate_res_ids() if self.model == 'sale.order' and self.composition_mode == 'comment' else []
        return self.env['sale.order'].browse(ids if len(ids) == 1 and self.env.context.get('sales_template_base') else [])

    @api.depends('model', 'res_ids', 'composition_mode')
    @api.depends_context('uid', 'sales_template_base')
    def _compute_sales_template_ids(self):
        for composer in self:
            order = composer._sales_order()
            composer.sales_template_ids = order._sales_templates('email') if order else False

    @api.depends('model', 'res_ids', 'composition_mode', 'template_id')
    def _compute_sales_template_id(self):
        """Templat pribadi teratas. Bila pengguna memilih templat umum lain, pilihan itu yang dipakai."""
        base = self.env.context.get('sales_template_base')
        for composer in self:
            composer.sales_template_id = (
                composer._sales_order()._sales_templates('email')[:1] if base and composer.template_id.id == base and composer._sales_order() else False)

    def _sales_text(self):
        """(judul, isi) dari templat pribadi yang sah, selain itu kosong."""
        self.ensure_one()
        order, template = self._sales_order(), self.sales_template_id
        # Dihitung ulang di server: daftar pilihan yang dikirim balik oleh browser tidak dipercaya.
        if not order or not template or template._origin not in order._sales_templates('email'):
            return None
        order.check_access('read')
        values = self.env['clickerp.wa.adapter']._read(order)['variables']
        if text.LINK in text.variables_in(template.sudo().body_html) or text.LINK in text.variables_in(template.sudo().subject):
            values[text.LINK] = order.get_base_url() + order.sudo().get_portal_url()
        return template.sudo()._render_email(values)

    @api.depends('sales_template_id')
    def _compute_subject(self):
        super()._compute_subject()
        for composer in self:
            if content := composer._sales_text():
                composer.subject = content[0]

    @api.depends('sales_template_id')
    def _compute_body(self):
        super()._compute_body()
        for composer in self:
            if content := composer._sales_text():
                composer.body = content[1]
