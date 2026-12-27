"""Pemeriksaan per nomor seri atau lot: satu baris untuk setiap unit yang datang, dikerjakan dalam satu tabel.
Barisnya mengikuti nomor yang diisi di transfer dan aman dijalankan berulang; yang sudah punya hasil tidak pernah dihapus."""
import hashlib
import math

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Command

SCOPES = [('product', 'Sekali per Produk'), ('unit', 'Setiap Nomor Seri atau Lot'), ('sample', 'Sebagian Nomor Seri atau Lot')]
SHOWN = 3


class QualityPoint(models.Model):
    _inherit = 'clickerp.quality.point'

    check_scope = fields.Selection(SCOPES, 'Cara Memeriksa', default='product', required=True, tracking=True,
                                   help='Per nomor seri berlaku pada transfer stok, untuk produk yang dilacak dengan nomor seri atau lot. Selain itu tetap diperiksa sekali per produk.')
    sample_percent = fields.Integer('Jumlah Sampel (%)', default=20, tracking=True, help='Dibulatkan ke atas, paling sedikit satu.')

    @api.constrains('check_scope', 'sample_percent')
    def _check_sample_percent(self):
        for point in self:
            if point.check_scope == 'sample' and not 1 <= point.sample_percent <= 100:
                raise ValidationError(self.env._('Jumlah sampel harus antara 1 dan 100 persen.'))

    def _per_unit(self, product):
        return self.check_scope != 'product' and product.tracking in ('lot', 'serial')

    def _pick_units(self, serials, decided):
        """Nomor yang harus diperiksa. Sampelnya diacak tetapi selalu sama untuk nomor yang sama, dan yang sudah diperiksa tetap terhitung."""
        self.ensure_one()
        if self.check_scope != 'sample' or not serials:
            return list(serials)
        order = sorted(serials, key=lambda s: (s not in decided, hashlib.sha256(f'{self.id}:{s}'.encode()).hexdigest()))
        chosen = set(order[:math.ceil(len(serials) * self.sample_percent / 100)])
        return [s for s in serials if s in chosen]


