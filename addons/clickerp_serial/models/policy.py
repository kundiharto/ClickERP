"""Pilihan perusahaan: kapan nomor seri diminta. Mesin stok hanya diberi tahu lewat jenis operasinya."""
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

MODES = [('off', 'Tidak diminta'), ('optional', 'Ditawarkan'), ('reason', 'Diminta, boleh dilewati dengan alasan'), ('required', 'Wajib')]
OWN_SCREEN = ('mrp_operation', 'repair_operation')   # layarnya mengisi nomor sendiri, tanpa jendela isian


class SerialPolicy(models.Model):
    _name = 'clickerp.serial.policy'
    _description = 'Pengaturan Nomor Seri'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    running = fields.Boolean('Berjalan', readonly=True, tracking=True, copy=False)
    stage_ids = fields.One2many('clickerp.serial.stage', 'policy_id', 'Kapan Nomor Diminta')
    category_count = fields.Integer('Kategori yang Dilacak', compute='_compute_counts')
    product_count = fields.Integer('Barang yang Dilacak', compute='_compute_counts')
    waiting_count = fields.Integer('Baris yang Menunggu', compute='_compute_counts',
                                   help='Barang di dokumen yang belum selesai dan akan diminta nomornya dengan pilihan ini.')
    numbered_count = fields.Integer('Nomor Tercatat', compute='_compute_counts')

    _company_unique = models.Constraint('unique(company_id)', 'Pengaturan untuk perusahaan ini sudah ada.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Nomor Seri')

    @api.depends('stage_ids.mode', 'running')
    def _compute_counts(self):
        Template = self.env['product.template'].sudo()
        chosen = Template._serial_wanted_domain()
        for rec in self:
            asking = rec.stage_ids.filtered(lambda s: s.mode != 'off').picking_type_id
            rec.category_count = self.env['product.category'].sudo().search_count([('serial_effective', '=', 'serial')])
            rec.product_count = Template.search_count(chosen)
            rec.waiting_count = self.env['stock.move'].sudo().search_count([
                ('picking_type_id', 'in', asking.ids), ('state', 'in', ('waiting', 'confirmed', 'partially_available', 'assigned')),
                ('product_id.product_tmpl_id', 'in', Template._search(chosen))]) if asking else 0
            rec.numbered_count = self.env['stock.lot'].sudo().search_count([('product_id.tracking', '=', 'serial'), ('serial_placeholder', '=', False), ('company_id', 'in', (False, rec.company_id.id))])

    # ------------------------------------------------------------------ membuka
    @api.model
    def _for(self, company):
        policy = self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().create({'company_id': company.id})
        policy._fill_stages()
        return policy.with_env(self.env)

    def _fill_stages(self):
        """Satu baris untuk tiap jenis operasi. Gudang yang dibuat belakangan tidak ikut meminta nomor sebelum dipilih."""
        for rec in self.sudo():
            types = self.env['stock.picking.type'].sudo().with_context(active_test=False).search([('company_id', '=', rec.company_id.id)])
            self.env['clickerp.serial.stage'].sudo().create([
                {'policy_id': rec.id, 'picking_type_id': kind.id, 'mode': 'reason' if kind.code == 'outgoing' and not rec.running else 'off'}
                for kind in types - rec.with_context(active_test=False).stage_ids.picking_type_id])

    @api.model
    def _open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Nomor Seri'), 'res_model': self._name, 'res_id': self._for(self.env.company).id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}

    # ------------------------------------------------------------------ keputusan
    def _preset(self, codes):
        self.ensure_one()
        self.check_access('write')
        for stage in self.stage_ids:
            wanted = 'reason' if stage.picking_type_id.code in codes else 'off'
            if stage.mode != wanted:
                stage.mode = wanted

    def action_preset_shipping(self):
        self._preset(('outgoing', 'dropship'))

    def action_preset_receiving(self):
        self._preset(('incoming', 'outgoing', 'dropship'))

    def action_start(self):
        self.ensure_one()
        self.check_access('write')
        if not self.stage_ids.filtered(lambda s: s.mode != 'off'):
            raise UserError(self.env._('Pilih dulu kapan nomornya diminta. Paling sederhana: klik “Saat Dikirim Saja”.'))
        if not self.product_count:
            raise UserError(self.env._('Belum ada barang yang dilacak. Klik “Pilih Barang”, lalu tandai kategorinya.'))
        self.running = True
        self.env.ref('base.group_user').sudo()._apply_group(self.env.ref('stock.group_production_lot').sudo())
        self.stage_ids._apply()
        self.env['product.template']._serial_sync()

    def action_stop(self):
        """Berhenti meminta nomor. Barangnya tetap ditandai dilacak, jadi nomor yang sudah tercatat tidak hilang."""
        self.ensure_one()
        self.check_access('write')
        self.running = False
        self.stage_ids._apply()

    def action_open_categories(self):
        used = set()
        for category, _count in self.env['product.template'].sudo()._read_group([('is_storable', '=', True)], ['categ_id'], ['__count']):
            used.update(int(part) for part in (category.parent_path or '').split('/') if part)
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_serial.action_serial_categories'), 'domain': [('id', 'in', sorted(used))]}

    def action_open_products(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Barang yang Dilacak'), 'res_model': 'product.template', 'view_mode': 'list,form',
                'domain': list(self.env['product.template']._serial_wanted_domain())}


