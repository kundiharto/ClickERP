from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

TEST_TYPES = [
    ('passfail', 'Lulus/Gagal'),
    ('measure', 'Pengukuran'),
    ('picture', 'Foto'),
    ('text', 'Catatan Teks'),
]


class QualityTeam(models.Model):
    _name = 'clickerp.quality.team'
    _description = 'Tim Mutu'

    name = fields.Char('Tim', required=True)
    user_ids = fields.Many2many('res.users', string='Anggota')
    color = fields.Integer('Warna')
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)


class QualityReason(models.Model):
    _name = 'clickerp.quality.reason'
    _description = 'Penyebab Masalah Mutu'

    name = fields.Char('Penyebab', required=True)


class QualityAlertStage(models.Model):
    _name = 'clickerp.quality.alert.stage'
    _description = 'Tahap Peringatan Mutu'
    _order = 'sequence, id'

    name = fields.Char('Tahap', required=True)
    sequence = fields.Integer('Urutan', default=10)
    done = fields.Boolean('Tahap Selesai')
    fold = fields.Boolean('Lipat di Kanban')


class QualityPoint(models.Model):
    _name = 'clickerp.quality.point'
    _description = 'Titik Kontrol Mutu'
    _inherit = ['mail.thread', 'clickerp.smartfill.mixin']
    _order = 'sequence, id'

    _zf_ui_tier = {'title': 'primary', 'test_type': 'primary', 'picking_type_ids': 'primary', 'operation_ids': 'primary',
                   'product_ids': 'primary', 'category_ids': 'secondary', 'team_id': 'secondary', 'user_id': 'secondary', 'company_id': 'advanced'}
    _zf_preset_fields = ['test_type', 'unit', 'norm', 'tolerance_min', 'tolerance_max', 'team_id', 'user_id']

    name = fields.Char('Referensi', default='Baru', copy=False, readonly=True)
    title = fields.Char('Judul', required=True, tracking=True)
    sequence = fields.Integer('Urutan', default=10)
    active = fields.Boolean(default=True)
    product_ids = fields.Many2many('product.product', string='Produk')
    category_ids = fields.Many2many('product.category', string='Kategori Produk')
    picking_type_ids = fields.Many2many('stock.picking.type', string='Tipe Operasi Stok')
    operation_ids = fields.Many2many('mrp.routing.workcenter', 'clickerp_quality_point_operation_rel',
                                     'point_id', 'operation_id', string='Operasi Produksi')
    test_type = fields.Selection(TEST_TYPES, 'Jenis Uji', default='passfail', required=True)
    required = fields.Boolean('Wajib', default=True,
                              help='Pengiriman/penerimaan tidak bisa divalidasi, dan work order tidak bisa selesai, sebelum diperiksa.')
    norm = fields.Float('Nilai Acuan', digits=(16, 4))
    tolerance_min = fields.Float('Batas Bawah', digits=(16, 4))
    tolerance_max = fields.Float('Batas Atas', digits=(16, 4))
    unit = fields.Char('Satuan')
    team_id = fields.Many2one('clickerp.quality.team', 'Tim')
    user_id = fields.Many2one('res.users', 'Penanggung Jawab')
    note = fields.Html('Petunjuk')
    failure_message = fields.Html('Pesan Jika Gagal')
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)
    check_ids = fields.One2many('clickerp.quality.check', 'point_id')
    check_count = fields.Integer(compute='_compute_check_count')

    scope_warning = fields.Char(compute='_compute_scope_warning')
    product_count = fields.Integer('Produk yang Diperiksa', compute='_compute_product_count')

    @api.depends('product_ids', 'category_ids')
    def _compute_product_count(self):
        for p in self:
            p.product_count = self.env['product.product'].search_count(p._product_domain())

    @api.depends('product_ids', 'category_ids', 'picking_type_ids', 'operation_ids', 'required')
    def _compute_scope_warning(self):
        for p in self:
            if not p.picking_type_ids and not p.operation_ids:
                p.scope_warning = self.env._('Titik ini belum berlaku di mana pun. Pilih tipe operasi stok atau operasi produksi.')
            elif not p.product_ids and not p.category_ids:
                p.scope_warning = self.env._('Tanpa produk atau kategori, titik ini berlaku untuk SEMUA produk pada operasi yang dipilih.') + (
                    ' ' + self.env._('Karena wajib, semuanya tertahan sampai diperiksa.') if p.required else '')
            else:
                p.scope_warning = False

    @api.depends('check_ids')
    def _compute_check_count(self):
        data = dict(self.env['clickerp.quality.check']._read_group([('point_id', 'in', self.ids)], ['point_id'], ['__count']))
        for p in self:
            p.check_count = data.get(p, 0)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Baru') == 'Baru':
                vals['name'] = self.env['ir.sequence'].next_by_code('clickerp.quality.point') or 'Baru'
        return super().create(vals_list)

    @api.constrains('tolerance_min', 'tolerance_max', 'test_type')
    def _check_tolerance(self):
        for p in self:
            if p.test_type == 'measure' and p.tolerance_max and p.tolerance_min > p.tolerance_max:
                raise ValidationError(self.env._('Batas bawah tidak boleh lebih besar dari batas atas.'))

    def _matches_product(self, product):
        self.ensure_one()
        if not self.product_ids and not self.category_ids:
            return True
        if product in self.product_ids:
            return True
        # Kategori yang dipilih mencakup semua kategori di bawahnya.
        chain = {int(i) for i in (product.categ_id.parent_path or '').split('/') if i}
        return not chain.isdisjoint(self.category_ids.ids)

    def action_view_products(self):
        """Buka daftar produk yang terkena titik kontrol ini."""
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Produk yang Diperiksa'), 'res_model': 'product.product',
                'view_mode': 'list,form', 'domain': self._product_domain(), 'context': {'create': False}}

    def _product_domain(self):
        self.ensure_one()
        if not self.product_ids and not self.category_ids:
            return [('type', '=', 'consu')]
        return ['|', ('id', 'in', self.product_ids.ids), ('categ_id', 'child_of', self.category_ids.ids)]

    def action_view_checks(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Pemeriksaan'), 'res_model': 'clickerp.quality.check',
                'view_mode': 'list,form', 'domain': [('point_id', '=', self.id)]}


