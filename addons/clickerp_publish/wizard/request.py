from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from odoo.addons.clickerp_pi_creative.models.request import STATES

from ..lib import registry


class ServiceRequest(models.TransientModel):
    """Layar "Minta Layanan". Isinya hanya usulan; registri memeriksa dan menyusun ulang semuanya saat dikirim."""
    _name = 'clickerp.service.request'
    _description = 'Minta Layanan'

    source_model = fields.Char(readonly=True)
    source_id = fields.Integer(readonly=True)
    source_name = fields.Char('Dari', compute='_compute_source')
    available_ids = fields.Many2many('clickerp.publish.service', compute='_compute_source')
    service_id = fields.Many2one('clickerp.publish.service', 'Layanan', domain="[('id', 'in', available_ids)]")
    need = fields.Text('Kebutuhan', help='Yang perlu diketahui pelaksananya. Data produk tidak perlu ditulis lagi.')
    due_date = fields.Date('Dibutuhkan Paling Lambat', help='Kosong memakai tenggat dokumennya, atau tenggat biasa layanan ini.')
    product_ids = fields.Many2many('product.template', 'clickerp_service_request_product_rel', string='Produk')
    pick_products = fields.Boolean(compute='_compute_carried')
    needs_product = fields.Boolean(compute='_compute_carried')
    ask = fields.Char(compute='_compute_carried')
    carried = fields.Html('Ikut Terkirim', compute='_compute_carried', sanitize=False)
    same = fields.Html(compute='_compute_same', sanitize=False)

    @api.model
    def _open_for(self, record=None, code=None):
        Service = self.env['clickerp.service.registry']
        available = Service._available(record)
        if not available:
            raise UserError(self.env._('Belum ada layanan yang bisa Anda minta dari sini.'))
        chosen = available.filtered(lambda l: l.code == code) or (available if len(available) == 1 else available.browse())
        context = record._service_context() if record is not None else {}
        return self.create({'source_model': record._name if record is not None else False, 'source_id': record.id if record is not None else 0, 'service_id': chosen.id, 'need': context.get('need') or False})

    def _record(self):
        """Dokumen asalnya, diperiksa dengan hak pengguna setiap kali dibaca."""
        self.ensure_one()
        return self.env['clickerp.service.registry']._source(self.source_model, self.source_id)

    @api.depends('source_model', 'source_id')
    def _compute_source(self):
        for rec in self:
            try:
                source = rec._record()
            except (AccessError, UserError):
                rec.source_name, rec.available_ids = False, False
                continue
            rec.source_name = source.display_name if source is not None else False
            rec.available_ids = self.env['clickerp.service.registry']._available(source)

    @api.depends('service_id', 'source_model', 'source_id', 'product_ids')
    def _compute_carried(self):
        Service = self.env['clickerp.service.registry']
        for rec in self:
            service = registry.SERVICES.get(rec.service_id.code)
            try:
                source = rec._record()
            except (AccessError, UserError):
                source = None
            own = source._service_products() if source is not None else self.env['product.template']
            rec.pick_products, rec.needs_product, rec.ask = not own, bool(service and service.needs_product and not own), service.ask if service else False
            products = own or rec.product_ids._origin
            lines = Service._fact_lines(Service._facts(products)) if products else []
            if source is not None:
                context = source._service_context()
                lines = [line for line in (context.get('audience'), *context.get('references', ())) if line] + lines
            rec.carried = Markup('<ul class="mb-0">%s</ul>') % Markup('').join(Markup('<li>%s</li>') % line.lstrip('- ') for line in lines) if lines else False

    @api.depends('service_id', 'source_model', 'source_id', 'product_ids')
    def _compute_same(self):
        labels = dict(STATES)
        for rec in self:
            try:
                source = rec._record()
            except (AccessError, UserError):
                source = None
            if rec.service_id.code not in registry.SERVICES:
                rec.same = False
                continue
            Service = self.env['clickerp.service.registry']
            own = source._service_products() if source is not None else None
            found = Service._open_same(rec.service_id.code, source, own or rec.product_ids._origin)
            rows = [self.env._('%(n)s, diminta %(u)s, %(s)s, tenggat %(d)s', n=r.name, u=r.requester_id.name, s=labels[r.state].lower(), d=format_date(self.env, r.due_date) if r.due_date else '-') for r in found]
            rec.same = Markup('<ul class="mb-0">%s</ul>') % Markup('').join(Markup('<li>%s</li>') % row for row in rows) if rows else False

    def _send(self, force):
        self.ensure_one()
        if not self.service_id:
            raise UserError(self.env._('Pilih layanannya dulu.'))
        source = self._record()
        request = self.env['clickerp.service.registry']._request(self.service_id.code, source, need=self.need, due=self.due_date, products=self.product_ids, force=force)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'title': self.env._('Permintaan terkirim'), 'message': self.env._('%s. Anda dikabari saat selesai.', request.name),
            'next': {'type': 'ir.actions.act_window_close'}}}

    def action_send(self):
        return self._send(False)

    def action_send_anyway(self):
        """Sudah ada yang serupa, dan pemohon tahu."""
        return self._send(True)