class QualityCheck(models.Model):
    _inherit = 'clickerp.quality.check'

    serial = fields.Char('Nomor Seri/Lot', compute='_compute_serial', store=True, readonly=False, index='btree_not_null')
    measured = fields.Boolean('Sudah Diukur', copy=False)
    measure = fields.Float(tracking=True)
    limits = fields.Char('Batas', compute='_compute_limits')
    suggestion = fields.Selection([('missing', 'Belum Diukur'), ('pass', 'Sesuai Batas'), ('fail', 'Di Luar Batas')], 'Dibanding Batas', compute='_compute_suggestion')

    @api.depends('lot_id')
    def _compute_serial(self):
        for check in self:
            check.serial = check.lot_id.name or check.serial

    @api.depends('test_type', 'tolerance_min', 'tolerance_max', 'unit')
    def _compute_limits(self):
        for check in self:
            low, high = f'{check.tolerance_min:g}'.replace('.', ','), f'{check.tolerance_max:g}'.replace('.', ',')
            text = '' if check.test_type != 'measure' or not (check.tolerance_min or check.tolerance_max) else f'{low} – {high}' if check.tolerance_max else self.env._('mulai %s', low)
            check.limits = f'{text} {check.unit or ""}'.strip() if text else False

    @api.depends('test_type', 'measure', 'measured', 'tolerance_min', 'tolerance_max')
    def _compute_suggestion(self):
        for check in self:
            check.suggestion = False if check.test_type != 'measure' else 'missing' if not check.measured else 'pass' if check._in_tolerance(check.measure) else 'fail'

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([{**vals, 'measured': True} if vals.get('measure') else vals for vals in vals_list])

    def write(self, vals):
        if 'measure' in vals and 'measured' not in vals:
            vals = {**vals, 'measured': True}
        return super().write(vals)

    def _create_alert(self):
        alert = super()._create_alert()
        if self.serial:
            alert.write({'title': f'{alert.title} ({self.serial})', 'lot_id': self.lot_id.id})
        return alert

    def _titles(self):
        """Judul pemeriksaan untuk pesan; dua puluh unit dengan uji yang sama cukup disebut sekali."""
        parts = []
        for title, checks in self.grouped('title').items():
            serials = checks.filtered('serial').sorted('id').mapped('serial')
            more = len(serials) - SHOWN
            names = ', '.join(serials[:SHOWN]) + (self.env._(', dan %s lainnya', more) if more > 0 else '')
            parts.append(f'{title} ({names})' if serials else title)
        return ', '.join(parts)

    def _serial_lines(self):
        """Baris transfer yang membawa nomor pemeriksaan ini."""
        self.ensure_one()
        return self.sudo().picking_id.move_line_ids.filtered(lambda l: l.product_id == self.product_id and l._quality_serial() == self.serial)

    def _due_now(self):
        """Tanpa nomor yang tidak ikut diproses kali ini, mis. sisanya menyusul."""
        picked = {picking: any(picking.move_line_ids.mapped('picked')) for picking in self.sudo().picking_id}
        return self.filtered(lambda c: not c.serial or not c.picking_id or not picked[c.sudo().picking_id] or any(c._serial_lines().mapped('picked')))

    def action_confirm_passed(self):
        """Pratinjau sebelum semua yang memenuhi syarat ditandai lulus. Tanpa centang, berlaku untuk seluruh transfer yang sedang dibuka."""
        checks = self or self.search([('picking_id', '=', self.env.context.get('quality_picking_id') or 0)])
        checks = checks.filtered(lambda c: c.quality_state == 'none')
        if not checks:
            raise UserError(self.env._('Tidak ada pemeriksaan yang masih menunggu hasil.'))
        wizard = self.env['clickerp.quality.pass.wizard'].create({'check_ids': [Command.set(checks.ids)]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Konfirmasi Semua yang Lulus'), 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new'}


class PassWizard(models.TransientModel):
    _name = 'clickerp.quality.pass.wizard'
    _description = 'Konfirmasi Pemeriksaan yang Lulus'

    check_ids = fields.Many2many('clickerp.quality.check', readonly=True)
    ready_ids = fields.Many2many('clickerp.quality.check', string='Ditandai Lulus', compute='_compute_groups')
    outside_ids = fields.Many2many('clickerp.quality.check', string='Di Luar Batas', compute='_compute_groups')
    missing_ids = fields.Many2many('clickerp.quality.check', string='Belum Lengkap', compute='_compute_groups')
    ready_count = fields.Integer(compute='_compute_groups')
    unmeasured_count = fields.Integer(compute='_compute_groups')

    @api.depends('check_ids.quality_state', 'check_ids.measure', 'check_ids.measured')
    def _compute_groups(self):
        for wizard in self:
            waiting = wizard.check_ids.filtered(lambda c: c.quality_state == 'none')
            wizard.outside_ids = waiting.filtered(lambda c: c.suggestion == 'fail')
            wizard.missing_ids = waiting.filtered(lambda c: c.suggestion == 'missing' or (c.test_type == 'picture' and not c.picture))
            wizard.ready_ids = waiting - wizard.outside_ids - wizard.missing_ids
            wizard.ready_count = len(wizard.ready_ids)
            wizard.unmeasured_count = len(wizard.ready_ids.filtered(lambda c: c.test_type != 'measure'))

    def action_confirm(self):
        self.ensure_one()
        if not self.ready_ids:
            raise UserError(self.env._('Belum ada yang memenuhi syarat lulus. Isi hasil ukurnya dulu, atau putuskan yang di luar batas satu per satu.'))
        self.ready_ids.do_pass()
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _quality_serials(self, product):
        lines = self.move_line_ids.filtered(lambda l: l.product_id == product and l.quantity > 0 and l._quality_serial())
        return list(dict.fromkeys(line._quality_serial() for line in lines.sorted('id')))

    def _quality_unit_vals(self, point, product):
        """Selaraskan baris satu titik kontrol dengan nomor di transfer ini, lalu kembalikan yang masih harus dibuat."""
        self.ensure_one()
        checks = self.quality_check_ids.filtered(lambda c: c.point_id == point and c.product_id == product)
        whole = checks.filtered(lambda c: not c.serial)
        if whole.filtered(lambda c: c.quality_state != 'none'):
            return []       # sudah diputuskan untuk seluruh produk sebelum aturannya diubah
        whole.unlink()
        units = checks - whole
        serials = self._quality_serials(product)
        touched = units.filtered(lambda c: c.quality_state != 'none' or c.measured)
        wanted = point._pick_units(serials, set(touched.mapped('serial')))
        (units - touched).filtered(lambda c: c.serial not in wanted).unlink()
        have = set(units.exists().mapped('serial'))
        lots = {line._quality_serial(): line.lot_id.id for line in self.move_line_ids if line.product_id == product}
        return [self.env['clickerp.quality.mixin'].sudo()._quality_check_vals(point, product, picking_id=self.id, serial=serial, lot_id=lots.get(serial))
                for serial in wanted if serial not in have]

    def action_open_quality_checks(self):
        action = super().action_open_quality_checks()
        if any(self.quality_check_ids.mapped('serial')):
            units = self.env.ref('clickerp_quality.view_quality_check_units_list').id
            action.update({'name': self.env._('Uji per Unit %s', self.name), 'views': [(units, 'list'), (False, 'form')], 'context': {'quality_picking_id': self.id}})
        return action

    def _action_done(self):
        result = super()._action_done()
        for picking in self.sudo().filtered(lambda p: p.state == 'done'):
            units = picking.quality_check_ids.filtered('serial')
            for check in units:
                line = check._serial_lines()[:1]
                if line.lot_id and check.lot_id != line.lot_id:
                    check.lot_id = line.lot_id
                    check.alert_ids.filtered(lambda a: not a.lot_id).lot_id = line.lot_id
                elif not line and check.quality_state == 'none':
                    check.unlink()      # nomornya menyusul di transfer berikutnya
        return result


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    def _quality_serial(self):
        self.ensure_one()
        return (self.lot_id.name or self.lot_name or '').strip()

    def _quality_sync(self):
        """Baris pemeriksaan muncul begitu nomornya diisi atau dipindai."""
        pickings = self.sudo().picking_id.filtered(lambda p: p.state not in ('draft', 'done', 'cancel'))
        if pickings and self.env['clickerp.quality.point'].sudo().search_count(
                [('check_scope', '!=', 'product'), ('picking_type_ids', 'in', pickings.picking_type_id.ids)], limit=1):
            pickings._create_quality_checks()

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.filtered(lambda l: l.lot_id or l.lot_name)._quality_sync()
        return lines

    def write(self, vals):
        result = super().write(vals)
        if {'lot_id', 'lot_name'} & set(vals):
            self._quality_sync()
        return result