class QualityCheck(models.Model):
    _name = 'clickerp.quality.check'
    _description = 'Pemeriksaan Mutu'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Nomor', default='Baru', copy=False, readonly=True)
    point_id = fields.Many2one('clickerp.quality.point', 'Titik Kontrol', ondelete='set null', index=True)
    title = fields.Char('Judul', required=True)
    product_id = fields.Many2one('product.product', 'Produk', index=True)
    picking_id = fields.Many2one('stock.picking', 'Transfer', ondelete='cascade', index=True)
    workorder_id = fields.Many2one('mrp.workorder', 'Work Order', ondelete='cascade', index=True)
    production_id = fields.Many2one('mrp.production', 'Pesanan Produksi', related='workorder_id.production_id', store=True)
    lot_id = fields.Many2one('stock.lot', 'Lot/Serial')
    test_type = fields.Selection(TEST_TYPES, 'Jenis Uji', default='passfail', required=True)
    required = fields.Boolean('Wajib', default=True)
    quality_state = fields.Selection([
        ('none', 'Belum Diperiksa'), ('pass', 'Lulus'), ('fail', 'Gagal'),
    ], 'Status', default='none', required=True, tracking=True, index=True)
    measure = fields.Float('Hasil Ukur', digits=(16, 4))
    norm = fields.Float('Nilai Acuan', digits=(16, 4))
    tolerance_min = fields.Float('Batas Bawah', digits=(16, 4))
    tolerance_max = fields.Float('Batas Atas', digits=(16, 4))
    unit = fields.Char('Satuan')
    measure_success = fields.Selection([('none', 'Belum'), ('pass', 'Sesuai'), ('fail', 'Tidak Sesuai')],
                                       compute='_compute_measure_success', store=True)
    note = fields.Html('Catatan')
    picture = fields.Image('Foto', max_width=1280, max_height=1280)
    team_id = fields.Many2one('clickerp.quality.team', 'Tim')
    user_id = fields.Many2one('res.users', 'Penanggung Jawab')
    control_date = fields.Datetime('Tanggal Pemeriksaan', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)
    alert_ids = fields.One2many('clickerp.quality.alert', 'check_id')
    alert_count = fields.Integer(compute='_compute_alert_count')

    @api.depends('alert_ids')
    def _compute_alert_count(self):
        for c in self:
            c.alert_count = len(c.alert_ids)

    @api.depends('test_type', 'measure', 'tolerance_min', 'tolerance_max', 'quality_state')
    def _compute_measure_success(self):
        for c in self:
            if c.test_type != 'measure' or c.quality_state == 'none':
                c.measure_success = 'none'
            else:
                c.measure_success = 'pass' if c._in_tolerance(c.measure) else 'fail'

    def _in_tolerance(self, value):
        self.ensure_one()
        if not (self.tolerance_min or self.tolerance_max):
            return True
        upper = self.tolerance_max if self.tolerance_max else float('inf')
        return self.tolerance_min <= value <= upper

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Baru') == 'Baru':
                vals['name'] = self.env['ir.sequence'].next_by_code('clickerp.quality.check') or 'Baru'
        return super().create(vals_list)

    def do_pass(self):
        for c in self:
            if c.test_type == 'measure' and not c._in_tolerance(c.measure):
                raise UserError(self.env._('Hasil ukur %(m)s di luar toleransi (%(a)s – %(b)s); tandai sebagai Gagal.',
                                           m=c.measure, a=c.tolerance_min, b=c.tolerance_max))
            if c.test_type == 'picture' and not c.picture:
                raise UserError(self.env._('Pemeriksaan "%s" membutuhkan foto.', c.title))
            c.write({'quality_state': 'pass', 'control_date': fields.Datetime.now(),
                     'user_id': c.user_id.id or self.env.user.id})
        return True

    def do_fail(self, create_alert=True):
        for c in self:
            c.write({'quality_state': 'fail', 'control_date': fields.Datetime.now(),
                     'user_id': c.user_id.id or self.env.user.id})
            if create_alert and not c.alert_ids:
                c._create_alert()
        return True

    def do_measure(self, value):
        """Catat hasil ukur lalu tentukan lulus/gagal sesuai toleransi."""
        for c in self:
            c.measure = value
            c.do_pass() if c._in_tolerance(value) else c.do_fail()
        return True

    def do_reset(self):
        self.write({'quality_state': 'none', 'control_date': False})

    def _create_alert(self):
        self.ensure_one()
        stage = self.env['clickerp.quality.alert.stage'].search([], limit=1)
        return self.env['clickerp.quality.alert'].create({
            'title': self.env._('Gagal: %s', self.title),
            'check_id': self.id,
            'product_id': self.product_id.id,
            'team_id': self.team_id.id,
            'user_id': self.user_id.id,
            'stage_id': stage.id,
            'workorder_id': self.workorder_id.id,
            'picking_id': self.picking_id.id,
            'company_id': self.company_id.id,
        })

    def action_view_alerts(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Peringatan Mutu'), 'res_model': 'clickerp.quality.alert',
                'view_mode': 'list,kanban,form', 'domain': [('check_id', '=', self.id)]}


