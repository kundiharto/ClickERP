import math
from urllib.parse import quote_plus

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class WorksheetTemplate(models.Model):
    _name = 'clickerp.fsm.worksheet.template'
    _description = 'Templat Lembar Kerja'

    name = fields.Char('Nama', required=True)
    active = fields.Boolean(default=True)
    line_ids = fields.One2many('clickerp.fsm.worksheet.template.line', 'template_id', 'Isian', copy=True)


class WorksheetTemplateLine(models.Model):
    _name = 'clickerp.fsm.worksheet.template.line'
    _description = 'Isian Templat Lembar Kerja'
    _order = 'sequence, id'

    template_id = fields.Many2one('clickerp.fsm.worksheet.template', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    name = fields.Char('Label', required=True)
    kind = fields.Selection([('char', 'Teks'), ('text', 'Teks Panjang'), ('number', 'Angka'), ('checkbox', 'Ya/Tidak'), ('select', 'Pilihan')],
                            'Jenis', default='char', required=True)
    options = fields.Char('Pilihan (pisahkan koma)')
    required = fields.Boolean('Wajib')


class Worksheet(models.Model):
    _name = 'clickerp.fsm.worksheet'
    _description = 'Lembar Kerja'

    task_id = fields.Many2one('project.task', required=True, ondelete='cascade', index=True)
    template_id = fields.Many2one('clickerp.fsm.worksheet.template', 'Templat')
    line_ids = fields.One2many('clickerp.fsm.worksheet.line', 'worksheet_id', 'Isian')

    def _fill_from_template(self):
        for rec in self:
            rec.line_ids.unlink()
            rec.write({'line_ids': [(0, 0, {'name': l.name, 'kind': l.kind, 'options': l.options, 'required': l.required,
                                            'sequence': l.sequence}) for l in rec.template_id.line_ids]})


class WorksheetLine(models.Model):
    _name = 'clickerp.fsm.worksheet.line'
    _description = 'Isian Lembar Kerja'
    _order = 'sequence, id'

    worksheet_id = fields.Many2one('clickerp.fsm.worksheet', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    name = fields.Char('Label', required=True)
    kind = fields.Selection([('char', 'Teks'), ('text', 'Teks Panjang'), ('number', 'Angka'), ('checkbox', 'Ya/Tidak'), ('select', 'Pilihan')], default='char')
    options = fields.Char()
    required = fields.Boolean()
    value = fields.Text('Isian')

    @api.constrains('value', 'kind', 'options')
    def _check_value(self):
        for rec in self.filtered('value'):
            if rec.kind == 'number':
                try:
                    float(rec.value.replace(',', '.'))
                except ValueError:
                    raise ValidationError(self.env._('Isian "%s" harus berupa angka.', rec.name))
            if rec.kind == 'select' and rec.value not in [o.strip() for o in (rec.options or '').split(',')]:
                raise ValidationError(self.env._('Pilihan tidak valid untuk "%s".', rec.name))


class FsmTime(models.Model):
    _name = 'clickerp.fsm.time'
    _description = 'Catatan Waktu Lapangan'
    _order = 'start desc'

    task_id = fields.Many2one('project.task', required=True, ondelete='cascade', index=True)
    user_id = fields.Many2one('res.users', 'Pekerja', required=True, default=lambda s: s.env.user)
    start = fields.Datetime('Mulai', required=True)
    stop = fields.Datetime('Selesai')
    hours = fields.Float('Jam', compute='_compute_hours', store=True)

    @api.depends('start', 'stop')
    def _compute_hours(self):
        for rec in self:
            rec.hours = (rec.stop - rec.start).total_seconds() / 3600 if rec.start and rec.stop else 0.0


class FsmMaterial(models.Model):
    _name = 'clickerp.fsm.material'
    _description = 'Material Tugas Lapangan'

    task_id = fields.Many2one('project.task', required=True, ondelete='cascade', index=True)
    product_id = fields.Many2one('product.product', 'Produk', required=True, domain=[('sale_ok', '=', True)])
    quantity = fields.Float('Kuantitas', default=1.0, required=True)
    price_unit = fields.Float('Harga Satuan', compute='_compute_price', store=True, readonly=False)
    subtotal = fields.Float('Subtotal', compute='_compute_subtotal', store=True)

    @api.depends('product_id')
    def _compute_price(self):
        for rec in self:
            rec.price_unit = rec.product_id.lst_price

    @api.depends('quantity', 'price_unit')
    def _compute_subtotal(self):
        for rec in self:
            rec.subtotal = rec.quantity * rec.price_unit

    @api.constrains('quantity')
    def _check_quantity(self):
        for rec in self:
            if rec.quantity <= 0:
                raise ValidationError(self.env._('Kuantitas material harus positif.'))


class Project(models.Model):
    _inherit = 'project.project'

    is_fsm = fields.Boolean('Layanan Lapangan')
    fsm_require_signature = fields.Boolean('Wajib Tanda Tangan Pelanggan')
    fsm_worksheet_template_id = fields.Many2one('clickerp.fsm.worksheet.template', 'Templat Lembar Kerja Bawaan')
    fsm_labor_product_id = fields.Many2one('product.product', 'Produk Jasa untuk Jam Kerja', domain=[('type', '=', 'service')])
    fsm_confirm_order = fields.Boolean('Konfirmasi Pesanan Otomatis', help='Pesanan penjualan dari tugas langsung dikonfirmasi.')
    fsm_track_stock = fields.Boolean('Catat Pemakaian Material di Stok', help='Saat tugas selesai, buat pengiriman stok untuk material ke pelanggan.')


class Task(models.Model):
    _inherit = 'project.task'

    is_fsm = fields.Boolean(related='project_id.is_fsm', store=True)
    fsm_start = fields.Datetime('Jadwal Mulai', tracking=True)
    fsm_end = fields.Datetime('Jadwal Selesai', tracking=True)
    fsm_address = fields.Char('Alamat', compute='_compute_fsm_address')
    fsm_navigation_url = fields.Char(compute='_compute_fsm_address')
    fsm_time_ids = fields.One2many('clickerp.fsm.time', 'task_id', 'Waktu')
    fsm_hours = fields.Float('Jam Terpakai', compute='_compute_fsm_hours', store=True)
    fsm_timer_running = fields.Boolean(compute='_compute_fsm_timer_running')
    fsm_material_ids = fields.One2many('clickerp.fsm.material', 'task_id', 'Material')
    fsm_material_total = fields.Float(compute='_compute_material_total')
    fsm_worksheet_id = fields.Many2one('clickerp.fsm.worksheet', 'Lembar Kerja', copy=False)
    fsm_worksheet_line_ids = fields.One2many(related='fsm_worksheet_id.line_ids', readonly=False)
    fsm_signature = fields.Binary('Tanda Tangan Pelanggan', attachment=True, copy=False)
    fsm_signed_by = fields.Char('Ditandatangani Oleh', copy=False)
    fsm_signed_on = fields.Datetime(copy=False)
    fsm_done_date = fields.Datetime('Diselesaikan Pada', copy=False)
    fsm_sale_order_id = fields.Many2one('sale.order', 'Pesanan Penjualan', copy=False)
    fsm_picking_id = fields.Many2one('stock.picking', 'Pengiriman Material', copy=False)
    fsm_slot_ids = fields.One2many('clickerp.planning.slot', 'task_id', 'Shift Planning')
    fsm_ticket_ids = fields.One2many('clickerp.helpdesk.ticket', 'fsm_task_id', 'Tiket')

    # ------------------------------------------------------------------ compute
    @api.depends('partner_id.street', 'partner_id.city', 'partner_id.zip', 'partner_id.partner_latitude', 'partner_id.partner_longitude')
    def _compute_fsm_address(self):
        for rec in self:
            p = rec.partner_id
            parts = [x for x in (p.street, p.street2, p.city, p.zip, p.country_id.name) if x]
            rec.fsm_address = ', '.join(parts)
            if p.partner_latitude and p.partner_longitude:
                dest = '%s,%s' % (p.partner_latitude, p.partner_longitude)
            else:
                dest = rec.fsm_address
            rec.fsm_navigation_url = 'https://www.google.com/maps/dir/?api=1&destination=%s' % quote_plus(dest) if dest else False

    @api.depends('fsm_time_ids.hours')
    def _compute_fsm_hours(self):
        for rec in self:
            rec.fsm_hours = sum(rec.fsm_time_ids.mapped('hours'))

    @api.depends('fsm_time_ids.stop')
    def _compute_fsm_timer_running(self):
        for rec in self:
            rec.fsm_timer_running = bool(rec.fsm_time_ids.filtered(lambda t: not t.stop))

    @api.depends('fsm_material_ids.subtotal')
    def _compute_material_total(self):
        for rec in self:
            rec.fsm_material_total = sum(rec.fsm_material_ids.mapped('subtotal'))

    @api.constrains('fsm_start', 'fsm_end')
    def _check_schedule(self):
        for rec in self:
            if rec.fsm_start and rec.fsm_end and rec.fsm_end <= rec.fsm_start:
                raise ValidationError(self.env._('Jadwal selesai harus setelah jadwal mulai.'))

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        tasks = super().create(vals_list)
        for task in tasks.filtered(lambda t: t.is_fsm and t.project_id.fsm_worksheet_template_id):
            task.action_fill_worksheet()
        return tasks

    def write(self, vals):
        locked = self.filtered(lambda t: t.is_fsm and t.fsm_done_date and t.state == '1_done')
        if locked and ({'fsm_material_ids', 'fsm_signature', 'fsm_signed_by'} & set(vals)):
            raise UserError(self.env._('Tugas yang sudah divalidasi tidak dapat diubah materialnya atau tanda tangannya.'))
        return super().write(vals)

    # ------------------------------------------------------------------ lembar kerja
    def action_fill_worksheet(self):
        for rec in self:
            tpl = rec.project_id.fsm_worksheet_template_id or rec.fsm_worksheet_id.template_id
            if not tpl:
                raise UserError(self.env._('Proyek belum punya templat lembar kerja.'))
            sheet = rec.fsm_worksheet_id or self.env['clickerp.fsm.worksheet'].create({'task_id': rec.id, 'template_id': tpl.id})
            sheet.template_id = tpl
            sheet._fill_from_template()
            rec.fsm_worksheet_id = sheet
        return True

    # ------------------------------------------------------------------ timer
    def _my_running_timer(self):
        self.ensure_one()
        return self.fsm_time_ids.filtered(lambda t: not t.stop and t.user_id == self.env.user)

    def action_fsm_timer_start(self):
        for rec in self:
            if rec.state in ('1_done', '1_canceled'):
                raise UserError(self.env._('Tugas sudah ditutup.'))
            if rec._my_running_timer():
                raise UserError(self.env._('Timer Anda untuk tugas ini sudah berjalan.'))
            self.env['clickerp.fsm.time'].create({'task_id': rec.id, 'user_id': self.env.uid, 'start': fields.Datetime.now()})
        return True

    def action_fsm_timer_stop(self):
        for rec in self:
            running = rec._my_running_timer()
            if not running:
                raise UserError(self.env._('Tidak ada timer berjalan untuk Anda.'))
            running.stop = fields.Datetime.now()
            rec._fsm_book_analytic(running)
        return True

    # ------------------------------------------------------------------ navigasi, tanda tangan, validasi
    def action_fsm_navigate(self):
        self.ensure_one()
        if not self.fsm_navigation_url:
            raise UserError(self.env._('Pelanggan belum punya alamat.'))
        return {'type': 'ir.actions.act_url', 'url': self.fsm_navigation_url, 'target': 'new'}

    def action_fsm_sign(self, signature, name):
        self.ensure_one()
        if not signature or not (name or '').strip():
            raise UserError(self.env._('Tanda tangan dan nama penandatangan wajib diisi.'))
        self.write({'fsm_signature': signature, 'fsm_signed_by': name.strip()[:120], 'fsm_signed_on': fields.Datetime.now()})
        self.message_post(body=self.env._('Pelanggan (%s) menandatangani laporan kerja.', name.strip()[:120]))
        return True

    def action_fsm_validate(self):
        """Selesaikan tugas lapangan: menghentikan timer, memeriksa kelengkapan, menutup tugas."""
        for rec in self:
            if not rec.is_fsm:
                raise UserError(self.env._('Bukan tugas layanan lapangan.'))
            if rec.state == '1_done':
                raise UserError(self.env._('Tugas sudah selesai.'))
            if rec.project_id.fsm_require_signature and not rec.fsm_signature:
                raise UserError(self.env._('Tanda tangan pelanggan wajib sebelum menyelesaikan tugas.'))
            missing = rec.fsm_worksheet_id.line_ids.filtered(lambda l: l.required and not (l.value or '').strip())
            if missing:
                raise UserError(self.env._('Lengkapi lembar kerja: %s.', ', '.join(missing.mapped('name'))))
            for timer in rec.fsm_time_ids.filtered(lambda t: not t.stop):
                timer.stop = fields.Datetime.now()
                rec._fsm_book_analytic(timer)
            if rec.project_id.fsm_track_stock and rec.fsm_material_ids and not rec.fsm_picking_id:
                rec._fsm_create_picking()
            rec.write({'state': '1_done', 'fsm_done_date': fields.Datetime.now()})
            for ticket in rec.fsm_ticket_ids:
                ticket.message_post(body=self.env._('Tugas lapangan "%s" selesai.', rec.name))
        return True

    # ------------------------------------------------------------------ biaya (analitik) dan stok
    def _fsm_book_analytic(self, timer):
        """Catat jam kerja sebagai baris analitik pada akun analitik proyek (bila ada) agar masuk laporan biaya proyek."""
        self.ensure_one()
        account = self.project_id.account_id
        if not account or not timer.hours:
            return False
        employee = self.env['hr.employee'].sudo().search([('user_id', '=', timer.user_id.id)], limit=1)
        cost = getattr(employee, 'hourly_cost', 0.0) or 0.0
        return self.env['account.analytic.line'].sudo().create({
            'name': '%s — %s' % (self.name, timer.user_id.name), 'account_id': account.id, 'date': fields.Date.context_today(self),
            'unit_amount': timer.hours, 'amount': -cost * timer.hours, 'user_id': timer.user_id.id,
            'partner_id': self.partner_id.id, 'company_id': self.company_id.id})

    def _fsm_create_picking(self):
        self.ensure_one()
        order = self.fsm_sale_order_id
        if order.state == 'sale' and 'picking_ids' in order._fields:
            delivery = order.picking_ids.filtered(lambda p: p.state != 'cancel' and p.picking_type_code == 'outgoing')[:1]
            if delivery:   # pesanan penjualan sudah membuat pengiriman untuk material ini: jangan keluarkan stok dua kali
                self.fsm_picking_id = delivery
                self.message_post(body=self.env._('Material dikirim lewat %s dari pesanan penjualan.', delivery.name))
                return delivery
        company = self.company_id or self.env.company
        picking_type = self.env['stock.picking.type'].search([('code', '=', 'outgoing'), ('company_id', '=', company.id)], limit=1)
        if not picking_type:
            raise UserError(self.env._('Tidak ada tipe operasi pengiriman untuk mencatat pemakaian material.'))
        goods = self.fsm_material_ids.filtered(lambda m: m.product_id.is_storable or m.product_id.type == 'consu')
        if not goods:
            return False
        dest = self.partner_id.property_stock_customer or self.env.ref('stock.stock_location_customers')
        picking = self.env['stock.picking'].create({
            'picking_type_id': picking_type.id, 'partner_id': self.partner_id.id or False, 'origin': self.name,
            'location_id': picking_type.default_location_src_id.id, 'location_dest_id': dest.id,
            'move_ids': [(0, 0, {'product_id': m.product_id.id, 'product_uom_qty': m.quantity,
                                 'location_id': picking_type.default_location_src_id.id, 'location_dest_id': dest.id}) for m in goods]})
        self.fsm_picking_id = picking
        self._fsm_link_moves_to_order()
        picking.action_confirm()
        self.message_post(body=self.env._('Pengiriman material %s dibuat.', picking.name))
        return picking

    def _fsm_link_moves_to_order(self):
        """Tautkan pengiriman material ke baris pesanan penjualan, supaya konfirmasi pesanan tidak membuat pengiriman kedua dan
        jumlah terkirim pada pesanan ikut benar. Tidak berlaku bila `sale_stock` tidak terpasang."""
        self.ensure_one()
        if 'sale_line_id' not in self.env['stock.move']._fields:
            return
        free = self.fsm_sale_order_id.order_line.filtered(lambda l: not l.move_ids)
        for move in self.fsm_picking_id.move_ids.filtered(lambda m: not m.sale_line_id and m.state != 'cancel'):
            line = free.filtered(lambda l: l.product_id == move.product_id and l.product_uom_qty == move.product_uom_qty)[:1]
            if not line:
                continue
            # Odoo hanya menghitung pengiriman yang punya aturan stok saat menentukan sisa yang harus dikirim
            rule = move.rule_id or line.warehouse_id.delivery_route_id.rule_ids.filtered(lambda r: r.picking_type_id.code == 'outgoing')[:1]
            move.write({'sale_line_id': line.id, 'rule_id': rule.id})
            free -= line

    # ------------------------------------------------------------------ faktur
    def action_fsm_create_invoice(self):
        """Buat pesanan penjualan dari material dan jam kerja; kembalikan tindakan membukanya."""
        self.ensure_one()
        if self.fsm_sale_order_id:
            raise UserError(self.env._('Pesanan penjualan sudah dibuat: %s.', self.fsm_sale_order_id.name))
        if not self.partner_id:
            raise UserError(self.env._('Isi pelanggan pada tugas.'))
        lines = [(0, 0, {'product_id': m.product_id.id, 'product_uom_qty': m.quantity, 'price_unit': m.price_unit,
                         'name': m.product_id.display_name}) for m in self.fsm_material_ids]
        labor = self.project_id.fsm_labor_product_id
        if labor and self.fsm_hours:
            lines.append((0, 0, {'product_id': labor.id, 'product_uom_qty': math.ceil(self.fsm_hours * 4) / 4.0,
                                 'name': self.env._('Jam kerja: %s', self.name)}))
        if not lines:
            raise UserError(self.env._('Tidak ada material atau jam kerja yang dapat ditagihkan.'))
        order = self.env['sale.order'].create({'partner_id': self.partner_id.id, 'origin': self.name, 'order_line': lines})
        self.fsm_sale_order_id = order
        self._fsm_link_moves_to_order()
        if self.project_id.fsm_confirm_order:
            order.action_confirm()
        self.message_post(body=self.env._('Pesanan penjualan %s dibuat dari tugas ini.', order.name))
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': order.id, 'view_mode': 'form'}

    # ------------------------------------------------------------------ planning
    def action_schedule_planning(self):
        """Buat shift Planning untuk tiap pekerja pada jadwal tugas."""
        Slot = self.env['clickerp.planning.slot']
        for rec in self:
            if not (rec.fsm_start and rec.fsm_end):
                raise UserError(self.env._('Isi jadwal mulai dan selesai terlebih dahulu.'))
            employees = self.env['hr.employee'].sudo().search([('user_id', 'in', rec.user_ids.ids)]) if rec.user_ids else self.env['hr.employee']
            targets = employees.mapped('resource_id') or [self.env['resource.resource']]
            for res in targets:
                existing = rec.fsm_slot_ids.filtered(lambda s: s.resource_id == res)
                if existing:
                    continue
                Slot.create({'task_id': rec.id, 'resource_id': res.id or False, 'name': rec.name,
                             'start_datetime': rec.fsm_start, 'end_datetime': rec.fsm_end})
        return True


class PlanningSlot(models.Model):
    _inherit = 'clickerp.planning.slot'

    task_id = fields.Many2one('project.task', 'Tugas Lapangan', ondelete='set null', index=True)


class HelpdeskTicket(models.Model):
    _inherit = 'clickerp.helpdesk.ticket'

    fsm_task_id = fields.Many2one('project.task', 'Tugas Lapangan', copy=False, ondelete='set null')

    def action_create_fsm_task(self):
        self.ensure_one()
        if self.fsm_task_id:
            raise UserError(self.env._('Tiket ini sudah punya tugas lapangan.'))
        previous = self.search([('team_id', '=', self.team_id.id), ('fsm_task_id.project_id.is_fsm', '=', True)], order='id desc', limit=1)
        project = previous.fsm_task_id.project_id or self.env['project.project'].search([('is_fsm', '=', True)], limit=1)
        if not project:
            raise UserError(self.env._('Belum ada proyek Layanan Lapangan.'))
        task = self.env['project.task'].create({
            'name': '%s: %s' % (self.code, self.name), 'project_id': project.id, 'partner_id': self.partner_id.id,
            'priority': '1' if self.priority in ('2', '3') else '0',
            'description': self.description, 'user_ids': [(6, 0, self.user_id.ids)] if self.user_id else False})
        self.fsm_task_id = task
        for attachment in self.env['ir.attachment'].search([('res_model', '=', self._name), ('res_id', '=', self.id), ('res_field', '=', False)]):
            attachment.copy({'res_model': task._name, 'res_id': task.id})
        self.message_post(body=self.env._('Tugas lapangan dibuat: %s', task.name))
        return {'type': 'ir.actions.act_window', 'res_model': 'project.task', 'res_id': task.id, 'view_mode': 'form'}
