from odoo import api, fields, models
from odoo.exceptions import AccessError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    owner_note = fields.Char(compute='_compute_owner_note', compute_sudo=True)
    crossed_owner_id = fields.Many2one('res.users', 'PJ Pelanggan Saat Ditawari', readonly=True, copy=False, index='btree_not_null',
                                       help='Terisi bila penawaran ini dikirim ke pelanggan terlindungi milik sales lain.')

    def _owner_conflict(self):
        self.ensure_one()
        if not self.partner_id or self.state not in ('draft', 'sent'):
            return None
        return self.partner_id._owner_conflict(self.user_id, self.company_id or self.env.company)

    @api.depends('partner_id', 'user_id', 'state', 'company_id')
    def _compute_owner_note(self):
        for order in self:
            conflict = order._owner_conflict()
            # Bila ditahan, sebabnya sudah tertulis di pita persetujuan.
            order.owner_note = self.env._('%s Kabari dulu. Bila memang perlu pindah, klik “Ganti PJ” di kontak pelanggannya.', conflict['text']) if conflict and conflict['mode'] == 'warn' else False

    def _control_issues(self, approvals=None, term=None):
        issues = super()._control_issues(approvals, term)
        conflict = self._owner_conflict() if self.state == 'draft' and not self._quote_from_finished_work() else None
        issues['owner'] = conflict['text'] if conflict and conflict['mode'] == 'hold' else None
        if issues['owner']:
            known = self.sudo().exception_ids.filtered(lambda e: e.state == 'approved') if approvals is None else approvals
            if any(e.owner_needed and e.partner_id == self.partner_id and e.quoted_by == self.user_id for e in known):
                issues['owner'] = None
        issues['open'] = bool(issues['open'] or issues['owner'])
        return issues

    def _control_texts(self, issues):
        return super()._control_texts(issues) + ([issues['owner'].rstrip('.')] if issues.get('owner') else [])

    def _quote_store_version(self, **extra):
        res = super()._quote_store_version(**extra)
        for order in self.sudo():
            conflict = order._owner_conflict()
            if conflict and conflict['owner']:
                order.crossed_owner_id = conflict['owner']
        self._protection_sync()
        return res

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            vals_list = [{k: v for k, v in vals.items() if k != 'crossed_owner_id'} for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        if 'crossed_owner_id' in vals and not self.env.su:
            raise AccessError(self.env._('Jejak penawaran ke pelanggan sales lain diisi sistem.'))
        before = {order.partner_id for order in self} if 'partner_id' in vals else set()
        crossed = {}
        if vals.get('state') == 'sale':     # dikonfirmasi langsung dari draf, tanpa pernah dikirim
            crossed = {order: conflict['owner'] for order in self.sudo() if not order.crossed_owner_id and (conflict := order._owner_conflict()) and conflict['owner']}
        res = super().write(vals)
        for order, owner in crossed.items():
            order.crossed_owner_id = owner
        if {'state', 'partner_id'} & set(vals):
            self._protection_sync(self.env['res.partner'].union(*before))
        return res

    def _protection_sync(self, more=None):
        for company, orders in self.filtered('partner_id').grouped('company_id').items():
            self.env['clickerp.customer.protection']._sync(orders.partner_id | (more or self.env['res.partner']), company)


class SaleException(models.Model):
    _inherit = 'clickerp.sale.exception'

    owner_needed = fields.Boolean('Pelanggan Sales Lain', readonly=True)
    quoted_by = fields.Many2one('res.users', 'Sales yang Menawarkan', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            order = self.env['sale.order'].browse(vals.get('order_id'))
            conflict = order._owner_conflict()
            vals.update(owner_needed=bool(conflict and conflict['mode'] == 'hold'), quoted_by=order.user_id.id)
        return super().create(vals_list)
