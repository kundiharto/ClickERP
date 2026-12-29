"""Jejak perubahan yang memengaruhi gaji: isi slip yang diubah orang dan nilai tarif."""
import re
from os.path import commonprefix

from lxml import html

from odoo import api, fields, models
from odoo.fields import Domain
from odoo.tools import formatLang

# Penanda bahwa isi slip diganti perhitungan sistem, bukan orang. Berupa objek supaya tidak bisa dikirim dari luar lewat context.
ENGINE = object()
AUDITED = {'hr.employee': 'Data Karyawan', 'hr.version': 'Data Karyawan', 'hr.payslip': 'Slip Gaji', 'hr.payslip.run': 'Pay Run',
           'hr.salary.attachment': 'Penyesuaian', 'hr.rule.parameter': 'Tarif'}
EMPTY = re.compile(r'(?:^|(?<=: ))None(?= → )|(?<= → )None(?= \()')     # nilai kosong selalu ditulis inti sebagai “None”, apa pun bahasanya


def difference(old, new, around=24, limit=160):
    """Nilai lama dan baru. Tabel yang panjang, misalnya tarif pajak, dipotong menjadi bagian yang berbeda saja."""
    if max(len(old), len(new)) <= limit:
        return old, new
    head = len(commonprefix([old, new]))
    tail = len(commonprefix([old[head:][::-1], new[head:][::-1]]))
    start, spare = max(head - around, 0), max(tail - around, 0)
    return tuple(('…' if start else '') + text[start:len(text) - spare] + ('…' if spare else '') for text in (old, new))


class HrPayslipPart(models.AbstractModel):
    """Isi slip. Yang ditambah, diubah, atau dihapus orang tercatat di riwayat slipnya."""
    _name = 'hr.payslip.part'
    _description = 'Isi Slip Gaji'
    _audit_slip = 'payslip_id'
    _audit_values = ()

    def _by_engine(self):
        return self.env.context.get('payslip_engine') is ENGINE

    def _audit_label(self):
        return self.name or ''

    def _audit_state(self):
        """{id: (slip, label, {kolom: nilai})}"""
        return {part.id: (part[self._audit_slip], part._audit_label(), {name: part[name] for name in self._audit_values}) for part in self.sudo()}

    def _audit_text(self, name, value):
        if self._fields[name].type == 'char':
            return value or '-'
        return formatLang(self.env, value or 0.0, digits=0 if float(value or 0.0).is_integer() else 2)

    def _audit_note(self, slip, body):
        if slip.exists():
            slip.with_env(self.env)._message_log(body=body)

    def _audit_summary(self, values):
        return ', '.join(f'{self._fields[name]._description_string(self.env)} {self._audit_text(name, value)}' for name, value in values.items() if value)

    @api.model_create_multi
    def create(self, vals_list):
        parts = super().create(vals_list)
        if not parts._by_engine():
            for slip, label, values in parts._audit_state().values():
                if any(values.values()):
                    self._audit_note(slip, self.env._('Ditambahkan manual: %(part)s (%(values)s)', part=label, values=self._audit_summary(values)))
        return parts

    def write(self, vals):
        if self._by_engine():
            return super().write(vals)
        before = self._audit_state()
        result = super().write(vals)
        for part, (slip, label, values) in self._audit_state().items():
            _slip, old_label, old = before[part]
            changes = [f'{self._fields[name]._description_string(self.env)} {self._audit_text(name, old[name])} → {self._audit_text(name, values[name])}'
                       for name in values if self._audit_text(name, old[name]) != self._audit_text(name, values[name])]
            if old_label != label:
                changes.insert(0, f'{old_label} → {label}')
            if changes:
                self._audit_note(slip, self.env._('Diubah manual: %(part)s, %(changes)s', part=label, changes='; '.join(changes)))
        return result

    def unlink(self):
        before = {} if self._by_engine() else self._audit_state()
        result = super().unlink()
        for slip, label, values in before.values():
            if any(values.values()):
                self._audit_note(slip, self.env._('Dihapus manual: %(part)s (%(values)s)', part=label, values=self._audit_summary(values)))
        return result


class MailMessage(models.Model):
    _inherit = 'mail.message'

    payroll_kind = fields.Char('Jenis Data', compute='_compute_payroll_audit')
    payroll_change = fields.Text('Perubahan', compute='_compute_payroll_change')
    payroll_employee = fields.Char('Karyawan atau Data', compute='_compute_payroll_audit', search='_search_payroll_employee')

    @api.depends('body')
    def _compute_payroll_change(self):
        """Isi catatan sebagai baris teks biasa, supaya terbaca utuh di daftar."""
        for message in self:
            root = html.fragment_fromstring(str(message.body or ''), create_parent=True)
            for tag in root.iter('br', 'div', 'p', 'li'):
                if tag is not root:
                    tag.text = '\n' + (tag.text or '')
            lines = (' '.join(raw.split()) for raw in root.text_content().split('\n'))
            message.payroll_change = '\n'.join(EMPTY.sub(self.env._('Kosong'), line) for line in lines if line)

    @api.depends('model', 'res_id')
    def _compute_payroll_audit(self):
        for message in self:
            record = self.env[message.model].sudo().browse(message.res_id).exists() if message.model in AUDITED and message.model in self.env else None
            message.payroll_kind = AUDITED.get(message.model, False)
            message.payroll_employee = bool(record) and ('employee_id' in record._fields and record.employee_id.name or record.display_name)

    def _search_payroll_employee(self, operator, value):
        if operator in Domain.NEGATIVE_OPERATORS:
            return NotImplemented
        employees = self.env['hr.employee'].with_context(active_test=False)._search([('name', operator, value)])
        return Domain.OR([Domain('model', '=', 'hr.employee') & Domain('res_id', 'in', employees)] + [
            Domain('model', '=', model) & Domain('res_id', 'in', self.env[model].with_context(active_test=False)._search([('employee_id', 'in', employees)]))
            for model in ('hr.version', 'hr.payslip', 'hr.salary.attachment')])
