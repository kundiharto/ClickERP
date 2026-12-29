import logging
from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import clean_context

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from ..lib import sharing

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    attribution_ids = fields.One2many('clickerp.attribution', 'order_id', readonly=True)
    attribution_seen = fields.Boolean(compute='_compute_attribution_seen')

    @api.depends_context('uid')
    @api.depends('attribution_ids')
    def _compute_attribution_seen(self):
        for order in self:
            found = order.sudo().attribution_ids
            order.attribution_seen = bool(found) and found.with_env(self.env).has_access('read')

    def _action_confirm(self):
        res = super()._action_confirm()
        cron = self.env.ref('clickerp_sales_attribution.cron_collect', raise_if_not_found=False)
        if cron:
            cron.sudo()._trigger()
        return res

    def action_open_attribution(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kontribusi'), 'res_model': 'clickerp.attribution', 'res_id': self.sudo().attribution_ids.id, 'views': [(False, 'form')]}


class Inquiry(models.Model):
    _inherit = 'pi.inquiry'

    first_pic_id = fields.Many2one('res.users', 'PIC Pertama', readonly=True, copy=False, ondelete='set null', help='Tetap tersimpan walau PIC-nya berganti.')

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for record in records.sudo():
            record.first_pic_id = record.owner_id
        return records

    def write(self, vals):
        if 'first_pic_id' in vals and not self.env.su:
            raise AccessError(self.env._('PIC pertama tidak diubah.'))
        for record in self.sudo().filtered(lambda r: not r.first_pic_id) if vals.get('owner_id') else ():
            record.first_pic_id = record.owner_id or vals['owner_id']       # Inquiry yang ada sebelum kolom ini lahir
        return super().write(vals)


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _post(self, soft=True):
        posted = super()._post(soft)
        for move in posted.filtered(lambda m: m.move_type == 'out_invoice').sudo():
            try:
                with self.env.cr.savepoint():
                    move._split_by_contribution()
            except Exception:       # pembagian komisi tidak boleh menahan faktur
                _logger.exception('Pembagian komisi faktur %s gagal diterapkan', move.name)
                move.message_post(body=self.env._('Pembagian komisinya belum bisa diterapkan. Buka Pembagian Komisi untuk mengisinya.'))
        return posted

    def _split_by_contribution(self):
        """Terapkan pembagian yang terakhir disetujui. → faktur yang tidak bisa disentuh. Baris tanpa pesanan, dan pesanan tanpa keputusan, tetap milik penjualnya."""
        skipped, Split = self.browse(), self.env['hcm.commission.split'].sudo()
        orders = self.sudo().invoice_line_ids.sale_line_ids.order_id
        ready = {rec.order_id.id: rec for rec in self.env['clickerp.attribution'].sudo().search([('order_id', 'in', orders.ids), ('state', '!=', 'cancelled')]) if rec.agreed}
        if not ready:
            return skipped
        taken = self._commission_taken()
        for move in self.sudo():
            values = defaultdict(float)
            for line in move.invoice_line_ids.filtered(lambda l: l.display_type == 'product'):
                values[line.sale_line_ids.order_id[:1].id] += line.price_subtotal
            mine = [ready[key] for key in values if key in ready]
            if not mine:
                continue
            split = Split.search([('invoice_id', '=', move.id)])
            seller = self.env['hcm.commission.period']._seller(move.sold_by_user_id or move.invoice_user_id, move.company_id)
            shares = {key: {employee: percent for _user, employee, percent, _why in ready[key].agreed} if key in ready else {seller.id: 100} for key in values}
            known = self.env['hr.employee'].sudo().with_context(active_test=False).browse({who for one in shares.values() for who in one if who}).exists().ids
            if split.is_locked or (split and not split.attribution_id) or move.id in taken or any(who not in known for one in shares.values() for who in one):
                skipped += move
                continue
            lines = [(0, 0, {'employee_id': who, 'percent': value}) for who, value in sharing.blend([(value, shares[key]) for key, value in values.items()]).items()]
            if split:
                internal(split).write({'attribution_id': mine[0].id, 'line_ids': [(5, 0, 0), *lines]})
            else:
                internal(Split.with_context(clean_context(self.env.context))).create({'invoice_id': move.id, 'attribution_id': mine[0].id, 'line_ids': lines})
        return skipped

    def _commission_taken(self):
        """Faktur yang komisinya sudah diperiksa atau terkunci tanpa pembagian: membaginya sekarang akan membayar dua kali."""
        return set(self.env['hcm.commission.entry'].sudo().search([('source_invoice_id', 'in', self.ids), ('period_id.state', '!=', 'draft')]).source_invoice_id.ids)


class CommissionPeriod(models.Model):
    _inherit = 'hcm.commission.period'

    def action_compute(self):
        """Pembagian yang disetujui saat periodenya sedang diperiksa menyusul begitu periodenya dihitung ulang."""
        self.check_access('write')
        for rec in self.env['clickerp.attribution'].sudo().search([('unapplied', '=', True), ('company_id', 'in', self.company_id.ids)]):
            rec._apply()
        return super().action_compute()


class CommissionSplit(models.Model):
    _inherit = 'hcm.commission.split'

    attribution_id = fields.Many2one('clickerp.attribution', 'Dari Kontribusi', readonly=True, copy=False, index='btree_not_null', ondelete='set null')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            self = self.with_context(clean_context(self.env.context)) if self.env.context.get('default_attribution_id') else self
            for vals in vals_list:
                vals.pop('attribution_id', None)
        splits = super().create(vals_list)
        splits._check_interest()
        return splits

    def write(self, vals):
        if not is_internal(self.env):
            vals = {name: value for name, value in vals.items() if name != 'attribution_id'}
        if {'invoice_id', 'line_ids'} & set(vals):
            self._check_decided()
            self._check_interest()
        res = super().write(vals)
        if {'invoice_id', 'line_ids'} & set(vals):
            self._check_interest()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_by_others(self):
        self._check_decided()
        self._check_interest()

    def _check_decided(self):
        if not is_internal(self.env) and self.attribution_id:
            raise UserError(self.env._('Pembagian ini berasal dari Kontribusi yang sudah disetujui. Buka kontribusinya, lalu klik “Tinjau Ulang” untuk mengubahnya.'))

    def _check_interest(self):
        """Yang ikut menerima bagiannya tidak mengaturnya sendiri."""
        if is_internal(self.env) or self.env.su:
            return
        for split in self.sudo():
            people = split.line_ids.employee_id.user_id | split.invoice_id.sold_by_user_id | split.invoice_id.invoice_user_id
            rule = self.env['clickerp.contribution.policy'].sudo().search([('company_id', '=', split.company_id.id)], limit=1)
            if self.env.user in people and rule.self_split != 'allowed':
                raise AccessError(self.env._('Anda penjual atau penerima bagian komisi faktur ini, jadi pembagiannya harus diatur orang lain.'))


class CommissionSplitLine(models.Model):
    _inherit = 'hcm.commission.split.line'

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.split_id._check_decided()
        lines.split_id._check_interest()
        return lines

    def write(self, vals):
        self.split_id._check_decided()
        self.split_id._check_interest()
        res = super().write(vals)
        self.split_id._check_interest()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_by_others(self):
        self.split_id._check_decided()
        self.split_id._check_interest()
