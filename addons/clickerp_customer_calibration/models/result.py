"""Hasil kalibrasi satu alat: diukur teknisi, diterbitkan orang kedua, lalu tidak bisa diubah lagi. Sertifikat laboratorium luar dicatat di tempat yang sama."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tools import format_date

STATES = [('draft', 'Diisi'), ('review', 'Menunggu Diterbitkan'), ('issued', 'Terbit'), ('replaced', 'Diganti')]
VERDICTS = [('pass', 'Dalam Batas'), ('fail', 'Di Luar Batas'), ('open', 'Tidak Dinilai')]
SYSTEM = {'state', 'name', 'issuer_id', 'issued_on', 'submitted_by_id', 'kind', 'replaces_id', 'unit_id', 'service_line_id'}
ISSUER = 'clickerp_customer_calibration.group_issuer'


class CalibrationResult(models.Model):
    _name = 'clickerp.calibration.result'
    _description = 'Hasil Kalibrasi'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'

    name = fields.Char('Nomor', readonly=True, copy=False, default='Draf', index=True)
    kind = fields.Selection([('own', 'Dikerjakan Sendiri'), ('external', 'Laboratorium Luar')], 'Pelaksana', default='own', required=True, readonly=True)
    state = fields.Selection(STATES, 'Status', default='draft', required=True, readonly=True, copy=False, tracking=True, index=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, readonly=True)
    unit_id = fields.Many2one('clickerp.customer.unit', 'Alat Pelanggan', readonly=True, index=True, ondelete='restrict')
    partner_id = fields.Many2one('res.partner', 'Pelanggan', required=True, index=True, ondelete='restrict')
    product_id = fields.Many2one('product.product', 'Alat', required=True, ondelete='restrict', domain="[('type', '!=', 'service')]")
    serial = fields.Char('Nomor Seri', index='btree_not_null')
    picking_id = fields.Many2one('stock.picking', 'Pengiriman', readonly=True, ondelete='set null', index='btree_not_null', groups='stock.group_stock_user')
    service_line_id = fields.Many2one('sale.order.line', readonly=True, ondelete='set null', groups='sales_team.group_sale_salesman')
    order_name = fields.Char('Pesanan', compute='_compute_order_name', store=True, compute_sudo=True)
    date = fields.Date('Tanggal Kalibrasi', required=True, default=lambda s: s.env.company._clickerp_local_day(), tracking=True)
    technician_id = fields.Many2one('res.users', 'Teknisi', default=lambda s: s.env.user, domain="[('share', '=', False)]")
    standard_ids = fields.Many2many('maintenance.equipment', string='Alat Standar', domain="[('needs_calibration', '=', True)]")
    standard_warning = fields.Char(compute='_compute_standard_warning', compute_sudo=True)
    environment = fields.Char('Kondisi Ruang', help='Mis. 23 °C, 55% RH.')
    method = fields.Char('Metode')
    point_ids = fields.One2many('clickerp.calibration.point', 'result_id', 'Titik Ukur')
    verdict = fields.Selection(VERDICTS, 'Kesimpulan', compute='_compute_verdict', store=True)
    note = fields.Text('Catatan', help='Tercetak di laporan.')
    review_note = fields.Char('Yang Perlu Diperbaiki', copy=False, tracking=True)
    submitted_by_id = fields.Many2one('res.users', 'Diajukan Oleh', readonly=True, copy=False)
    issuer_id = fields.Many2one('res.users', 'Diterbitkan Oleh', readonly=True, copy=False)
    issued_on = fields.Datetime('Diterbitkan Pada', readonly=True, copy=False)
    replaces_id = fields.Many2one('clickerp.calibration.result', 'Menggantikan', readonly=True, copy=False)
    provider = fields.Char('Laboratorium')
    file = fields.Binary('Sertifikat', attachment=True, copy=False)
    file_name = fields.Char()

    # ------------------------------------------------------------------ hitung
    @api.depends('service_line_id')
    def _compute_order_name(self):
        for rec in self:
            rec.order_name = rec.service_line_id.order_id.name

    @api.depends('point_ids.passed', 'point_ids.measured', 'point_ids.tolerance')
    def _compute_verdict(self):
        for rec in self:
            judged = rec.point_ids.filtered('tolerance')
            rec.verdict = 'open' if not judged or not all(judged.mapped('measured')) else 'pass' if all(judged.mapped('passed')) else 'fail'

    def _expired_standards(self):
        """Alat standar yang masa berlakunya tidak mencakup tanggal pengukuran."""
        self.ensure_one()
        return self.sudo().standard_ids.filtered(lambda e: not e.calibration_due or not self.date or e.calibration_due < self.date)

    @api.depends('standard_ids.calibration_due', 'date', 'state')
    def _compute_standard_warning(self):
        for rec in self:
            bad = rec._expired_standards() if rec.state in ('draft', 'review') else False
            rec.standard_warning = self.env._('Masa berlakunya tidak mencakup tanggal ini: %s.', ', '.join(
                f'{e.name} ({format_date(self.env, e.calibration_due) if e.calibration_due else self.env._("belum dijadwalkan")})' for e in bad)) if bad else False

    # ------------------------------------------------------------------ isian awal
    @api.model
    def _vals_for(self, product, partner, company, unit=None, serial=False, picking=None):
        """Titik ukur dari templat, atau dari hasil terakhir produk yang sama. Alat standar dan kondisi ruang mengikuti hasil terakhir."""
        mine = [('kind', '=', 'own'), ('company_id', '=', company.id), ('state', 'in', ('review', 'issued', 'replaced'))]
        same = self.sudo().search([*mine, ('product_id', '=', product.id)], limit=1)
        template = self.env['clickerp.calibration.template']._for_product(product)
        points = [{'name': p.name, 'unit': p.unit, 'nominal': p.nominal, 'tolerance': p.tolerance, 'sequence': p.sequence} for p in template.point_ids or same.point_ids]
        day = company._clickerp_local_day()
        recent = self.sudo().search([*mine, ('technician_id', '=', self.env.uid), ('date', '=', day)], limit=1)
        line = unit.sudo().service_line_id if unit and unit.sudo().service_state == 'sale' else None
        return {'product_id': product.id, 'partner_id': partner.id, 'company_id': company.id, 'unit_id': unit.id if unit else False, 'serial': unit.serial if unit else serial,
                'picking_id': picking.id if picking else False, 'service_line_id': line.id if line else False, 'method': template.method or same.method, 'environment': recent.environment,
                'standard_ids': [Command.set((same or recent).standard_ids.filtered(lambda e: e.calibration_due and e.calibration_due >= day).ids)], 'point_ids': [Command.create(p) for p in points]}

    # ------------------------------------------------------------------ pengaman
    @api.model_create_multi
    def create(self, vals_list):
        Unit = self.env['clickerp.customer.unit']
        for vals in vals_list:
            if not self.env.su and (vals.get('kind', 'own') != 'own' or vals.get('state', 'draft') != 'draft' or any(vals.get(key) for key in ('issuer_id', 'issued_on', 'submitted_by_id'))):
                raise AccessError(self.env._('Hasil kalibrasi dimulai sebagai draf, lalu diterbitkan lewat tombolnya.'))
            if vals.get('unit_id'):
                Unit.browse(vals['unit_id']).check_access('read')
        return super().create([{**vals, **({'name': 'Draf'} if vals.get('kind', 'own') == 'own' else {})} for vals in vals_list])

    def _store(self, vals):
        return super().write(vals)

    def write(self, vals):
        if not self.env.su and SYSTEM & set(vals):
            raise AccessError(self.env._('Status dan nomornya hanya berubah lewat tombol di atas.'))
        if self.filtered(lambda r: r.state in ('issued', 'replaced')):
            raise UserError(self.env._('Hasil yang sudah terbit tidak bisa diubah. Klik “Buat Pengganti” bila ada yang salah.'))
        if set(vals) - {'review_note'} and self.filtered(lambda r: r.state == 'review'):
            raise UserError(self.env._('Hasil ini sedang diperiksa. Klik “Tarik Kembali” dulu untuk mengubahnya.'))
        result = super().write(vals)
        if vals.get('serial'):
            for unit in self.unit_id.filtered(lambda u: not u.serial):
                unit.sudo().serial = vals['serial']
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_drafts_only(self):
        if self.filtered(lambda r: r.state != 'draft'):
            raise UserError(self.env._('Hanya draf yang bisa dihapus.'))

    def _number(self, value):
        """Angka di laporan: koma desimal, tanpa nol di belakang."""
        return f'{value:.4f}'.rstrip('0').rstrip('.').replace('.', ',') if abs(value) >= 5e-5 else '0'

    def _accreditation(self):
        return self.env['clickerp.recal.policy']._for(self.company_id).accreditation

    # ------------------------------------------------------------------ alur
    def _problems(self):
        """Yang masih kurang sebelum bisa diajukan, sebagai kalimat."""
        self.ensure_one()
        missing, number = [], self._number
        if not self.serial:
            missing.append(self.env._('Nomor seri belum diisi.'))
        if self.date > self.company_id._clickerp_local_day():
            missing.append(self.env._('Tanggal kalibrasinya belum terjadi.'))
        blank = self.point_ids.filtered(lambda p: not p.measured)
        if not self.point_ids:
            missing.append(self.env._('Titik ukurnya belum ada.'))
        elif blank:
            missing.append(self.env._('Belum diukur: %s.', ', '.join(f'{p.name} {number(p.nominal)} {p.unit or ""}'.strip() for p in blank)))
        if not self.standard_ids:
            missing.append(self.env._('Pilih alat standar yang dipakai.'))
        elif self._expired_standards():
            missing.append(self.standard_warning)
        return missing

    def action_submit(self):
        for rec in self.filtered(lambda r: r.state == 'draft'):
            problems = rec._problems()
            if problems:
                raise UserError(f'{rec.product_id.display_name} {rec.serial or ""}\n' + '\n'.join(problems))
            rec.check_access('write')
            rec._store({'state': 'review', 'submitted_by_id': self.env.uid, 'review_note': False})

    def action_recall(self):
        self.check_access('write')
        self.filtered(lambda r: r.state == 'review')._store({'state': 'draft'})

    def action_reject(self):
        self._check_issuer()
        for rec in self.filtered(lambda r: r.state == 'review'):
            if not rec.review_note:
                raise UserError(self.env._('Isi dulu “Yang Perlu Diperbaiki” supaya teknisinya tahu.'))
            rec._store({'state': 'draft'})

    def _check_issuer(self):
        if not self.env.su and not self.env.user.has_group(ISSUER):
            raise AccessError(self.env._('Hanya penerbit hasil kalibrasi yang dapat melakukan ini.'))

    def action_issue(self):
        self._check_issuer()
        for rec in self.filtered(lambda r: r.state == 'review'):
            policy = self.env['clickerp.recal.policy']._for(rec.company_id)
            if not policy.self_issue and self.env.user in rec.technician_id | rec.submitted_by_id:
                raise UserError(self.env._('Hasil ini Anda ukur atau ajukan sendiri, jadi harus diterbitkan orang lain.'))
            problems = rec._problems()
            if problems:
                raise UserError('\n'.join(problems))
            rec._store({'state': 'issued', 'name': policy.sequence_id.next_by_id(rec.date), 'issuer_id': self.env.uid, 'issued_on': fields.Datetime.now()})
            rec._settle()

    def _settle(self):
        """Hasil yang baru berlaku: yang lama diganti, jatuh tempo alatnya bergeser, dan sales di pesanannya dikabari."""
        self.ensure_one()
        old = self.replaces_id
        if old.state == 'issued':
            old._store({'state': 'replaced'})
        unit = self.sudo().unit_id
        if not unit:
            return
        order = unit.service_line_id.order_id
        if order.state == 'sale':
            self.sudo()._store({'service_line_id': unit.service_line_id.id})
        if order:
            order.message_post(body=self.env._('Hasil kalibrasi %(n)s untuk %(u)s sudah tercatat.', n=self.name, u=unit.display_name))
        unit._calibrated(self.date, before=old.date)

    def _attach(self, unit):
        """Hubungkan hasil yang dibuat sebelum alatnya terdaftar."""
        self.ensure_one()
        self._store({'unit_id': unit.id})
        if self.serial and not unit.serial:
            unit.serial = self.serial
        if self.state == 'issued':
            unit._calibrated(self.date)

    def action_replace(self):
        self.ensure_one()
        if self.state != 'issued' or self.kind != 'own':
            raise UserError(self.env._('Yang bisa diganti hanya hasil sendiri yang sudah terbit.'))
        self.check_access('write')
        fresh = self.search([('replaces_id', '=', self.id), ('state', 'in', ('draft', 'review'))], limit=1)
        if not fresh:
            keep = ('name', 'unit', 'nominal', 'standard_value', 'reading', 'measured', 'uncertainty', 'tolerance', 'sequence')
            fresh = self.create({'product_id': self.product_id.id, 'partner_id': self.partner_id.id, 'company_id': self.company_id.id, 'unit_id': self.unit_id.id, 'serial': self.serial,
                                 'date': self.date, 'standard_ids': [Command.set(self.standard_ids.ids)], 'environment': self.environment, 'method': self.method, 'note': self.note,
                                 'replaces_id': self.id, 'point_ids': [Command.create({key: p[key] for key in keep}) for p in self.point_ids]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Hasil Pengganti'), 'res_model': self._name, 'res_id': fresh.id, 'view_mode': 'form', 'views': [(False, 'form')]}


class CalibrationPoint(models.Model):
    _name = 'clickerp.calibration.point'
    _description = 'Titik Ukur'
    _order = 'sequence, id'

    result_id = fields.Many2one('clickerp.calibration.result', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char('Besaran', required=True)
    unit = fields.Char('Satuan')
    nominal = fields.Float('Titik Ukur', digits=(16, 4))
    standard_value = fields.Float('Pembacaan Standar', digits=(16, 4), compute='_compute_standard_value', store=True, readonly=False, help='Sama dengan titik ukurnya, kecuali diubah.')
    reading = fields.Float('Pembacaan Alat', digits=(16, 4))
    measured = fields.Boolean('Diukur', help='Tercentang sendiri saat angkanya diketik. Centang sendiri bila hasilnya memang nol.')
    correction = fields.Float('Koreksi', digits=(16, 4), compute='_compute_correction', store=True, help='Pembacaan standar dikurangi pembacaan alat.')
    uncertainty = fields.Float('Ketidakpastian (±)', digits=(16, 4))
    tolerance = fields.Float('Batas Koreksi (±)', digits=(16, 4))
    passed = fields.Boolean('Dalam Batas', compute='_compute_correction', store=True)

    @api.depends('nominal')
    def _compute_standard_value(self):
        for rec in self:
            rec.standard_value = rec.nominal

    @api.depends('standard_value', 'reading', 'measured', 'tolerance')
    def _compute_correction(self):
        for rec in self:
            rec.correction = round(rec.standard_value - rec.reading, 4) if rec.measured else 0
            rec.passed = bool(rec.measured and rec.tolerance and abs(rec.correction) <= rec.tolerance + 1e-9)

    @api.onchange('reading')
    def _onchange_reading(self):
        if self.reading:
            self.measured = True

    def _check_open(self, results):
        if results.filtered(lambda r: r.state != 'draft'):
            raise UserError(self.env._('Titik ukur hanya bisa diubah selama hasilnya masih diisi.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_open(self.env['clickerp.calibration.result'].browse({vals['result_id'] for vals in vals_list if vals.get('result_id')}))
        return super().create([{**vals, 'measured': True} if vals.get('reading') else vals for vals in vals_list])

    def write(self, vals):
        self._check_open(self.result_id | self.env['clickerp.calibration.result'].browse(vals.get('result_id') or []))
        return super().write({**vals, 'measured': True} if 'reading' in vals and 'measured' not in vals else vals)

    def unlink(self):
        self._check_open(self.result_id)
        return super().unlink()
