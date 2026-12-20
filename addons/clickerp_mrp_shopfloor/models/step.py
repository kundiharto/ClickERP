from odoo import api, fields, models


class ClickerpMrpStep(models.Model):
    _name = 'clickerp.mrp.step'
    _description = 'Langkah Instruksi Kerja'
    _order = 'operation_id, sequence, id'

    name = fields.Char('Langkah', required=True)
    sequence = fields.Integer('Urutan', default=10)
    operation_id = fields.Many2one('mrp.routing.workcenter', 'Operasi', required=True, ondelete='cascade', index=True)
    kind = fields.Selection([
        ('instruction', 'Instruksi'),
        ('checklist', 'Ceklis'),
        ('measure', 'Pengukuran'),
        ('photo', 'Foto'),
    ], 'Jenis', default='instruction', required=True)
    required = fields.Boolean('Wajib', default=True, help='Work order tidak bisa diselesaikan sebelum langkah wajib selesai.')
    instruction = fields.Html('Petunjuk')
    image = fields.Image('Gambar', max_width=1024, max_height=1024)
    unit = fields.Char('Satuan')
    norm = fields.Float('Nilai Acuan', digits=(16, 4))
    tolerance_min = fields.Float('Batas Bawah', digits=(16, 4))
    tolerance_max = fields.Float('Batas Atas', digits=(16, 4))


class ClickerpMrpStepResult(models.Model):
    _name = 'clickerp.mrp.step.result'
    _description = 'Hasil Langkah Instruksi Kerja'
    _order = 'workorder_id, sequence, id'

    workorder_id = fields.Many2one('mrp.workorder', 'Work Order', required=True, ondelete='cascade', index=True)
    step_id = fields.Many2one('clickerp.mrp.step', 'Langkah', ondelete='cascade')
    name = fields.Char('Judul Langkah', compute='_compute_info')
    sequence = fields.Integer('Urutan', default=10)
    kind = fields.Selection([
        ('instruction', 'Instruksi'), ('checklist', 'Ceklis'),
        ('measure', 'Pengukuran'), ('photo', 'Foto')], compute='_compute_info')
    required = fields.Boolean(compute='_compute_info')

    @api.depends('step_id')
    def _compute_info(self):
        for r in self:
            r._fill_info()

    def _fill_info(self):
        self.ensure_one()
        step = self.step_id
        self.name = step.name
        self.kind = step.kind
        self.required = step.required
    state = fields.Selection([
        ('todo', 'Belum'),
        ('done', 'Selesai'),
        ('fail', 'Tidak Sesuai'),
        ('skipped', 'Dilewati'),
    ], 'Status', default='todo', required=True)
    value = fields.Float('Nilai Ukur', digits=(16, 4))
    note = fields.Text('Catatan')
    photo = fields.Image('Foto', max_width=1280, max_height=1280)
    done_by_id = fields.Many2one('hr.employee', 'Dikerjakan Oleh')
    done_date = fields.Datetime('Waktu Selesai')

    def _sf_spec(self):
        """Spesifikasi langkah (name, kind, required, tolerance_*) — bisa ditimpa modul lain."""
        self.ensure_one()
        return self.step_id

    def _sf_payload(self):
        self.ensure_one()
        s = self._sf_spec()
        return {
            'id': self.id, 'name': self.name, 'kind': self.kind, 'required': self.required,
            'state': self.state, 'value': self.value, 'note': self.note or '', 'unit': s.unit or '',
            'norm': s.norm, 'min': s.tolerance_min, 'max': s.tolerance_max,
            'instruction': s.instruction or '', 'has_image': bool(s.image), 'step_id': s.id,
            'has_photo': bool(self.photo), 'source': 'step',
        }

    def _apply(self, action, value=None, note=None, employee_id=False, photo=None):
        """Proses satu aksi operator pada langkah. action: done | skip | reset."""
        self.ensure_one()
        step = self._sf_spec()
        vals = {'note': note or self.note}
        if action == 'reset':
            vals.update(state='todo', done_date=False, done_by_id=False)
        elif action == 'skip':
            if step.required:
                from odoo.exceptions import UserError
                raise UserError(self.env._('Langkah wajib "%s" tidak boleh dilewati.', step.name))
            vals.update(state='skipped', done_date=fields.Datetime.now(), done_by_id=employee_id or False)
        else:
            state = 'done'
            if step.kind == 'measure':
                vals['value'] = value or 0.0
                if step.tolerance_max or step.tolerance_min:
                    ok = step.tolerance_min <= (value or 0.0) <= (step.tolerance_max or float('inf'))
                    state = 'done' if ok else 'fail'
            if step.kind == 'photo' and photo:
                vals['photo'] = photo
            vals.update(state=state, done_date=fields.Datetime.now(), done_by_id=employee_id or False)
        self.write(vals)
        return self.state