class SerialStage(models.Model):
    _name = 'clickerp.serial.stage'
    _description = 'Kapan Nomor Seri Diminta'
    _order = 'sequence, id'

    policy_id = fields.Many2one('clickerp.serial.policy', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='policy_id.company_id', store=True, index=True)
    picking_type_id = fields.Many2one('stock.picking.type', 'Saat', required=True, readonly=True, ondelete='cascade')
    active = fields.Boolean(related='picking_type_id.active', store=True)
    code = fields.Selection(related='picking_type_id.code')
    sequence = fields.Integer(compute='_compute_sequence', store=True)
    mode = fields.Selection(MODES, 'Nomor Seri', required=True, default='off')

    _type_unique = models.Constraint('unique(policy_id, picking_type_id)', 'Jenis operasi ini sudah ada di daftar.')

    @api.depends('picking_type_id.code')
    def _compute_sequence(self):
        order = ('incoming', 'internal', 'mrp_operation', 'repair_operation', 'outgoing')
        for rec in self:
            rec.sequence = order.index(rec.picking_type_id.code) if rec.picking_type_id.code in order else len(order)

    @api.constrains('mode')
    def _check_mode(self):
        for rec in self:
            if rec.picking_type_id.code in OWN_SCREEN and rec.mode not in ('off', 'required'):
                raise ValidationError(self.env._('Untuk %s, pilih “Tidak diminta” atau “Wajib”. Nomornya diisi di layar pekerjaannya sendiri.', rec.picking_type_id.name))

    def write(self, vals):
        before = {rec: rec.mode for rec in self}
        res = super().write(vals)
        changed = self.filtered(lambda rec: rec.mode != before[rec])
        labels = dict(MODES)
        for policy, stages in changed.grouped('policy_id').items():
            policy.sudo().message_post(body=' '.join(f'{s.picking_type_id.display_name}: {labels[before[s]]} → {labels[s.mode]}.' for s in stages))
        changed.filtered('policy_id.running')._apply()
        return res

    def _apply(self):
        """Mesin stok mengenal dua tanda di jenis operasi. Keduanya hanya dinyalakan, tidak pernah dimatikan, supaya barang bernomor lot tidak terganggu."""
        for rec in self.with_context(active_test=False):
            asks = rec.policy_id.running and rec.mode != 'off'
            rec.picking_type_id.sudo().write({'serial_mode': rec.mode if asks else 'off', **({'use_create_lots': True, 'use_existing_lots': True} if asks else {})})


class PickingType(models.Model):
    _inherit = 'stock.picking.type'

    serial_mode = fields.Selection(MODES, 'Permintaan Nomor Seri', readonly=True, copy=False, help='Diatur di Inventaris ▸ Konfigurasi ▸ Nomor Seri.')
