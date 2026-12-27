"""Lembar kerja teknisi: setiap isian punya jenis, dan nilainya diperiksa di server supaya isi laporan pelanggan seragam."""
import re
from datetime import datetime

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

KINDS = [('char', 'Teks'), ('text', 'Teks Panjang'), ('number', 'Angka'), ('checkbox', 'Ya/Tidak'), ('select', 'Pilihan'), ('date', 'Tanggal')]
NUMBER = re.compile(r'[+-]?(\d{1,3}(\.\d{3})+(,\d+)?|\d+([.,]\d+)?)')
ANSWERS = {'ya': 'Ya', 'true': 'Ya', '1': 'Ya', 'tidak': 'Tidak', 'false': 'Tidak', '0': 'Tidak'}
DATES = ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y')


def split_options(text):
    return [option.strip() for option in (text or '').split(',') if option.strip()]


def as_date(text):
    for pattern in DATES:
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    return None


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
    kind = fields.Selection(KINDS, 'Jenis', default='char', required=True)
    options = fields.Char('Pilihan (pisahkan koma)')
    required = fields.Boolean('Wajib')

    @api.constrains('kind', 'options')
    def _check_options(self):
        for rec in self:
            if rec.kind == 'select' and not split_options(rec.options):
                raise ValidationError(self.env._('Isi pilihan untuk "%s", pisahkan dengan koma.', rec.name))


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
    kind = fields.Selection(KINDS, default='char')
    options = fields.Char()
    required = fields.Boolean()
    value = fields.Text('Isian')
    display_value = fields.Text('Isian di Laporan', compute='_compute_display_value')

    @api.depends('value', 'kind')
    def _compute_display_value(self):
        for rec in self:
            day = as_date(rec.value) if rec.kind == 'date' and rec.value else None
            rec.display_value = day.strftime('%d/%m/%Y') if day else rec.value

    @api.model
    def _normalize(self, kind, value):
        """Ya/Tidak dan tanggal disimpan dengan satu cara penulisan. Angka dibiarkan seperti yang diketik teknisi."""
        value = str(value).strip() if value not in (None, False) else ''
        if kind == 'checkbox':
            return ANSWERS.get(value.lower(), value) or False
        if kind == 'date' and value:
            day = as_date(value)
            return day.isoformat() if day else value
        return value or False

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([{**vals, 'value': self._normalize(vals.get('kind', 'char'), vals['value'])} if vals.get('value') else vals for vals in vals_list])

    def write(self, vals):
        if {'value', 'kind', 'options', 'name', 'required'} & set(vals):
            closed = self.worksheet_id.task_id.filtered(lambda t: t.fsm_done_date and t.state == '1_done')
            if closed:
                raise UserError(self.env._('Tugas "%s" sudah selesai, jadi lembar kerjanya tidak dapat diubah. Buka lagi tugasnya bila ada yang perlu diperbaiki.', closed[0].name))
        if 'value' not in vals:
            return super().write(vals)
        for kind, lines in self.grouped('kind').items():
            super(WorksheetLine, lines).write({**vals, 'value': self._normalize(vals.get('kind', kind), vals['value'])})
        return True

    @api.constrains('value', 'kind', 'options')
    def _check_value(self):
        for rec in self.filtered('value'):
            if rec.kind == 'number' and not NUMBER.fullmatch(rec.value.strip()):
                raise ValidationError(self.env._('Isian "%s" harus berupa angka.', rec.name))
            if rec.kind == 'select' and rec.value not in split_options(rec.options):
                raise ValidationError(self.env._('Pilihan tidak valid untuk "%s".', rec.name))
            if rec.kind == 'checkbox' and rec.value not in ('Ya', 'Tidak'):
                raise ValidationError(self.env._('Jawab "%s" dengan Ya atau Tidak.', rec.name))
            if rec.kind == 'date' and not as_date(rec.value):
                raise ValidationError(self.env._('Isian "%s" harus berupa tanggal.', rec.name))
