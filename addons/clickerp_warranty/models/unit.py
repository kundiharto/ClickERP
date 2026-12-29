"""Garansi di kartu Alat Pelanggan. Mulainya memakai hitungan yang sama dengan tiket, jadi keduanya tidak pernah berbeda."""
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools import format_date

from .policy import MANAGER

STATES = [('valid', 'Masih Garansi'), ('soon', 'Segera Habis'), ('expired', 'Garansi Habis'), ('none', 'Tanpa Garansi')]
TYPED = {'warranty_start', 'warranty_months'}


class CustomerUnit(models.Model):
    _inherit = 'clickerp.customer.unit'

    warranty_start = fields.Date('Garansi Mulai', tracking=True, copy=True)
    warranty_months = fields.Integer('Garansi (bulan)', tracking=True, copy=True)
    warranty_source = fields.Char('Dasar Garansi', readonly=True, copy=True)
    warranty_end = fields.Date('Garansi Sampai', compute='_compute_warranty_end', store=True, index=True, compute_sudo=True)
    warranty_state = fields.Selection(STATES, 'Garansi', compute='_compute_warranty_state', search='_search_warranty_state')
    extension_ids = fields.One2many('clickerp.warranty.extension', 'unit_id', 'Perpanjangan', readonly=True)
    warranty_typed = fields.Boolean(readonly=True, copy=True)       # pernah dikoreksi orang
    extension_until = fields.Date(compute='_compute_extension_open', store=True, compute_sudo=True)
    extension_open = fields.Boolean('Perpanjangan Ditawarkan', compute='_compute_extension_open', store=True, compute_sudo=True)
    extension_skip = fields.Boolean('Tidak Diperpanjang', readonly=True, copy=False, tracking=True)
    sold_price = fields.Float('Harga Satuan', readonly=True, digits='Product Price', groups='sales_team.group_sale_salesman')
    replaces_id = fields.Many2one('clickerp.customer.unit', 'Menggantikan', readonly=True, ondelete='set null', index='btree_not_null')
    replaced_by_ids = fields.One2many('clickerp.customer.unit', 'replaces_id', 'Digantikan Oleh')

    # ------------------------------------------------------------------ hitung
    @api.depends('warranty_start', 'warranty_months', 'extension_ids.state', 'extension_ids.given_on', 'extension_ids.months')
    def _compute_warranty_end(self):
        """Perpanjangan menyambung garansi lama. Bila dibeli setelah garansinya habis, mulai dari hari dibelinya."""
        for rec in self:
            end = rec.warranty_start + relativedelta(months=rec.warranty_months) if rec.warranty_start and rec.warranty_months else False
            for extra in rec.extension_ids.filtered(lambda e: e.state == 'active').sorted('given_on'):
                end = max(end or extra.given_on, extra.given_on) + relativedelta(months=extra.months)
            rec.warranty_end = end

    @api.depends('extension_ids.state', 'extension_ids.valid_until')
    def _compute_extension_open(self):
        for rec in self:
            quoted = rec.extension_ids.filtered(lambda e: e.state == 'quoted')
            rec.extension_open = bool(quoted)
            rec.extension_until = max(quoted.mapped('valid_until')) if quoted and all(quoted.mapped('valid_until')) else False

    def _extension_waiting(self):
        """Penawaran perpanjangannya masih berlaku."""
        self.ensure_one()
        return self.extension_open and not (self.extension_until and self.extension_until < (self.company_id or self.env.company)._clickerp_local_day())

    @api.depends('warranty_end')
    def _compute_warranty_state(self):
        for rec in self:
            today, ahead = (rec.company_id or self.env.company)._clickerp_local_day(), self.env['clickerp.warranty.policy']._for(rec.company_id or self.env.company).ahead_days
            end = rec.warranty_end
            rec.warranty_state = 'none' if not end else 'expired' if end < today else 'soon' if end <= today + timedelta(days=ahead) else 'valid'

    def _search_warranty_state(self, operator, value):
        if operator not in ('in', 'not in'):
            return NotImplemented
        today = self.env.company._clickerp_local_day()
        until = today + timedelta(days=self.env['clickerp.warranty.policy']._for(self.env.company).ahead_days)
        parts = {'none': [('warranty_end', '=', False)], 'expired': [('warranty_end', '<', today)], 'soon': [('warranty_end', '>=', today), ('warranty_end', '<=', until)], 'valid': [('warranty_end', '>', until)]}
        found = Domain.OR(Domain(parts[key]) for key in value if key in parts)
        return found if operator == 'in' else ~found

    # ------------------------------------------------------------------ hak
    def write(self, vals):
        if TYPED & set(vals) and not self.env.su and not (self.env.user.has_group(MANAGER) or self.env.user.has_group('sales_team.group_sale_manager')):
            if any(rec[name] != self._fields[name].convert_to_record(self._fields[name].convert_to_cache(vals[name], rec), rec) for rec in self for name in TYPED & set(vals)):
                raise AccessError(self.env._('Tanggal dan masa garansi hanya dapat diubah Manajer Layanan atau Manajer Penjualan.'))
        if TYPED & set(vals) and not self.env.su:
            vals = {**vals, 'warranty_typed': True, 'warranty_source': self.env._('diisi %s', self.env.user.name)}
        return super().write(vals)

    # ------------------------------------------------------------------ diisi dari pengiriman
    @api.model
    def _sync_scope(self, company):
        policy = self.env['clickerp.warranty.policy']._for(company)
        scope = super()._sync_scope(company)
        if policy.track == 'off':
            return scope
        warranted = (Domain('move_id.sale_line_id.quote_warranty', '!=', False) | Domain('move_id.warranty_from_line_id', '!=', False) | Domain('product_id.product_tmpl_id.quote_warranty_months', '>', 0)) & \
            Domain('date', '>=', fields.Datetime.now() - relativedelta(months=policy.history_months))
        if policy.track == 'serial':
            warranted &= Domain('lot_id', '!=', False)
        return scope | warranted

    @api.model
    def _sync_deliveries(self, company):
        count = super()._sync_deliveries(company)
        self.sudo().with_company(company)._fill_warranty(company)
        return count

    @api.model
    def _fill_warranty(self, company):
        """Alat yang sudah terdaftar sebelum garansinya dicatat ikut dilengkapi. Yang pernah diisi orang tidak disentuh."""
        self.search([('company_id', '=', company.id), ('move_line_id', '!=', False), ('warranty_source', '=', False)])._refill()
        if company.clickerp_warranty_from == 'handover':        # berita acaranya bisa baru terisi beberapa hari setelah barangnya dikirim
            self.search([('company_id', '=', company.id), ('move_line_id', '!=', False), ('warranty_typed', '=', False), ('delivered_on', '>=', company._clickerp_local_day() - timedelta(days=180))])._refill()
        # Tiket yang dibuat sebelum kartunya ada
        lines = self.search([('company_id', '=', company.id), ('move_line_id', '!=', False), ('create_date', '>=', fields.Datetime.now() - timedelta(days=2))]).move_line_id
        tickets = self.env['clickerp.helpdesk.ticket'].sudo().search([('unit_id', '=', False), ('delivery_line_id', 'in', lines.ids)])
        self.env.add_to_compute(tickets._fields['unit_id'], tickets)

    def _refill(self):
        for unit in self:
            vals = self._warranty_vals(unit.move_line_id)
            if any(unit[name] != value for name, value in vals.items()):
                unit._store(vals)

    @api.model
    def _warranty_vals(self, line):
        line = line.with_context(warranty_origin={line.id: line._warranty_origin().id})     # asalnya dicari sekali
        start, basis = line._warranty_start()
        months, source = line._delivery_warranty()
        sold = line._warranty_origin().move_id.sale_line_id
        return {'warranty_start': start, 'warranty_months': months, 'sold_price': sold._quote_net_price() if sold else 0.0,
                'warranty_source': self.env._('%(basis)s, %(months)s bulan dari %(origin)s', basis=basis, months=months, origin=source) if months else self.env._('%s, masa garansinya tidak tercatat', basis)}

    def _vals_from_delivery(self, line, customer, serial, qty):
        return {**super()._vals_from_delivery(line, customer, serial, qty), **self._warranty_vals(line)}

    @api.model_create_multi
    def create(self, vals_list):
        units = super().create(vals_list)
        for unit in units.sudo().filtered('move_line_id'):
            unit._continue_from_before()
        return units

    def _twin(self, serial, qty):
        """Baris yang dipecah tetap membawa perpanjangan yang sudah dibayar."""
        new = super()._twin(serial, qty)
        new.sudo()._copy_extensions(self.sudo())
        return new

    def _copy_extensions(self, source):
        self.env['clickerp.warranty.extension'].sudo().create([
            {'unit_id': self.id, 'months': e.months, 'order_line_id': e.order_line_id.id, 'granted_by': e.granted_by.id, 'reason': e.reason, 'given_on': e.given_on, 'state': e.state} for e in source.extension_ids if e.state != 'cancel'])
        if source.extension_skip:
            self._store({'extension_skip': True})

    def _continue_from_before(self):
        """Unit pengganti, dan alat yang kembali setelah diservis, melanjutkan kartu lamanya."""
        line, Unit = self.move_line_id, self.with_context(active_test=False)
        replaced = line.move_id.warranty_from_line_id
        if replaced:
            self._take_over(replaced)
            return
        if self.lot_id:
            old = Unit.search([('lot_id', '=', self.lot_id.id), ('partner_id', '=', self.partner_id.id), ('id', '!=', self.id), ('move_line_id', '!=', line.id)], order='delivered_on desc, id desc', limit=1)
        else:
            move, back = line.move_id.origin_returned_move_id, Unit
            while move and not back:
                back = Unit.search([('move_line_id', 'in', move.move_line_ids.ids), ('id', '!=', self.id)], order='active, id', limit=1)
                move = move.origin_returned_move_id
            old = back
        if old:
            self._copy_extensions(old)

    def _take_over(self, line):
        """Unit pengganti menerima perpanjangan unit lamanya. Jumlah unit lama sudah berkurang lewat `_still_there`."""
        olds = self.with_context(active_test=False).search([('move_line_id', '=', line.id), ('id', '!=', self.id)], order='active, write_date desc, id')
        if not olds:
            return
        number = (line.lot_id.name or self.move_line_id.move_id.warranty_serial or '').strip().lower()
        old = olds.filtered(lambda u: number and (u.serial or '').strip().lower() == number)[:1] or olds[:1]
        if old.active and number and old.serial:        # nomornya diketahui, jadi kartu itulah yang berhenti, bukan yang dipilih acak
            old._store({'active': False})
        if self.env['clickerp.warranty.policy']._for(self.company_id).replace_rule == 'rest':
            self._copy_extensions(old)
        self._store({'replaces_id': old.id})
        if not old.active:
            old._store({'hold_reason': self.env._('Diganti unit %s', self.serial or self.picking_name or '')})

    def _still_there(self, lines):
        """Unit yang sudah diganti tidak lagi dihitung di pelanggan, juga bila yang rusak tidak pernah dikembalikan."""
        kept, gone = super()._still_there(lines), {}
        for row in self.env['stock.move.line'].search([('move_id.warranty_from_line_id', 'in', lines.ids), ('state', '=', 'done'), ('location_dest_id.usage', '=', 'customer')]):
            source = row.move_id.warranty_from_line_id
            gone[source] = gone.get(source, 0) + row.quantity_product_uom
        for line, qty in gone.items():
            kept[line] = max(min(kept[line], line.quantity_product_uom - qty), 0)
        return kept

    # ------------------------------------------------------------------ perpanjangan
    @api.model
    def _ending_domain(self):
        """Garansinya segera habis, belum ditawari, dan memang diingatkan."""
        company = self.env.company
        policy, today = self.env['clickerp.warranty.policy']._for(company), company._clickerp_local_day()
        domain = [('company_id', '=', company.id), ('active', '=', True), ('extension_skip', '=', False), ('warranty_end', '>=', today), ('warranty_end', '<=', today + timedelta(days=policy.ahead_days)),
                  '|', ('extension_open', '=', False), ('extension_until', '<', today)]
        return [*domain, ('id', 'in', self.sudo().search([*domain, ('sold_price', '>=', policy.remind_min)]).ids)] if policy.remind_min else domain

    def action_offer_extension(self):
        """Dari satu alat, alat lain pelanggan itu yang garansinya juga segera habis ikut ditawarkan. Dari daftar, hanya yang dipilih."""
        units = self
        if len(self) == 1:
            units |= self.search([*self._ending_domain(), ('partner_id', '=', self.partner_id.id)])
        held = self - self._filtered_access('write')
        if held:
            raise UserError(self.env._('%(p)s dipegang %(u)s. Serahkan ke sales itu.', p=held[0].partner_id.sudo().name, u=held[0].user_id.sudo().name))
        units = units._filtered_access('write').filtered(lambda u: u.active and not u._extension_waiting())
        if not units:
            raise UserError(self.env._('Perpanjangannya sudah ditawarkan. Lihat di tab Garansi.'))
        orders = self.env['sale.order']
        for (company, partner), group in units.grouped(lambda u: (u.company_id, u.partner_id)).items():
            orders |= group._make_extension_offer(company, partner)
        return self._open_records(orders, self.env._('Penawaran Perpanjangan Garansi'))

    def _make_extension_offer(self, company, partner):
        policy = self.env['clickerp.warranty.policy']._for(company)
        service = policy.extension_product_id.with_env(self.env)
        if not service:
            raise UserError(self.env._('Jasa perpanjangannya belum dipilih. Minta Manajer Layanan mengisi Jasa Perpanjangan Bawaan di Helpdesk ▸ Konfigurasi ▸ Aturan Garansi.'))
        months = service.product_tmpl_id.warranty_extension_months or policy.extension_months
        contact = self.contact_id.filtered(lambda c: c.active and c.commercial_partner_id == partner)[:1] or partner
        groups = list(self.grouped('product_id').items())
        order = self.env['sale.order'].with_company(company).create({
            'partner_id': contact.id, 'company_id': company.id, 'origin': self.env._('Perpanjangan garansi'),
            'order_line': [Command.create({'product_id': service.id, 'product_uom_qty': sum(units.mapped('qty')), 'sequence': 10 + index}) for index, (_product, units) in enumerate(groups)]})
        for line, (product, units) in zip(order.order_line, groups):
            serials, ends = units.filtered('serial').mapped('serial'), [u.warranty_end for u in units if u.warranty_end]
            text = [line.name or service.display_name, self.env._('%(tool)s, diperpanjang %(m)s bulan', tool=product.display_name, m=months)]
            if serials:
                text.append(self.env._('Nomor seri: %s', ', '.join(serials)))
            if ends:
                text.append(self.env._('Garansi sekarang sampai %s', format_date(self.env, min(ends))))
            line.name = '\n'.join(text)
            self.env['clickerp.warranty.extension'].sudo().create([{'unit_id': unit.id, 'months': months, 'order_line_id': line.id} for unit in units])
            units.sudo().write({'extension_skip': False})
        return order

    def action_skip_extension(self):
        """Pelanggannya tidak berminat: tidak diingatkan lagi untuk alat ini."""
        self.check_access('write')
        self.write({'extension_skip': True})

    def action_grant_extension(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Perpanjang Tanpa Biaya'), 'res_model': 'clickerp.warranty.grant', 'views': [(False, 'form')], 'target': 'new', 'context': {'default_unit_id': self.id}}
