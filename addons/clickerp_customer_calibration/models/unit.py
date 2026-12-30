"""Alat Pelanggan: barang yang pernah dikirim dan perlu dikalibrasi berkala, dengan jatuh tempo dan penawarannya."""
import re
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Command
from odoo.tools.sql import escape_like_value

from odoo.addons.clickerp_guide.navigation import guide_error

STEPS = [('late', 'Lewat Jatuh Tempo'), ('soon', 'Perlu Ditawarkan'), ('quoted', 'Sedang Ditawarkan'), ('ordered', 'Sudah Dipesan'), ('paused', 'Ditunda'),
         ('ok', 'Belum Waktunya'), ('none', 'Tanpa Jadwal'), ('stopped', 'Tidak Diingatkan')]
SEPARATOR = re.compile(r'[,;\n\t]+')


class CustomerUnit(models.Model):
    _name = 'clickerp.customer.unit'
    _description = 'Alat Pelanggan'
    _inherit = ['mail.thread']
    _order = 'due_date, partner_id, id'

    active = fields.Boolean(default=True, tracking=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, index=True)
    partner_id = fields.Many2one('res.partner', 'Pelanggan', required=True, index=True, tracking=True, ondelete='restrict')
    contact_id = fields.Many2one('res.partner', 'Kontak Pesanan', readonly=True, ondelete='set null')
    product_id = fields.Many2one('product.product', 'Alat', required=True, index=True, tracking=True, ondelete='restrict', domain="[('type', '!=', 'service')]")
    serial = fields.Char('Nomor Seri', tracking=True, copy=False, index='btree_not_null',
                         help='Beberapa nomor sekaligus dipisahkan koma: barisnya dipecah sendiri, satu baris untuk satu alat.')
    lot_id = fields.Many2one('stock.lot', 'Lot', readonly=True, ondelete='set null')
    qty = fields.Float('Jumlah', default=1, digits='Product Unit', readonly=True)
    user_id = fields.Many2one('res.users', 'Sales', compute='_compute_user_id', store=True, index=True, help='Penanggung jawab pelanggan, atau sales di pesanannya.')

    delivered_on = fields.Date('Tanggal Kirim', readonly=True)
    order_id = fields.Many2one('sale.order', 'Pesanan Asal', readonly=True, ondelete='set null', groups='sales_team.group_sale_salesman')
    order_name = fields.Char('Pesanan', readonly=True)
    picking_id = fields.Many2one('stock.picking', 'Pengiriman', readonly=True, ondelete='set null', index='btree_not_null', groups='stock.group_stock_user')
    picking_name = fields.Char('Surat Jalan', readonly=True)
    move_line_id = fields.Many2one('stock.move.line', readonly=True, ondelete='set null', index='btree_not_null', groups='stock.group_stock_user')
    return_check = fields.Boolean('Periksa Retur', readonly=True, copy=False, help='Sebagian barang di surat jalan ini sudah diretur, tetapi nomor serinya tidak tercatat.')

    own_months = fields.Integer('Jarak Khusus (bulan)', tracking=True, help='0 berarti mengikuti produknya.')
    interval_months = fields.Integer('Kalibrasi Setiap (bulan)', compute='_compute_due', store=True, compute_sudo=True)
    last_calibrated = fields.Date('Kalibrasi Terakhir', tracking=True, help='Terisi saat hasil atau sertifikatnya dicatat. Selama kosong, jatuh temponya dihitung dari tanggal kirim.')
    due_date = fields.Date('Jatuh Tempo', compute='_compute_due', store=True, compute_sudo=True, index=True)

    service_line_id = fields.Many2one('sale.order.line', readonly=True, copy=False, ondelete='set null', index='btree_not_null', groups='sales_team.group_sale_salesman')
    service_state = fields.Selection(related='service_line_id.order_id.state', string='Status Penawaran', store=True, related_sudo=True)
    service_until = fields.Date(related='service_line_id.order_id.validity_date', string='Penawaran Berlaku Sampai', store=True, related_sudo=True)
    service_order_name = fields.Char('Penawaran Kalibrasi', related='service_line_id.order_id.name', related_sudo=True)
    pause_until = fields.Date('Ditunda Sampai', tracking=True, copy=False, readonly=True)
    hold_reason = fields.Char('Alasan', tracking=True, copy=False, readonly=True)

    step = fields.Selection(STEPS, 'Status', compute='_compute_step')
    needs_offer = fields.Boolean(compute='_compute_step', search='_search_needs_offer')
    sibling_ids = fields.Many2many('clickerp.customer.unit', string='Ikut Ditawarkan', compute='_compute_sibling_ids', help='Alat lain milik pelanggan ini yang waktunya berdekatan.')
    result_ids = fields.One2many('clickerp.calibration.result', 'unit_id', 'Riwayat Kalibrasi')

    # ------------------------------------------------------------------ hitung
    @api.depends('partner_id.user_id', 'order_id.user_id')
    def _compute_user_id(self):
        for rec in self:
            own, seller = rec.sudo().partner_id.user_id, rec.sudo().order_id.user_id
            rec.user_id = own if own.active else seller if seller.active else False

    @api.depends('own_months', 'product_id.product_tmpl_id.recal_effective', 'last_calibrated', 'delivered_on')
    def _compute_due(self):
        for rec in self:
            rec.interval_months = rec.own_months or rec.product_id.product_tmpl_id.recal_effective
            start = rec.last_calibrated or rec.delivered_on
            rec.due_date = start + relativedelta(months=rec.interval_months) if start and rec.interval_months else False

    @api.depends('product_id', 'serial')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.product_id.display_name or ""} · {rec.serial}' if rec.serial else rec.product_id.display_name

    @api.depends('active', 'due_date', 'pause_until', 'service_state', 'service_until')
    def _compute_step(self):
        for rec in self:
            company = rec.company_id or self.env.company
            today, ahead = company._clickerp_local_day(), self.env['clickerp.recal.policy']._for(company).ahead_days
            if not rec.active:
                step = 'stopped'
            elif rec.service_state == 'sale':
                step = 'ordered'
            elif rec.service_state in ('draft', 'sent') and not (rec.service_until and rec.service_until < today):
                step = 'quoted'
            elif rec.pause_until and rec.pause_until > today:
                step = 'paused'
            elif not rec.due_date:
                step = 'none'
            else:
                step = 'late' if rec.due_date < today else 'soon' if rec.due_date <= today + timedelta(days=ahead) else 'ok'
            rec.step, rec.needs_offer = step, step in ('late', 'soon')

    @api.model
    def _offer_domain(self):
        """Yang sudah waktunya dan belum ada penawaran yang masih berlaku. Sama dengan status Lewat Jatuh Tempo dan Perlu Ditawarkan."""
        company = self.env.company
        today = company._clickerp_local_day()
        until = today + timedelta(days=self.env['clickerp.recal.policy']._for(company).ahead_days)
        return [('company_id', '=', company.id), ('active', '=', True), ('due_date', '!=', False), ('due_date', '<=', until), '|', ('pause_until', '=', False), ('pause_until', '<=', today),
                '|', ('service_state', 'in', (False, 'cancel')), '&', ('service_state', 'in', ('draft', 'sent')), ('service_until', '<', today)]

    def _search_needs_offer(self, operator, value):
        if operator != 'in':
            return NotImplemented
        wanted = set(value)
        if wanted == {True, False}:
            return []
        found = self.sudo()._search(self._offer_domain())
        return [('id', 'in' if True in wanted else 'not in', found)]

    def _compute_sibling_ids(self):
        for rec in self:
            rec.sibling_ids = self.search([*self._offer_domain(), ('partner_id', '=', rec.partner_id.id), ('id', '!=', rec.id)]) if rec.needs_offer else False

    # ------------------------------------------------------------------ nomor seri
    @api.model
    def _split_text(self, text):
        return list(dict.fromkeys(part.strip() for part in SEPARATOR.split(text or '') if part.strip()))

    @api.constrains('serial', 'product_id', 'active', 'company_id')
    def _check_serial(self):
        for rec in self.filtered(lambda r: r.serial and r.active):
            twin = self.sudo().search([('id', '!=', rec.id), ('active', '=', True), ('company_id', '=', rec.company_id.id), ('product_id', '=', rec.product_id.id), ('serial', '=ilike', escape_like_value(rec.serial))], limit=1)
            if twin:
                raise ValidationError(self.env._('Nomor seri %(s)s sudah terdaftar atas nama %(p)s.', s=rec.serial, p=twin.partner_id.name))

    @api.model_create_multi
    def create(self, vals_list):
        texts, clean = [], []
        for vals in vals_list:
            whole = (vals.get('serial') or '').strip()
            serials = [whole] if whole and self.env.context.get('serial_whole') else self._split_text(whole)       # nomor dari stok tidak dipecah
            texts.append(serials)
            partner = self.env['res.partner'].browse(vals.get('partner_id')).sudo()
            clean.append({**vals, 'serial': serials[0] if serials else False, **({'partner_id': partner.commercial_partner_id.id, 'contact_id': vals.get('contact_id') or partner.id} if partner else {})})
        units = super().create(clean)
        for unit, serials in zip(units, texts):
            if len(serials) > 1:
                unit._apply_serials(serials)
        return units

    def write(self, vals):
        if not vals.get('serial'):
            return super().write(vals)
        rest = {key: value for key, value in vals.items() if key != 'serial'}
        if rest:
            super().write(rest)
        split = 0
        for rec in self:
            before = rec.qty
            rec._apply_serials(self._split_text(vals['serial']))
            split += before if rec.qty != before else 0
        if split:
            self.env.user._bus_send('simple_notification', {
                'type': 'info', 'title': self.env._('Barisnya dipecah'),
                'message': self.env._('%g alat kini satu baris per nomor seri. Muat ulang daftarnya untuk melihat semuanya.', split)})
        return True

    def _store(self, vals):
        return super().write(vals)

    def _apply_serials(self, serials):
        """Satu nomor untuk satu alat. Sisanya tetap satu baris tanpa nomor, supaya bisa dilengkapi kemudian."""
        self.ensure_one()
        count = max(self.qty, len(serials)) if not self.sudo().move_line_id else self.qty
        if len(serials) > count:
            raise UserError(self.env._('Ada %(n)s nomor seri untuk %(q)g alat. Periksa lagi daftarnya.', n=len(serials), q=count))
        self._store({'serial': serials[0] if serials else False, 'qty': 1 if count >= 1 else count})
        for serial in serials[1:]:
            self._twin(serial, 1)
        if count - max(len(serials), 1) > 0:
            self._twin(False, count - max(len(serials), 1))

    def _twin(self, serial, qty):
        """Baris lain dari kiriman yang sama. Penawaran dan penundaannya ikut, karena barangnya memang dibahas bersama."""
        source = self.sudo()
        data = source.copy_data()[0]
        data.update(serial=serial, qty=qty, service_line_id=source.service_line_id.id, pause_until=source.pause_until, hold_reason=source.hold_reason, return_check=source.return_check)
        return source.with_context(mail_create_nolog=True).create(data).with_env(self.env)

    def _singles(self):
        """Satu baris untuk satu alat, juga untuk yang belum punya nomor seri."""
        self.ensure_one()
        if self.serial or self.qty <= 1 or self.qty != int(self.qty):
            return self
        count = int(self.qty)
        self._store({'qty': 1})
        return self.browse([self.id, *(self._twin(False, 1).id for _i in range(count - 1))])

    # ------------------------------------------------------------------ penawaran
    def _open_records(self, records, name):
        action = {'type': 'ir.actions.act_window', 'name': name, 'res_model': records._name}
        if len(records) == 1:
            return {**action, 'res_id': records.id, 'view_mode': 'form', 'views': [(False, 'form')]}
        return {**action, 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': [('id', 'in', records.ids)]}

    @api.model
    def _open_for_sales(self):
        """Sales yang punya pelanggan langsung melihat miliknya; manajer dan admin melihat semuanya."""
        mine = not self.env.user.has_group('sales_team.group_sale_manager') and self.search_count([('user_id', '=', self.env.uid)], limit=1)
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_customer_calibration.action_unit'), 'context': {'search_default_needs_offer': 1, **({'search_default_mine': 1} if mine else {})}}

    def action_open_offer(self):
        self.ensure_one()
        return self._open_records(self.service_line_id.order_id, self.env._('Penawaran Kalibrasi'))

    def action_quote(self):
        """Dari satu alat, semua alat pelanggan itu yang sudah waktunya ikut. Dari daftar, hanya yang dipilih. Hasilnya draf yang diperiksa sales."""
        if len(self) == 1:
            if self.step == 'quoted':
                return self.action_open_offer()
            units = self | self.sibling_ids._filtered_access('write')
        else:
            units = self
        held = self - self._filtered_access('write')
        if held:        # menawarkannya akan menandai alat itu dan menghilangkannya dari daftar sales yang memegangnya
            raise UserError(self.env._('%(p)s dipegang %(u)s. Serahkan ke sales itu, atau minta Manajer Penjualan memindahkan pelanggannya.', p=held[0].partner_id.sudo().name, u=held[0].user_id.sudo().name))
        units = units.filtered(lambda u: u.active and u.step not in ('quoted', 'ordered'))
        if not units:
            raise UserError(self.env._('Alat ini sudah ditawarkan atau sudah dipesan. Buka penawarannya dari tombol di formulir alatnya.'))
        orders = self.env['sale.order']
        for (company, partner), group in units.grouped(lambda u: (u.company_id, u.partner_id)).items():
            orders |= group._make_offer(company, partner)
        return self._open_records(orders, self.env._('Penawaran Kalibrasi'))

    def _make_offer(self, company, partner):
        service = self.env['clickerp.recal.policy']._for(company).service_product_id.with_env(self.env)
        if not service:
            raise guide_error(self.env, self.env._('Jasa kalibrasinya belum dipilih. Isi Jasa Kalibrasi Bawaan di Penjualan ▸ Konfigurasi ▸ Kalibrasi Ulang.'),
                              'clickerp_customer_calibration.action_policy', self.env._('Buka Kalibrasi Ulang'))
        contact = self.contact_id.filtered(lambda c: c.active and c.commercial_partner_id == partner)[:1] or partner
        groups = list(self.grouped('product_id').items())
        order = self.env['sale.order'].with_company(company).create({
            'partner_id': contact.id, 'company_id': company.id, 'origin': self.env._('Kalibrasi ulang'),
            'order_line': [Command.create({'product_id': service.id, 'product_uom_qty': sum(units.mapped('qty')), 'sequence': 10 + index}) for index, (_product, units) in enumerate(groups)]})
        for line, (product, units) in zip(order.order_line, groups):
            serials, blank = units.filtered('serial').mapped('serial'), sum(units.filtered(lambda u: not u.serial).mapped('qty'))
            text = [line.name or service.display_name, product.display_name]
            if serials:
                text.append(self.env._('Nomor seri: %s', ', '.join(serials)))
            if serials and blank:
                text.append(self.env._('%g alat lain nomor serinya menyusul', blank))
            line.name = '\n'.join(text)
            units.sudo().write({'service_line_id': line.id, 'pause_until': False, 'hold_reason': False})
        return order

    # ------------------------------------------------------------------ hasil kalibrasi
    def action_results(self):
        """Lembar hasil untuk setiap alat. Yang drafnya masih ada dibuka lagi, bukan dibuat dua kali."""
        Result = results = self.env['clickerp.calibration.result']
        Result.check_access('create')
        self.check_access('read')
        for unit in self:
            opened = Result.search([('unit_id', '=', unit.id), ('state', 'in', ('draft', 'review'))], limit=1)
            results |= opened or Result.sudo().create([Result._vals_for(product=one.product_id, partner=one.partner_id, company=one.company_id, unit=one) for one in unit._singles()]).with_env(self.env)
        return self._open_records(results, self.env._('Hasil Kalibrasi'))

    def _calibrated(self, day, before=False):
        """Kalibrasi terbaru menggeser jatuh tempo dan menutup pesanannya. `before`: tanggal hasil lama yang diganti."""
        for rec in self.sudo():
            dates = [r.date for r in rec.result_ids if r.state == 'issued'] + [day]
            if rec.last_calibrated and rec.last_calibrated != before:
                dates.append(rec.last_calibrated)
            rec.write({'last_calibrated': max(dates), 'service_line_id': False, 'pause_until': False, 'hold_reason': False})