class QualityAlert(models.Model):
    _name = 'clickerp.quality.alert'
    _description = 'Peringatan Mutu'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, id desc'

    name = fields.Char('Nomor', default='Baru', copy=False, readonly=True)
    title = fields.Char('Judul', required=True, tracking=True)
    check_id = fields.Many2one('clickerp.quality.check', 'Pemeriksaan', ondelete='set null')
    product_id = fields.Many2one('product.product', 'Produk')
    workorder_id = fields.Many2one('mrp.workorder', 'Work Order', ondelete='set null')
    production_id = fields.Many2one('mrp.production', related='workorder_id.production_id', store=True)
    picking_id = fields.Many2one('stock.picking', 'Transfer', ondelete='set null')
    lot_id = fields.Many2one('stock.lot', 'Lot/Serial')
    reason_id = fields.Many2one('clickerp.quality.reason', 'Penyebab', tracking=True)
    team_id = fields.Many2one('clickerp.quality.team', 'Tim', tracking=True)
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', tracking=True)
    stage_id = fields.Many2one('clickerp.quality.alert.stage', 'Tahap', tracking=True, group_expand='_read_group_stage_ids',
                               default=lambda s: s.env['clickerp.quality.alert.stage'].search([], limit=1))
    priority = fields.Selection([('0', 'Normal'), ('1', 'Rendah'), ('2', 'Tinggi'), ('3', 'Mendesak')], 'Prioritas', default='0')
    description = fields.Html('Deskripsi')
    action_corrective = fields.Html('Tindakan Korektif')
    action_preventive = fields.Html('Tindakan Pencegahan')
    date_assign = fields.Datetime('Tanggal Ditugaskan')
    date_close = fields.Datetime('Tanggal Selesai')
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)
    color = fields.Integer()

    @api.model
    def _read_group_stage_ids(self, stages, domain):
        return stages.search([], order=stages._order)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Baru') == 'Baru':
                vals['name'] = self.env['ir.sequence'].next_by_code('clickerp.quality.alert') or 'Baru'
            if vals.get('user_id') and not vals.get('date_assign'):
                vals['date_assign'] = fields.Datetime.now()
        return super().create(vals_list)

    def write(self, vals):
        if 'stage_id' in vals:
            done = self.env['clickerp.quality.alert.stage'].browse(vals['stage_id']).done
            vals['date_close'] = fields.Datetime.now() if done else False
        if vals.get('user_id'):
            vals.setdefault('date_assign', fields.Datetime.now())
        return super().write(vals)
